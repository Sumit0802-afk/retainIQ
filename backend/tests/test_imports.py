"""Importing a company's CSV files: reading them, checking rows, saving, and keeping companies apart."""

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import SESSION_COOKIE, get_db
from app.core import code_version
from app.main import app
from app.models import AuditLog, Customer, Invoice, ModelRun, Organization, Payment, Subscription, UsageEvent, User
from app.services import training
from app.services.auth import start_session
from app.services.csv_files import FileError, parse_amount, parse_date, read_table, reads_month_first, suggest_mapping
from app.services.imports import group_into_bills
from app.services.snapshot import clear_snapshots

SAMPLES = Path(__file__).resolve().parents[2] / "frontend" / "public" / "samples"

CUSTOMERS = """Client ID,Customer Name,Package,Monthly Price,Signup Date,Cancelled On,Email Address
A-1,Asha Rao,Gold,"₹1,999.00",05/01/2026,,asha@acme.com
A-2,Ravi Shah,Team plan,4999,20/02/2026,,ravi@shah.in
A-3,Meena Iyer,Free,0,2026-03-01,15/06/2026,meena@iyer.in
"""


@pytest.fixture
def company(db):
    """Makes signed-in clients, each with a company of their own."""
    clear_snapshots()
    app.dependency_overrides[get_db] = lambda: db

    def make(name: str, role: str = "admin", slug: str | None = None) -> TestClient:
        organization = Organization(name=name, slug=slug or name)
        db.add(organization)
        db.flush()
        user = User(organization_id=organization.id, email=f"{role}@{name}.example", full_name=name, role=role)
        db.add(user)
        db.flush()
        client = TestClient(app, cookies={SESSION_COOKIE: start_session(db, user)})
        client.org = organization.id
        return client

    yield make
    app.dependency_overrides.clear()
    clear_snapshots()


def send(client, kind, content, path="", status=200, **choices):
    data = {key: value if isinstance(value, str) else json.dumps(value) for key, value in choices.items()}
    content = content.encode() if isinstance(content, str) else content
    response = client.post(f"/api/v1/imports/{kind}{path}", files={"file": (f"{kind}.csv", content, "text/csv")}, data=data)
    assert response.status_code == status, response.text
    return response.json()


def get(client, path):
    response = client.get(f"/api/v1{path}")
    assert response.status_code == 200, response.text
    return response.json()


# Reading values


@pytest.mark.parametrize("text, expected", [
    ("2026-12-31", date(2026, 12, 31)), ("2026/1/5", date(2026, 1, 5)), ("20261231", date(2026, 12, 31)), ("2026-12-31T18:20:00Z", date(2026, 12, 31)),
    ("31/12/2026", date(2026, 12, 31)), ("03-04-26", date(2026, 4, 3)), ("31/12/2026 10:30 PM", date(2026, 12, 31)), ("5 Jan 2026", date(2026, 1, 5)),
    ("05-Jan-26", date(2026, 1, 5)), ("January 5, 2026", date(2026, 1, 5)), ("12/31/2026", None), ("31/02/2026", None), ("soon", None), ("5 Foo 2026", None),
])
def test_dates(text, expected):
    assert parse_date(text) == expected


def test_date_order():
    assert parse_date("03/04/2026", month_first=True) == date(2026, 3, 4)
    assert reads_month_first(["03/04/2026", "12/31/2026"]) is True
    assert reads_month_first(["03/04/2026", "31/12/2026"]) is False
    assert reads_month_first(["03/04/2026"]) is None


@pytest.mark.parametrize("text, expected", [
    ("1999", "1999.00"), ("₹1,999.50", "1999.50"), ("Rs. 1,00,000", "100000.00"), ("100,000 INR", "100000.00"), ("500/-", "500.00"), ("0", "0.00"),
])
def test_amounts(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["$20", "20 USD", "999,50", "1.999,00", "abc", "99999999999"])
def test_unclear_amounts_are_refused(text):
    assert isinstance(parse_amount(text), str)


