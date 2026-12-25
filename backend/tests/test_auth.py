"""Login, logout, and the wall between companies."""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.api.deps import SESSION_COOKIE, get_db
from app.core.security import account_limiter, hash_password, login_limiter, request_limiter, two_factor_limiter, verify_password
from app.main import app
from app.models import Customer, Subscription, User, UserSession
from app.services.snapshot import clear_snapshots
from scripts.create_user import create_user
from scripts.seed import seed
from tests.test_api import CAMPAIGN

PASSWORD = "correct horse battery"
OPEN_PATHS = {"/api/v1/health", "/api/v1/health/database", "/api/v1/health/email"} | {f"/api/v1/auth/{p}" for p in (
    "options", "username", "signup", "signup/contact", "verify-email", "verify-email/resend", "login", "login/code", "login/code/check", "login/two-factor", "logout",
    "password/forgot", "password/check", "password/reset")}


@pytest.fixture
def api(db):
    """Two companies, each with one user. Every call to `api()` is a new browser."""
    for email, name, company in [("asha@acme.example", "Asha Rao", "Acme"), ("ravi@zenith.example", "Ravi Shah", "Zenith")]:
        create_user(db, email, PASSWORD, name, company)
    clear_snapshots()
    for limiter in (login_limiter, account_limiter, two_factor_limiter, request_limiter):
        limiter.clear()
    app.dependency_overrides[get_db] = lambda: db
    yield lambda: TestClient(app)
    app.dependency_overrides.clear()
    clear_snapshots()
    for limiter in (login_limiter, account_limiter, two_factor_limiter, request_limiter):
        limiter.clear()


def sign_in(api, email, password=PASSWORD):
    browser = api()
    return browser, browser.post("/api/v1/auth/login", json={"identifier": email, "password": password})


def add_customers(db, email, *codes):
    user = db.scalar(select(User).where(User.email == email))
    for code in codes:
        customer = Customer(organization_id=user.organization_id, code=code, name=f"{code} of {email}", email=f"{code}@test.example", signup_date=date(2026, 1, 1))
        db.add(customer)
        db.flush()
        db.add(Subscription(customer_id=customer.id, plan="Premium", billing_cycle="Monthly", mrr=999, start_date=customer.signup_date))
    db.flush()


def test_password_hashes():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second and PASSWORD not in first
    assert verify_password(PASSWORD, first) and verify_password(PASSWORD, second)
    assert not verify_password("wrong", first) and not verify_password(PASSWORD, None)


def test_every_endpoint_needs_a_login(api):
    """Reads the endpoints from the API itself, so a new one can't be left open by mistake."""
    paths = {(m.upper(), path) for path, methods in app.openapi()["paths"].items() for m in methods}
    assert len(paths) > 15
    for method, path in paths:
        if path in OPEN_PATHS:
            continue
        url = path.replace("{campaign_id}", "1").replace("{customer_id}", "CUST1").replace("{report_id}", "churn").replace("{session_id}", "1")
        assert api().request(method, url).status_code == 401, f"{method} {path} works without a login"


def test_login_and_logout(api, db):
    browser, response = sign_in(api, " Asha@ACME.example ")
    assert response.status_code == 200, response.text
    account = response.json()["account"]
    assert account["user"]["name"] == "Asha Rao" and account["organization"]["name"] == "Acme"
    assert account["user"]["role"] == "admin" and account["hasData"] is False
    assert PASSWORD not in response.text and "argon2" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    token = browser.cookies[SESSION_COOKIE]
    assert db.scalar(select(UserSession.token_hash)) != token

    assert browser.get("/api/v1/auth/me").status_code == 200
    assert browser.post("/api/v1/auth/logout").status_code == 204
    assert browser.get("/api/v1/auth/me").status_code == 401
    assert TestClient(app, cookies={SESSION_COOKIE: token}).get("/api/v1/auth/me").status_code == 401, "a copied cookie must stop working too"


def test_wrong_logins_look_the_same(api):
    _, wrong_password = sign_in(api, "asha@acme.example", "wrong password")
    _, unknown_email = sign_in(api, "nobody@acme.example")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_guessing_is_blocked(api):
    for _ in range(5):
        assert sign_in(api, "asha@acme.example", "guess")[1].status_code == 401
    assert sign_in(api, "ASHA@acme.example")[1].status_code == 429, "blocked even with the right password"
    assert sign_in(api, "ravi@zenith.example")[1].status_code == 200, "other people are not affected"


