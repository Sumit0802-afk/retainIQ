"""Reads a company's CSV file: finds the columns, checks every row, and explains what is wrong with the bad ones.

Nothing here touches the database. app/services/imports.py saves the result.
"""

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

MAX_BYTES = 25 * 1024 * 1024
MAX_ROWS = 500_000
# The website lists this many problems. The total is always exact.
MAX_PROBLEMS = 1000
MAX_COLUMNS = 200
# Longer than any field we keep, so nothing useful is lost. A cell of a million characters would take minutes to check.
MAX_CELL = 1000
# How other kinds of files start: PDF, pictures, programs, archives and web pages.
NOT_CSV = (b"%PDF", b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"MZ", b"\x7fELF", b"\x1f\x8b", b"Rar!", b"7z\xbc\xaf", b"{\\rtf")
_WEB_PAGE = re.compile(r"\s*<(?:!doctype|html|\?xml|script|svg)", re.IGNORECASE)
# What a spreadsheet would run instead of show, such as =HYPERLINK(...) or @SUM(...). "-" and "+91" are fine.
_FORMULA = re.compile(r"\s*(?:=|[+\-@]\s*[A-Za-z_][\w.]*\s*[(|!]|[+\-@].*\|.*!)")
EMPTY = {"", "-", "na", "n/a", "null", "none", "nil", "nan"}


class FileError(Exception):
    """The whole file can't be used. The message is written for the person who uploaded it."""


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    help: str
    required: bool = False
    # Column names that mean this field, in lower case without spaces or symbols.
    aliases: tuple[str, ...] = ()


_CUSTOMER_ALIASES = ("customerid", "custid", "customer", "customercode", "clientid", "clientno", "clientcode", "userid", "accountid", "customerno", "customernumber", "memberid", "customeremail", "email", "id")
_DATE = Field("date", "Date", "The day it happened", True, ("date", "day", "createdat", "createddate", "created", "timestamp", "time"))

FIELDS: dict[str, list[Field]] = {
    "customers": [
        Field("customer_id", "Customer ID", "Your own ID for the customer. It must be different for each one", True, ("customerid", "custid", "customercode", "clientid", "clientno", "clientcode", "userid", "accountid", "customerno", "customernumber", "memberid", "id", "code")),
        Field("name", "Name", "The customer's name", True, ("name", "customername", "fullname", "clientname", "customer", "client", "contactname", "contact")),
        Field("monthly_amount", "Monthly amount", "What they pay each month, in rupees. Use 0 for free customers", True, ("monthlyamount", "mrr", "monthlyrevenue", "monthlyprice", "monthlyfee", "amount", "price", "fee", "subscriptionamount", "planamount", "planprice")),
        Field("joined", "Joined", "The day they became a customer", True, ("joined", "joineddate", "joindate", "joiningdate", "joinedon", "dateofjoining", "signupdate", "signup", "signedup", "startdate", "start", "customersince", "membersince", "clientsince", "createdat", "createddate", "created")),
        Field("left", "Left", "The day they cancelled. Empty for current customers", False, ("left", "leftdate", "leftat", "lefton", "leavedate", "leavingdate", "cancelleddate", "canceleddate", "cancelledat", "canceledat", "cancelledon", "cancelled", "canceled", "cancellationdate", "churndate", "churnedat", "enddate", "end")),
        Field("plan", "Plan", "The plan's name", False, ("plan", "planname", "subscription", "subscriptionplan", "package", "tier", "product")),
        Field("email", "Email", "", False, ("email", "emailaddress", "customeremail", "mail", "emailid")),
        Field("company", "Company", "", False, ("company", "companyname", "organization", "organisation", "business", "businessname")),
        Field("city", "City", "", False, ("city", "location", "town")),
        Field("industry", "Industry", "The customer's line of business, such as Retail", False, ("industry", "sector", "vertical", "industrytype", "businesstype")),
        Field("billing_cycle", "Billing cycle", "Monthly or yearly", False, ("billingcycle", "billing", "billingperiod", "cycle", "interval", "billinginterval")),
        Field("seats", "Seats", "Number of users on the account", False, ("seats", "seatcount", "licenses", "licences", "users", "usercount", "quantity")),
    ],
    "usage": [
        Field("customer", "Customer ID or email", "Must match your customers file", True, _CUSTOMER_ALIASES),
        Field("date", "Date", "The day they used your product", True, (*_DATE.aliases, "activitydate", "usagedate", "logindate", "sessiondate", "week", "weekstart", "lastlogin", "loginat")),
        Field("sessions", "Sessions", "Logins or visits on that day. Without this column, each row counts as 1", False, ("sessions", "sessioncount", "logins", "logincount", "visits", "count", "usage", "usagecount", "quantity", "events")),
    ],
    "payments": [
        Field("customer", "Customer ID or email", "Must match your customers file", True, _CUSTOMER_ALIASES),
        Field("date", "Date", "The day of the payment", True, (*_DATE.aliases, "paymentdate", "paidat", "paiddate", "paidon", "invoicedate", "transactiondate", "attemptedat")),
        Field("amount", "Amount", "In rupees", True, ("amount", "paymentamount", "amountpaid", "total", "price", "value", "paid", "invoiceamount")),
        Field("status", "Status", "Paid or failed. Without this column, every row counts as paid", False, ("status", "paymentstatus", "result", "state", "outcome")),
    ],
    "tickets": [
        Field("customer", "Customer ID or email", "Must match your customers file", True, _CUSTOMER_ALIASES),
        Field("date", "Date", "The day the ticket was opened", True, (*_DATE.aliases, "ticketdate", "openedat", "opened", "openeddate", "openedon", "raisedon", "createdon")),
    ],
}

