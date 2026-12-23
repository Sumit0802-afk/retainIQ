"""Checks Gemini's wording against the tool results, before anyone sees it.

Gemini is told to copy figures, but a language model can still slip: invent a number, or give one customer
another customer's risk. This looks for both, and for customer names that no tool returned.

It can't judge everything. Plain counts up to 10 are let through ("these 3 customers"), numbers written as words
are not seen, and a true figure can still be described wrongly.
"""

import re
from dataclasses import dataclass

COUNTING = 10
_UNITS = {"l": 1e5, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "cr": 1e7, "crore": 1e7, "crores": 1e7, "k": 1e3, "thousand": 1e3, "hazaar": 1e3, "hazar": 1e3}
_FIGURE = re.compile(
    r"(?<![\w.,])(?:(?P<currency>₹|Rs\.?|INR)\s*)?(?P<number>\d+(?:,\d+)*(?:\.\d+)?)"
    r"(?:\s?(?P<unit>L|Cr|K|k|[Ll]akhs?|[Ll]ac|[Cc]rores?|thousand|haza+r)\b)?"
    r"(?:\s?(?P<kind>%|percent\b|per cent\b|pratishat\b|points?\b|rupees?\b|rupaye\b))?"
)
_SENTENCE = re.compile(r"(?<=[.!?।])\s+|\n+")


@dataclass(frozen=True)
class Figure:
    shown: str
    value: float
    decimals: int
    kind: str  # "money", "percent" or "plain"

    def matches(self, known: "Figure") -> bool:
        """The same figure, or the known one rounded to fewer decimals. 66% can't stand for ₹66."""
        if self.kind not in ("plain", known.kind):
            return False
        if abs(self.value - known.value) < 1e-6:
            return True
        return self.decimals < known.decimals and abs(self.value - known.value) <= 0.5 * 10**-self.decimals + 1e-9


def figures(text: str) -> list[Figure]:
    found = []
    for match in _FIGURE.finditer(text):
        number, unit, kind = match["number"], (match["unit"] or "").lower(), (match["kind"] or "").lower()
        decimals = len(number.split(".")[1]) if "." in number else 0
        if match["currency"] or kind.startswith("rup") or unit:
            name = "money"
        elif kind:
            # Risk points and percentage points are both shares of 100.
            name = "percent"
        else:
            name = "plain"
        value = float(number.replace(",", "")) * _UNITS.get(unit, 1)
        found.append(Figure(match.group().strip(), value, 0 if unit else decimals, name))
    return found


def _texts(value) -> list[str]:
    """Every key and value in a tool result, as text. Keys count because some hold a period, such as 90_days."""
    if isinstance(value, dict):
        return [text for key, item in value.items() for text in (key.replace("_", " "), *_texts(item))]
    if isinstance(value, list):
        return [text for item in value for text in _texts(item)]
    return [] if value is None else [str(value)]


def _split(value, people: dict[str, list[Figure]], general: list[str]) -> None:
    """Puts figures that belong to one customer under their name, and everything else in `general`."""
    if isinstance(value, dict):
        if "customer_id" in value:
            people.setdefault(value["name"], []).extend(f for text in _texts(value) for f in figures(text))
            return
        for key, item in value.items():
            general.append(key.replace("_", " "))
            _split(item, people, general)
    elif isinstance(value, list):
        for item in value:
            _split(item, people, general)
    elif value is not None:
        general.append(str(value))


def find_problems(text: str, results: list[dict], question: str, history: list[dict], customer_names: list[str]) -> list[str]:
    """What in `text` has no support. Empty when everything checks out."""
    people: dict[str, list[Figure]] = {}
    general_texts: list[str] = []
    for result in results:
        _split(result, people, general_texts)
    said_by_user = [question, *(turn["text"] for turn in history if turn["role"] == "user")]
    general = [f for part in [*general_texts, *said_by_user] for f in figures(part)]

    problems = []
    for sentence in _SENTENCE.split(text):
        named = [name for name in people if name in sentence]
        # In a sentence about one customer, another customer's figures don't count.
        known = general + [f for name in (named or people) for f in people[name]]
        for figure in figures(sentence):
            if figure.kind == "plain" and figure.decimals == 0 and figure.value <= COUNTING:
                continue
            if not any(figure.matches(other) for other in known):
                problems.append(f"{figure.shown} for {named[0]}" if len(named) == 1 else figure.shown)

    seen = "\n".join([*(t for result in results for t in _texts(result)), *(turn["text"] for turn in history), question]).lower()
    problems += [name for name in _names_in(text, customer_names) if name.lower() not in seen]
    return list(dict.fromkeys(problems))


def _names_in(text: str, customer_names: list[str]) -> list[str]:
    """Two capitalised words that look like one of our customers, such as a real first name with another person's surname."""
    pairs = [re.sub(r"['’]s$", "", pair) for pair in re.findall(r"(?=\b([A-Z][\w'’-]+ [A-Z][\w'’-]+))", text)]
    if not pairs:
        return []
    split = [name.split() for name in customer_names]
    first, last = {n[0] for n in split if len(n) > 1}, {n[-1] for n in split if len(n) > 1}
    return [pair for pair in pairs if pair.split()[0] in first and pair.split()[1] in last]