def test_ended_sessions_stop_working(api, db):
    browser, _ = sign_in(api, "asha@acme.example")
    db.execute(update(UserSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    assert browser.get("/api/v1/auth/me").status_code == 401

    browser, _ = sign_in(api, "asha@acme.example")
    create_user(db, "asha@acme.example", "a brand new password", None, None)
    assert browser.get("/api/v1/auth/me").status_code == 401, "a new password signs out every browser"

    browser, _ = sign_in(api, "asha@acme.example", "a brand new password")
    db.execute(update(User).where(User.email == "asha@acme.example").values(is_active=False))
    assert browser.get("/api/v1/auth/me").status_code == 401


def test_users_without_a_password_cannot_sign_in(api, db):
    db.execute(update(User).where(User.email == "asha@acme.example").values(password_hash=None))
    assert sign_in(api, "asha@acme.example")[1].status_code == 401


def test_companies_see_only_their_own_data(api, db):
    add_customers(db, "asha@acme.example", "CUST1", "CUST2")
    add_customers(db, "ravi@zenith.example", "CUST1", "CUST9")
    asha, _ = sign_in(api, "asha@acme.example")
    ravi, _ = sign_in(api, "ravi@zenith.example")

    rows = lambda browser: {(c["id"], c["name"]) for c in browser.get("/api/v1/customers").json()["rows"]}
    assert rows(asha) == {("CUST1", "CUST1 of asha@acme.example"), ("CUST2", "CUST2 of asha@acme.example")}
    assert rows(ravi) == {("CUST1", "CUST1 of ravi@zenith.example"), ("CUST9", "CUST9 of ravi@zenith.example")}
    assert asha.get("/api/v1/customers/CUST9").status_code == 404
    assert asha.post("/api/v1/offers", json={"customerId": "CUST9", "offer": "Discount", "message": "15% off for three months"}).status_code == 404

    campaign = asha.post("/api/v1/campaigns", json={**CAMPAIGN, "segment": "premium"}).json()
    assert campaign["owner"] == "Asha Rao" and campaign["audience"] == 2
    url = f"/api/v1/campaigns/{campaign['id']}"
    assert ravi.get("/api/v1/campaigns").json() == []
    assert ravi.get(url).status_code == ravi.delete(url).status_code == ravi.patch(url, json={"status": "paused"}).status_code == 404
    assert asha.get(url).json()["status"] == "scheduled"


def test_a_company_without_customers_loads_every_page(api):
    browser, _ = sign_in(api, "asha@acme.example")
    for path in ["meta", "customers", "segments", "simulator/pools", "analytics/ltv", "analytics/dashboard", "analytics/churn", "campaigns", "models", "notifications",
                 "reports/analytics", "reports/churn", "reports/ltv", "reports/revenue"]:
        response = browser.get(f"/api/v1/{path}")
        assert response.status_code == 200, f"{path}: {response.text}"
    assert browser.post("/api/v1/assistant/messages", json={"question": "Why are customers churning?"}).status_code == 200


def test_profile_and_organization(api, db):
    create_user(db, "meera@acme.example", PASSWORD, "Meera", "acme")
    asha, _ = sign_in(api, "asha@acme.example")
    meera, _ = sign_in(api, "meera@acme.example")
    assert asha.patch("/api/v1/auth/me", json={"name": "Asha R", "phone": ""}).json()["user"]["name"] == "Asha R"
    company = {"name": "Acme India", "website": "https://acme.example", "industry": "Retail", "size": "11 to 50", "timezone": "Asia/Kolkata"}
    assert asha.patch("/api/v1/auth/organization", json=company).status_code == 200
    assert meera.get("/api/v1/auth/me").json()["organization"]["name"] == "Acme India"
    assert meera.patch("/api/v1/auth/organization", json=company).status_code == 403


def test_create_user_script(api, db):
    with pytest.raises(SystemExit, match="already belongs to Acme"):
        create_user(db, "asha@acme.example", PASSWORD, None, "Zenith")
    with pytest.raises(SystemExit, match="scripts.seed"):
        create_user(db, "demo@retainiq.example", PASSWORD, None, None)


def test_reset_keeps_logins(api, db):
    seed(db, 20, 7, date(2026, 12, 15), reset=False)
    create_user(db, "demo@retainiq.example", PASSWORD, "Demo User", None)
    seed(db, 20, 7, date(2026, 12, 15), reset=True)
    _, response = sign_in(api, "demo@retainiq.example")
    assert response.status_code == 200 and response.json()["account"]["hasData"] is True