PLANS = ("Premium", "Business", "Free")
_PLAN_WORDS = [
    ("Free", ("free", "trial")),
    ("Business", ("business", "enterprise", "team", "corporate", "company", "organisation", "organization", "agency")),
]
PAID = {"paid", "success", "successful", "succeeded", "captured", "completed", "complete", "settled", "yes", "ok"}
FAILED = {"failed", "failure", "fail", "declined", "unpaid", "bounced", "error", "no", "rejected"}
YEARLY = {"annual", "annually", "yearly", "year", "12months", "1year"}
MONTHLY = {"monthly", "month", "1month"}


def simple(value: str) -> str:
    """'Customer ID ' and 'customer_id' both become 'customerid'."""
    return "".join(c for c in value.lower() if c.isalnum())


def suggest_plan(name: str) -> str:
    for plan in PLANS:
        if name.strip().lower() == plan.lower():
            return plan
    lowered = name.lower()
    return next((plan for plan, words in _PLAN_WORDS if any(word in lowered for word in words)), "Premium")


# Reading the file ------------------------------------------------------------------------------


@dataclass
class Table:
    columns: list[str]
    # Each row with its number in a spreadsheet, where the header is row 1.
    rows: list[tuple[int, list[str]]]


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # What Excel on Windows writes when "CSV UTF-8" isn't chosen.
        return data.decode("cp1252", errors="replace")


def check_name(name: str) -> None:
    if not name.lower().endswith((".csv", ".txt", ".tsv")):
        raise FileError("Upload a CSV file. Its name ends in .csv.")


