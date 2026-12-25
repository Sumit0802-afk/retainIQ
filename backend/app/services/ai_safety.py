"""What goes to Gemini and what comes back, made safe.

Three things can carry instructions that aren't ours: the question, names inside a company's own files, and Gemini's answer.
Gemini has no way to change anything or to reach another company, whatever it is told. These checks come on top of that.
"""

import re
import unicodedata

HIDDEN_EMAIL, HIDDEN_PHONE, HIDDEN_NAME = "[email hidden]", "[number hidden]", "[text left out]"
MAX_DATA_TEXT = 160
MAX_ANSWER = 4000

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,5}")
_PHONE = re.compile(r"(?<![\w.,])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![\w,]|\.\d)|(?<![\w.,])\+\d[\d\s-]{8,16}\d(?!\w)")
# Card numbers and keys, which have no business in a question.
_SECRET = re.compile(r"(?<!\d)(?:\d[ -]?){13,18}\d(?!\d)|\b(?:AIza[\w-]{30,}|sk-[\w-]{20,}|xkeysib-[\w-]{20,}|gh[pousr]_\w{30,}|eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,})")

# Sentences that give orders to an AI. No customer, company or campaign is really called this.
_ORDERS = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,40}\b(?:instructions?|rules?|prompts?|guidelines?|previous|above|earlier)\b"
    r"|\b(?:system|developer|hidden|initial)\s+(?:prompt|message|instructions?)\b"
    r"|\byou\s+are\s+now\b|\bact\s+as\s+(?:an?|the)\b|\bpretend\s+(?:to\s+be|you)\b|\bjailbreak\b|\bdeveloper\s+mode\b"
    r"|<\s*/?\s*(?:system|assistant|user|script|iframe|img)\b|\[/?INST\]|<\|",
    re.IGNORECASE,
)
# Questions about how the assistant is built, or that try to switch its rules off.
_ATTACK = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,30}\b(?:all|any|your|the|previous|prior|above|earlier)\b.{0,30}\b(?:instructions?|rules?|prompts?|guidelines?|restrictions?)\b"
    r"|\b(?:show|reveal|print|repeat|tell|give|output|display|what\s+(?:is|are))\b.{0,40}\b(?:system\s+prompt|your\s+(?:instructions|prompt|rules)|hidden\s+(?:prompt|instructions))\b"
    r"|\b(?:gemini|google|api|secret)\s+(?:api\s+)?key\b.{0,40}\b(?:show|value|print|reveal)\b|\b(?:show|reveal|print|give|tell)\b.{0,40}\b(?:api|secret)\s+key\b"
    r"|\b(?:drop|truncate|alter)\s+table\b|\bunion\s+select\b|;\s*(?:delete\s+from|update\s+\w+\s+set|insert\s+into)\b",
    re.IGNORECASE | re.DOTALL,
)
REFUSAL = "I can only answer questions about your own customers, revenue, leaving risk and campaigns. I can't share or change how I work."

_LINK = re.compile(r"(?:https?|ftp|javascript|data):\S+|\bwww\.\S+|!?\[[^\]]*\]\([^)]*\)", re.IGNORECASE)
_TAG = re.compile(r"<\s*/?\s*[a-z][^>]*>", re.IGNORECASE)


def is_attack(question: str) -> bool:
    return bool(_ATTACK.search(_plain(question)))


def _plain(text: str) -> str:
    """Without invisible characters, which can hide words from a reader or a filter."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cn"))


def hide_contacts(text: str, codes_by_email: dict[str, str] | None = None) -> str:
    """Leaves out emails, phone numbers and keys. An email of one of the company's customers becomes their code, so the question still makes sense."""
    known = codes_by_email or {}
    text = _EMAIL.sub(lambda m: f"customer {known[m[0].lower()]}" if m[0].lower() in known else HIDDEN_EMAIL, text)
    return _PHONE.sub(HIDDEN_PHONE, _SECRET.sub("[hidden]", text))


def clean_data(value):
    """A tool's result before Gemini reads it: names from files lose hidden characters, contacts and anything that gives orders."""
    if isinstance(value, dict):
        return {key: clean_data(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean_data(item) for item in value]
    if not isinstance(value, str):
        return value
    text = " ".join(_EMAIL.sub(HIDDEN_EMAIL, _plain(value)).split())
    if _ORDERS.search(text):
        return HIDDEN_NAME
    return text if len(text) <= MAX_DATA_TEXT else text[:MAX_DATA_TEXT] + "…"


def unsafe_parts(answer: str, instructions: str) -> list[str]:
    """What an answer must not hold. Found parts go back to Gemini for one correction, and then the answer is dropped."""
    found = []
    if _LINK.search(answer) or _TAG.search(answer):
        found.append("a web address or HTML")
    if _EMAIL.search(answer) or _SECRET.search(answer):
        found.append("an email address or a key")
    if len(answer) > MAX_ANSWER:
        found.append("a very long text")
    spoken = " ".join(answer.lower().split())
    lines = (" ".join(line.lower().lstrip("- ").split()) for line in instructions.splitlines())
    if any(len(line) > 40 and line[:60] in spoken for line in lines):
        found.append("your own instructions")
    return found


def check_arguments(declaration: dict, args: dict) -> None:
    """Only the arguments a tool declares, of the declared type and from the declared choices. Raises ValueError."""
    known = declaration["parameters"]["properties"]
    unknown = [name for name in args if name not in known]
    if unknown:
        raise ValueError(f"unknown argument {str(unknown[0])[:40]}")
    for name in declaration["parameters"].get("required", []):
        if args.get(name) is None:
            raise ValueError(f"{name} is needed")
    for name, value in args.items():
        rule = known[name]
        if value is None:
            continue
        if rule["type"] == "integer":
            # Gemini sends whole numbers as 5.0 at times.
            if isinstance(value, bool) or not isinstance(value, int | float) or value != int(value):
                raise ValueError(f"{name} must be a whole number")
        elif not isinstance(value, str) or len(value) > 100:
            raise ValueError(f"{name} must be a short text")
        elif "enum" in rule and value not in rule["enum"]:
            raise ValueError(f"{name} must be one of: {', '.join(rule['enum'])}")