def test_reads_different_kinds_of_csv():
    for data in ["a,b\n1,2\n", "a;b\r\n1;2\r\n", "a\tb\n1\t2"]:
        assert read_table(data.encode()).rows == [(2, ["1", "2"])]
    assert read_table("a,b\n\n1,2\n".encode("utf-16")).rows == [(3, ["1", "2"])]
    assert read_table("name\nJosé".encode("cp1252")).rows[0][1] == ["José"]
    assert read_table(b"a,a,\n1,2,3").columns == ["a", "a (2)", "Column 3"]
    for data in [b"", b"a,b\n", b"PK\x03\x04rest", b"\x89PNG\x00\x01"]:
        with pytest.raises(FileError):
            read_table(data)


def test_finds_columns_by_name():
    found = suggest_mapping("customers", ["Client ID", "Customer Name", "Package", "Monthly Price", "Signup Date", "Cancelled On", "Notes"])
    assert found | {} == {**dict.fromkeys(found), "customer_id": "Client ID", "name": "Customer Name", "plan": "Package",
                          "monthly_amount": "Monthly Price", "joined": "Signup Date", "left": "Cancelled On"}


def test_retries_share_a_bill():
    day, amount = date(2026, 1, 1), Decimal(999)
    tries = [(day + timedelta(days=30), True, amount), (day + timedelta(days=3), True, amount), (day, False, amount), (day + timedelta(days=30), True, Decimal(50))]
    assert [len(bill) for bill in group_into_bills(tries)] == [2, 2]


# The whole flow


def test_preview_saves_nothing(company, db):
    client = company("acme")
    result = send(client, "customers", CUSTOMERS, "/preview")
    assert (result["goodRows"], result["badRows"], result["newCustomers"], result["missing"]) == (3, 0, 3, [])
    assert {p["name"]: p["plan"] for p in result["plans"]} == {"Gold": "Premium", "Team plan": "Business", "Free": "Free"}
    assert result["dateOrder"] == "day" and result["dateOrderSure"] and result["dateExample"] == {"text": "05/01/2026", "date": "2026-01-05"}
    assert db.scalar(select(func.count()).select_from(Customer)) == 0


def test_import_fills_the_pages(company, db):
    client = company("acme")
    assert get(client, "/auth/me")["hasData"] is False
    assert send(client, "customers", CUSTOMERS, plans={"Gold": "Business"}) == {"saved": 3, "skipped": 0, "created": 3, "updated": 0}
    assert get(client, "/auth/me")["hasData"] is True
    asha = get(client, "/customers/A-1")
    assert (asha["name"], asha["plan"], asha["mrr"], asha["signupDate"], asha["status"]) == ("Asha Rao", "Business", 1999, "2026-01-05", "active")
    assert get(client, "/customers/A-3")["cancelledDate"] == "2026-06-15"
    # Without usage data nobody is called inactive.
    assert asha["churnProbability"] == 0.01
    assert get(client, "/meta")["syntheticData"] is False

    send(client, "usage", "customer_id,date,sessions\nA-1,2026-07-01,20\nA-1,2026-07-08,25\nravi@shah.in,2026-04-01,3\n")
    send(client, "payments", "customer_id,date,amount,status\nA-1,2026-07-05,1999,Paid\nA-2,2026-07-01,4999,failed\nA-2,2026-07-03,4999,failed\n")
    send(client, "tickets", "customer_id,date\nA-2,2026-07-02\n")
    overview = get(client, "/imports")
    # The day after the newest record, so an old export isn't read as everyone going quiet.
    assert overview["asOf"] == "2026-07-09"
    assert {f["kind"]: f["rows"] for f in overview["files"]} == {"customers": 3, "usage": 3, "payments": 3, "tickets": 1}
    asha, ravi = get(client, "/customers/A-1"), get(client, "/customers/A-2")
    assert (asha["engagement"], asha["lastActiveDays"], asha["revenueToDate"]) == (100, 1, 1999)
    assert (ravi["status"], ravi["paymentFailures90d"], ravi["supportTickets90d"]) == ("past_due", 2, 1)
    assert ravi["churnProbability"] > asha["churnProbability"]
    for path in ["/analytics/dashboard?range=30d", "/analytics/churn?range=90d", "/analytics/ltv", "/segments", "/reports/revenue?range=30d", "/notifications"]:
        get(client, path)
    assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "data.imported")) == 4