def read_table(data: bytes) -> Table:
    if len(data) > MAX_BYTES:
        raise FileError(f"This file is over {MAX_BYTES // 1024 // 1024} MB. Split it into smaller files and upload them one by one.")
    if data[:4] == b"PK\x03\x04" or data[:4] == b"\xd0\xcf\x11\xe0":
        raise FileError("This is an Excel file. In Excel, choose File, Save As, and pick CSV UTF-8. Then upload that file.")
    text = _decode(data)
    if data.startswith(NOT_CSV) or "\x00" in text or _WEB_PAGE.match(text[:200]):
        raise FileError("This doesn't look like a CSV file.")
    first = next((line for line in io.StringIO(text) if line.strip()), "")
    if not first:
        raise FileError("This file is empty.")
    delimiter = max(",;\t|", key=first.count)
    if first.count(delimiter) >= MAX_COLUMNS:
        raise FileError(f"This file has over {MAX_COLUMNS} columns. Keep only the ones you need, then upload it again.")
    rows = []
    try:
        # Read one at a time, so a file made to fill the memory is stopped early.
        for number, record in enumerate(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter), start=1):
            cells = [cell[:MAX_CELL].strip() for cell in record[:MAX_COLUMNS]]
            if any(cells):
                rows.append((number, cells))
                if len(rows) - 1 > MAX_ROWS:
                    raise FileError(f"This file has over {MAX_ROWS:,} rows. Split it into smaller files and upload them one by one.")
    except csv.Error as error:
        raise FileError("This file can't be read as CSV. Save it again from your spreadsheet as CSV UTF-8.") from error
    columns: list[str] = []
    for position, name in enumerate(rows[0][1], start=1):
        name, copy = name or f"Column {position}", 2
        unique = name
        while unique in columns:
            unique, copy = f"{name} ({copy})", copy + 1
        columns.append(unique)
    if len(rows) < 2:
        raise FileError("This file has column names but no rows under them.")
    return Table(columns, rows[1:])


def suggest_mapping(kind: str, columns: list[str]) -> dict[str, str | None]:
    """Finds our fields among the file's columns by name. Each column is used once."""
    mapping: dict[str, str | None] = {f.key: None for f in FIELDS[kind]}
    by_name = {}
    for column in columns:
        by_name.setdefault(simple(column), column)
    used: set[str] = set()
    for f in FIELDS[kind]:
        match = next((by_name[alias] for alias in f.aliases if alias in by_name and by_name[alias] not in used), None)
        if match:
            mapping[f.key] = match
            used.add(match)
    return mapping


# Reading single values -------------------------------------------------------------------------

_MONTHS = {name: number for number, name in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1)}
_TIME = r"(?:[T ,]+\d{1,2}:\d{2}.*)?$"
_YEAR_FIRST = re.compile(r"^(\d{4})[-/. ](\d{1,2})[-/. ](\d{1,2})" + _TIME)
_PACKED = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_NUMBERS = re.compile(r"^(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})" + _TIME)
_DAY_MONTH = re.compile(r"^(\d{1,2})(?:st|nd|rd|th)?[-/. ,]+([A-Za-z]{3,9})\.?[-/. ,]+(\d{4}|\d{2})" + _TIME)
_MONTH_DAY = re.compile(r"^([A-Za-z]{3,9})\.?[-/. ]+(\d{1,2})(?:st|nd|rd|th)?[-/. ,]+(\d{4}|\d{2})" + _TIME)


def _year(text: str) -> int:
    return int(text) if len(text) == 4 else 2000 + int(text)


def parse_date(text: str, month_first: bool = False) -> date | None:
    try:
        if m := _YEAR_FIRST.match(text) or _PACKED.match(text):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := _NUMBERS.match(text):
            day, month = (int(m[2]), int(m[1])) if month_first else (int(m[1]), int(m[2]))
            return date(_year(m[3]), month, day)
        if m := _DAY_MONTH.match(text):
            return date(_year(m[3]), _MONTHS[m[2][:3].lower()], int(m[1]))
        if m := _MONTH_DAY.match(text):
            return date(_year(m[3]), _MONTHS[m[1][:3].lower()], int(m[2]))
    except (ValueError, KeyError):
        pass
    return None


def reads_month_first(values: list[str]) -> bool | None:
    """Whether 03/04/2026 means 4 March. None when the dates never show which it is."""
    pairs = [(int(m[1]), int(m[2])) for v in values if (m := _NUMBERS.match(v))]
    day_first = sum(1 for a, _ in pairs if a > 12)
    month_first = sum(1 for _, b in pairs if b > 12)
    if day_first == month_first:
        return None
    return month_first > day_first


_CURRENCY = re.compile(r"^(?:₹|rs\.?|inr)\s*|\s*(?:₹|rs\.?|inr|/-)$", re.IGNORECASE)
_PLAIN = re.compile(r"^-?\d+(?:\.\d+)?$")
# 1,00,000 and 100,000 are fine. 999,50 is not, because it could mean 999.50.
_GROUPED = re.compile(r"^-?\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d+)?$")