def test_uploading_twice_changes_nothing(company, db):
    client = company("acme")
    usage = "customer_id,date,sessions\nA-1,2026-07-01,20\nA-1,2026-07-08,25\n"
    payments = "customer_id,date,amount,status\nA-1,2026-07-05,1999,Paid\nA-1,2026-08-05,1999,Failed\nA-1,2026-08-07,1999,Paid\n"
    for _ in range(2):
        saved = send(client, "customers", CUSTOMERS)
        send(client, "usage", usage)
        send(client, "payments", payments)
    assert (saved["created"], saved["updated"]) == (0, 3)
    count = lambda table: db.scalar(select(func.count()).select_from(table))
    assert (count(Customer), count(Subscription), count(UsageEvent), count(Payment), count(Invoice)) == (3, 3, 2, 3, 2)
    # Next month's file adds to what is there.
    send(client, "payments", "customer_id,date,amount\nA-1,2026-09-05,1999\n")
    assert (count(Payment), count(Invoice)) == (4, 3)


def test_update_keeps_what_the_file_leaves_out(company, db):
    client = company("acme")
    send(client, "customers", CUSTOMERS)
    send(client, "customers", "id,name,amount,joined\nA-1,Asha R,0,2026-01-05\nA-3,Meena,0,2026-03-01\n")
    assert get(client, "/customers/A-1")["plan"] == "Free" and get(client, "/customers/A-1")["email"] == "asha@acme.com"
    assert get(client, "/customers/A-3")["cancelledDate"] == "2026-06-15"
    # An empty leaving date in the file means the customer is back.
    send(client, "customers", "id,name,amount,joined,left\nA-3,Meena,0,2026-03-01,\n")
    assert get(client, "/customers/A-3")["status"] == "active"
    # The kept leaving date still has to make sense.
    result = send(client, "customers", CUSTOMERS) and send(client, "customers", "id,name,amount,joined\nA-3,Meena,0,2026-08-01\n", "/preview")
    assert "before the joining date" in result["problems"][0]["message"]


def test_bad_rows_are_explained_and_left_out(company):
    client = company("acme")
    future = date.today() + timedelta(days=40)
    rows = ["id,name,plan,amount,joined,left,seats", "1,Good,Pro,100,2026-01-01,,", "1,Again,Pro,100,2026-01-01,,", "2,,Pro,100,2026-01-01,,", "3,X,Pro,$5,2026-01-01,,",
            "4,X,Free,100,2026-01-01,,", f"5,X,Pro,100,{future},,", "6,X,Pro,100,2026-02-01,2026-01-01,", "7,X,Pro,-1,2026-01-01,,", "8,X,Pro,100,,,x", "a/b,X,Pro,1,2026-01-01,,"]
    result = send(client, "customers", "\n".join(rows), "/preview")
    assert (result["goodRows"], result["badRows"]) == (1, 9)
    assert [p["row"] for p in result["problems"]] == [3, 4, 5, 6, 7, 8, 9, 10, 10, 11]
    assert result["problems"][2] == {"row": 5, "column": "amount", "value": "$5", "message": "Amounts must be in rupees"}
    assert send(client, "customers", "\n".join(rows)) == {"saved": 1, "skipped": 9, "created": 1, "updated": 0}
    result = send(client, "payments", "customer_id,date,amount,status\n1,2026-02-01,10,refunded\n99,2026-02-01,10,paid\n1,2026-02-01,0,paid\n", "/preview")
    assert result["badRows"] == 3 and result["goodRows"] == 0
    send(client, "payments", "customer_id,date,amount\n99,2026-02-01,10\n", status=400)


def test_columns_can_be_chosen_by_hand(company):
    client = company("acme")
    content = "ref,who,cost,since\n1,Asha,100,03/04/2026\n"
    result = send(client, "customers", content, "/preview")
    assert result["missing"] == ["Customer ID", "Name", "Monthly amount", "Joined"] and result["goodRows"] == 0
    assert "Customer ID" in send(client, "customers", content, status=400)["detail"]
    mapping = {"customer_id": "ref", "name": "who", "monthly_amount": "cost", "joined": "since"}
    result = send(client, "customers", content, "/preview", mapping=mapping)
    assert result["goodRows"] == 1 and result["dateOrderSure"] is False
    send(client, "customers", content, mapping=mapping, date_order="month")
    assert get(client, "/customers/1")["signupDate"] == "2026-03-04"
    send(client, "customers", content, "/preview", mapping="[1]", status=400)