def parse_amount(text: str) -> Decimal | str:
    """The amount in rupees, or a sentence that says what is wrong with it."""
    cleaned = _CURRENCY.sub("", _CURRENCY.sub("", text.strip())).strip()
    if re.search(r"[$€£¥]|usd|eur|gbp", cleaned, re.IGNORECASE):
        return "Amounts must be in rupees"
    if _GROUPED.match(cleaned):
        cleaned = cleaned.replace(",", "")
    if not _PLAIN.match(cleaned):
        return "This isn't a number"
    amount = Decimal(cleaned).quantize(Decimal("0.01"), ROUND_HALF_UP)
    if abs(amount) >= 10_000_000_000:
        return "This amount is too large"
    return amount


def parse_count(text: str) -> int | None:
    amount = parse_amount(text)
    return int(amount) if isinstance(amount, Decimal) and amount == int(amount) and 0 <= amount <= 1_000_000 else None


# Checking rows ---------------------------------------------------------------------------------


@dataclass
class Problem:
    row: int
    column: str
    value: str
    message: str


@dataclass
class Checked:
    """`rows` holds only the good rows. One bad cell is enough to leave a row out."""

    rows: list[dict] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    bad_rows: int = 0
    plans: Counter = field(default_factory=Counter)

    def reject(self, problems: list[Problem]) -> None:
        self.bad_rows += 1
        self.problems.extend(problems[: MAX_PROBLEMS - len(self.problems)])


@dataclass
class Known:
    """What the company already has, for checking new rows against it."""

    today: date
    customer_ids: dict[str, int] = field(default_factory=dict)
    emails: dict[str, int] = field(default_factory=dict)
    # Leaving dates of saved customers, by customer ID.
    left: dict[str, date] = field(default_factory=dict)

    def find(self, value: str) -> int | None:
        return self.customer_ids.get(value) or self.emails.get(value.lower())


class _Row:
    """One row, read field by field. Collects its problems."""

    def __init__(self, number: int, cells: list[str], places: dict[str, int], columns: list[str]):
        self.number, self.cells, self.places, self.columns = number, cells, places, columns
        self.problems: list[Problem] = []

    def text(self, key: str) -> str:
        place = self.places.get(key)
        value = self.cells[place] if place is not None and place < len(self.cells) else ""
        return "" if value.lower() in EMPTY else value

    def problem(self, key: str, message: str) -> None:
        place = self.places.get(key)
        self.problems.append(Problem(self.number, self.columns[place] if place is not None else "", self.text(key)[:80], message))

    def needed(self, key: str, limit: int) -> str:
        value = self.text(key)
        if not value:
            self.problem(key, "This is empty")
        else:
            self._check_text(key, value, limit)
        return value

    def optional(self, key: str, limit: int) -> str:
        value = self.text(key)
        self._check_text(key, value, limit)
        return value

    def _check_text(self, key: str, value: str, limit: int) -> None:
        if len(value) > limit:
            self.problem(key, f"This is longer than {limit} characters")
        elif _FORMULA.match(value):
            self.problem(key, "This looks like a spreadsheet formula. Use plain text")
        elif not value.isprintable():
            self.problem(key, "This has a hidden character. Type it again")

    def day(self, key: str, month_first: bool, today: date, required: bool = True) -> date | None:
        value = self.text(key)
        if not value:
            if required:
                self.problem(key, "The date is empty")
            return None
        day = parse_date(value, month_first)
        if day is None:
            self.problem(key, "This isn't a date we can read. Use a format like 2026-12-31")
        elif day > today:
            self.problem(key, "This date is in the future")
        elif day.year < 1990:
            self.problem(key, "This date is before 1990")
        else:
            return day
        return None

    def amount(self, key: str) -> Decimal | None:
        value = self.text(key)
        amount = parse_amount(value) if value else "The amount is empty"
        if isinstance(amount, str):
            self.problem(key, amount)
            return None
        return amount