def test_companies_never_see_each_other(company, db):
    first, second = company("first"), company("second")
    send(first, "customers", CUSTOMERS)
    assert "customers file first" in send(second, "usage", "customer_id,date\nA-1,2026-07-01\n", status=400)["detail"]
    send(second, "customers", CUSTOMERS.replace("Asha Rao", "Other Person").replace("A-2", "B-2"))
    send(first, "usage", "customer_id,date\nA-1,2026-07-01\n")
    assert get(first, "/customers/A-1")["name"] == "Asha Rao" and get(second, "/customers/A-1")["name"] == "Other Person"
    assert send(first, "usage", "customer_id,date\nB-2,2026-07-01\n", "/preview")["badRows"] == 1
    assert get(second, "/imports")["files"][1]["rows"] == 0
    assert second.delete("/api/v1/imports").status_code == 204
    assert get(first, "/customers?page_size=5")["total"] == 3 and get(second, "/customers?page_size=5")["total"] == 0


def test_who_may_import(company):
    viewer, member, demo = company("a", "viewer"), company("b", "member"), company("c", slug="demo-workspace")
    send(viewer, "customers", CUSTOMERS, status=403)
    assert viewer.post("/api/v1/models/train").status_code == 403
    send(member, "customers", CUSTOMERS)
    assert member.delete("/api/v1/imports").status_code == 403
    send(demo, "customers", CUSTOMERS, status=409)
    assert demo.delete("/api/v1/imports").status_code == 409
    assert TestClient(app).get("/api/v1/imports").status_code == 401


def test_too_little_history_keeps_the_formula(company, db):
    client = company("acme")
    send(client, "customers", CUSTOMERS)
    results = training.train(db, client.org)
    assert [r["status"] for r in results] == ["skipped", "skipped"]
    assert "payments" in results[1]["message"]
    assert get(client, "/imports")["churnModel"] is None


def test_sample_files_import_and_train(company, db):
    client = company("acme")
    for kind in ("customers", "usage", "payments", "tickets"):
        content = (SAMPLES / f"sample-{kind}.csv").read_bytes()
        result = send(client, kind, content, "/preview")
        assert result["badRows"] == 0 and result["missing"] == []
        assert send(client, kind, content)["skipped"] == 0
    assert get(client, "/meta")["syntheticData"] is True
    results = training.train(db, client.org)
    assert {r["status"] for r in results} <= {"deployed", "not_better"}
    runs = db.scalars(select(ModelRun).where(ModelRun.organization_id == client.org)).all()
    assert len(runs) == 2 and all(run.trained_on_synthetic for run in runs)
    print(results)

    # New data is scored by the same model straight away. If the model has gone missing, the formula takes over.
    live = [run for run in runs if run.status == "deployed"]
    send(client, "customers", "id,name,amount,joined\nNEW-1,New Person,500,2026-12-01\n")
    assert get(client, "/imports")["asOf"] == "2026-12-20"
    if live:
        assert db.get_one(ModelRun, live[0].id).status == "deployed"
        live[0].artifact = None
        db.flush()
        send(client, "customers", "id,name,amount,joined\nNEW-1,New Person,500,2026-12-01\n")
        db.expire_all()
        assert db.get_one(ModelRun, live[0].id).status == "archived"


def test_training_says_why_it_failed(company, monkeypatch):
    client = company("acme")

    def broken(*_):
        raise ValueError("the reason\nsecond line")

    monkeypatch.setattr(training, "train", broken)
    monkeypatch.setitem(training._trainings, client.org, training.Training("running"))
    training._run(client.org)
    assert get(client, "/imports")["training"] == {"status": "failed", "results": [], "error": "ValueError: the reason"}


def test_training_waits_for_a_restart_after_an_update(company, monkeypatch):
    client = company("acme")
    monkeypatch.setattr(code_version, "_started", 0)
    reply = client.post("/api/v1/models/train")
    assert reply.status_code == 409 and "Start RetainIQ" in reply.json()["detail"]
    assert training.state(client.org).status == "idle"