def _customer(row: _Row, month_first: bool, known: Known, plans: dict[str, str], seen: set[str], checked: Checked) -> dict:
    code = row.needed("customer_id", 64)
    if re.search(r"[/\\]", code) or (code and not any(c.isalnum() for c in code)):
        row.problem("customer_id", "Use letters, numbers and dashes, without slashes")
    if code in seen:
        row.problem("customer_id", "This ID is already used in a row above")
    elif code:
        seen.add(code)
    name = row.needed("name", 120)
    amount = row.amount("monthly_amount")
    if amount is not None and amount < 0:
        row.problem("monthly_amount", "The amount can't be negative")
    joined = row.day("joined", month_first, known.today)
    result = {"code": code, "name": name, "mrr": amount, "signup_date": joined}
    if "left" in row.places:
        result["cancelled_date"] = left = row.day("left", month_first, known.today, required=False)
    else:
        left = known.left.get(code)
    if joined and left and left < joined:
        row.problem("left" if "left" in row.places else "joined", "The leaving date is before the joining date")
    for key, limit in (("email", 255), ("company", 120), ("city", 80), ("industry", 80)):
        if key in row.places:
            result[key] = row.optional(key, limit)
    if "seats" in row.places:
        seats = parse_count(row.text("seats")) if row.text("seats") else 1
        if not seats:
            row.problem("seats", "Seats must be a whole number, 1 or more")
        result["seats"] = seats
    if "billing_cycle" in row.places:
        cycle = simple(row.text("billing_cycle"))
        if cycle and cycle not in YEARLY | MONTHLY:
            row.problem("billing_cycle", "Use Monthly or Annual")
        result["billing_cycle"] = "Annual" if cycle in YEARLY else "Monthly"

    plan_name = row.text("plan")
    if plan_name:
        checked.plans[plan_name] += 1
        plan = plans.get(plan_name) or suggest_plan(plan_name)
        if plan == "Free" and amount:
            row.problem("plan", "This plan is set to Free, but the customer has a monthly amount")
    else:
        plan = "Free" if amount == 0 else "Business" if (result.get("seats") or 1) > 1 else "Premium"
    result["plan"] = plan
    return result


def _event(kind: str, row: _Row, month_first: bool, known: Known) -> dict:
    who = row.needed("customer", 255)
    customer_id = known.find(who) if who else None
    if who and customer_id is None:
        row.problem("customer", "This customer isn't in your customers file")
    result: dict = {"customer_id": customer_id, "date": row.day("date", month_first, known.today)}
    if kind == "usage":
        result["quantity"] = 1
        if "sessions" in row.places:
            sessions = parse_count(row.text("sessions")) if row.text("sessions") else 0
            if sessions is None:
                row.problem("sessions", "Sessions must be a whole number, 0 or more")
            result["quantity"] = sessions
    if kind == "payments":
        amount = row.amount("amount")
        if amount is not None and amount <= 0:
            row.problem("amount", "The amount must be more than 0")
        status = simple(row.text("status"))
        if status and status not in PAID | FAILED:
            row.problem("status", "Use Paid or Failed")
        elif not status and "status" in row.places:
            row.problem("status", "The status is empty")
        result["amount"] = amount
        result["succeeded"] = status not in FAILED
    return result


def date_columns(kind: str) -> list[str]:
    return ["joined", "left"] if kind == "customers" else ["date"]


def check_rows(kind: str, table: Table, mapping: dict[str, str | None], month_first: bool, known: Known, plans: dict[str, str]) -> Checked:
    places = {key: table.columns.index(column) for key, column in mapping.items() if column}
    checked, seen = Checked(), set()
    for number, cells in table.rows:
        row = _Row(number, cells, places, table.columns)
        result = _customer(row, month_first, known, plans, seen, checked) if kind == "customers" else _event(kind, row, month_first, known)
        if row.problems:
            checked.reject(row.problems)
        else:
            checked.rows.append(result)
    return checked


def date_values(kind: str, table: Table, mapping: dict[str, str | None]) -> list[str]:
    places = [table.columns.index(mapping[key]) for key in date_columns(kind) if mapping.get(key)]
    return [cells[place] for _, cells in table.rows for place in places if place < len(cells) and cells[place]]
