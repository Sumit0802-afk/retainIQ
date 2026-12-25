"""Signup, codes, password reset, devices, two-step login and Google sign-in. Emails are caught, never sent."""

import re
import smtplib
import time
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import func, select, text, update

from app.api.deps import SESSION_COOKIE
from app.core import config
from app.core.config import settings
from app.core.security import password_problems, totp_code
from app.models import AuthCode, LoginEvent, OAuthAccount, Organization, User, UserSession
from app.services import mailer, oauth
from app.models.enums import CodePurpose
from app.services.codes import message_for
from app.services.email_template import new_password_advice, to_html
from app.services.auth import device_name, normal_phone, now
from scripts.test_email import file_problems
from tests.test_auth import PASSWORD, api, sign_in  # noqa: F401

STRONG = "Mango-Tree-42"
SIGNUP = {"name": "Neha Verma", "username": "neha.v", "email": "neha@shop.example", "phone": "+919876543210", "password": STRONG, "acceptTerms": True, "acceptPrivacy": True}
CHROME = {"user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140 Safari/537"}
FIREFOX = {"user-agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140"}


@pytest.fixture
def inbox(monkeypatch):
    messages = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: messages.append((to, subject, body)))
    return messages


def post(browser, path, status=200, **body):
    response = browser.post(f"/api/v1/auth/{path}", json=body)
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def latest_code(inbox):
    return re.search(r"code is (\d{6})", inbox[-1][2]).group(1)


def let_resend(db):
    db.execute(update(AuthCode).values(created_at=now() - timedelta(minutes=2)))


def join(browser, inbox, **changes):
    post(browser, "signup", 201, **{**SIGNUP, **changes})
    post(browser, "verify-email", 204, email=changes.get("email", SIGNUP["email"]), code=latest_code(inbox))


def test_signup_to_dashboard(api, db, inbox):  # noqa: F811
    browser = api()
    assert browser.get("/api/v1/auth/username?username=neha.v").json() == {"available": True}
    answer = post(browser, "signup", 201, **SIGNUP)
    assert answer["email"] == SIGNUP["email"] and inbox[0][0] == SIGNUP["email"]
    assert latest_code(inbox) not in str(answer) and SESSION_COOKIE not in browser.cookies

    early = post(browser, "login", identifier="neha.v", password=STRONG)
    assert early["step"] == "verify_email" and early["account"] is None and browser.get("/api/v1/auth/me").status_code == 401

    post(browser, "verify-email", 204, email=SIGNUP["email"], code=latest_code(inbox))
    for identifier in ("neha@shop.example", "NEHA.V", "9876543210", "+91 98765 43210"):
        assert post(api(), "login", identifier=identifier, password=STRONG)["step"] == "done"
    account = post(browser, "login", identifier="neha.v", password=STRONG)["account"]
    assert account["organization"]["name"] == "Neha Verma's workspace" and account["user"]["role"] == "admin"
    assert account["hasData"] is False and account["lastLogin"] is not None
    assert browser.get("/api/v1/customers").json()["rows"] == []
    assert db.scalar(select(User.password_hash).where(User.username == "neha.v")).startswith("$argon2id$")


def test_signup_rules(api, db, inbox):  # noqa: F811
    browser = api()
    for change in ({"username": "1neha"}, {"username": "a"}, {"email": "neha"}, {"phone": "+9112345"}, {"phone": "9876543210"}, {"acceptTerms": False}, {"acceptPrivacy": False}):
        post(browser, "signup", 422, **{**SIGNUP, **change})
    assert "a capital letter" in post(browser, "signup", 400, **{**SIGNUP, "password": "mango-tree-42"})["detail"]
    join(browser, inbox)
    assert post(browser, "signup", 409, **{**SIGNUP, "username": "other"})["detail"]["field"] == "email"
    assert post(browser, "signup", 409, **{**SIGNUP, "email": "new@shop.example", "username": "Neha.V"})["detail"]["field"] == "username"
    assert browser.get("/api/v1/auth/username?username=NEHA.v").json() == {"available": False}


def test_an_unconfirmed_signup_cannot_block_the_real_owner(api, db, inbox):  # noqa: F811
    before = db.scalar(select(func.count()).select_from(Organization))
    post(api(), "signup", 201, **{**SIGNUP, "username": "squatter", "password": "Not-The-Owner-1"})
    join(api(), inbox)
    assert db.scalar(select(func.count()).select_from(Organization)) == before + 1, "the first workspace is removed"
    post(api(), "login", 401, identifier=SIGNUP["email"], password="Not-The-Owner-1")


def test_code_limits(api, db, inbox):  # noqa: F811
    browser = api()
    token = post(browser, "signup", 201, **SIGNUP)["token"]
    good = latest_code(inbox)
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(5):
        post(browser, "verify-email", 400, email=SIGNUP["email"], code=wrong)
    assert "Too many" in post(browser, "verify-email", 429, email=SIGNUP["email"], code=good)["detail"]

    post(browser, "verify-email/resend", email=SIGNUP["email"])
    assert len(inbox) == 1, "no second email within a minute"
    let_resend(db)
    post(browser, "verify-email/resend", email=SIGNUP["email"])
    assert len(inbox) == 2
    db.execute(update(AuthCode).values(expires_at=now() - timedelta(seconds=1)))
    assert "expired" in post(browser, "verify-email", 400, email=SIGNUP["email"], code=latest_code(inbox))["detail"]

    post(browser, "signup/contact", 400, token=token, email="right@shop.example")


def test_change_email_before_confirming(api, db, inbox):  # noqa: F811
    browser = api()
    token = post(browser, "signup", 201, **SIGNUP)["token"]
    old = latest_code(inbox)
    post(browser, "signup/contact", 429, token=token, email=SIGNUP["email"])
    post(browser, "signup/contact", 409, token=token, email="asha@acme.example")
    post(browser, "signup/contact", token=token, email="right@shop.example")
    assert inbox[-1][0] == "right@shop.example"
    if old != latest_code(inbox):
        post(browser, "verify-email", 400, email="right@shop.example", code=old)
    post(browser, "verify-email", 204, email="right@shop.example", code=latest_code(inbox))


def test_forgot_password_by_code_and_by_link(api, db, inbox, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "website_url", "https://app.shop.example")
    join(api(), inbox)
    signed_in, _ = sign_in(api, "neha.v", STRONG)
    count = len(inbox)
    known, unknown = post(api(), "password/forgot", email=SIGNUP["email"]), post(api(), "password/forgot", email="nobody@shop.example")
    assert {**known, "email": ""} == {**unknown, "email": ""} and len(inbox) == count + 1

    token = post(api(), "password/check", email=SIGNUP["email"], code=latest_code(inbox))["token"]
    assert "used this password before" in post(api(), "password/reset", 400, token=token, password=STRONG)["detail"]
    post(api(), "password/reset", 204, token=token, password="Second-Mango-43")
    post(api(), "password/reset", 400, token=token, password="Third-Mango-44")
    assert signed_in.get("/api/v1/auth/me").status_code == 401, "every device is signed out"
    assert "was changed" in inbox[-1][1]

    let_resend(db)
    post(api(), "password/forgot", email=SIGNUP["email"])
    link = re.search(r"http\S+/reset-password\?token=(\S+)", inbox[-1][2]).group(1)
    post(api(), "password/check", token=link)
    assert "before" in post(api(), "password/reset", 400, token=link, password=STRONG)["detail"], "older passwords count too"
    post(api(), "password/reset", 204, token=link, password="Third-Mango-44")
    assert sign_in(api, "neha.v", "Third-Mango-44")[1].json()["step"] == "done"


def test_login_with_an_email_code(api, inbox):  # noqa: F811
    browser = api()
    post(browser, "login/code", email="asha@acme.example")
    code = latest_code(inbox)
    assert post(browser, "login/code/check", email="asha@acme.example", code=code)["account"]["user"]["name"] == "Asha Rao"
    post(api(), "login/code/check", 400, email="asha@acme.example", code=code)
    post(api(), "login/code/check", 400, email="nobody@acme.example", code=code)


def test_remember_me_and_idle_sign_out(api, db):  # noqa: F811
    short, response = sign_in(api, "asha@acme.example")
    assert "max-age" not in response.headers["set-cookie"].lower(), "the cookie ends with the browser"
    long = api()
    post(long, "login", identifier="asha@acme.example", password=PASSWORD, remember=True)
    db.execute(update(UserSession).values(last_seen_at=now() - timedelta(hours=2)))
    assert short.get("/api/v1/auth/me").status_code == 401 and long.get("/api/v1/auth/me").status_code == 200


def test_devices_and_history(api, db, inbox):  # noqa: F811
    first, second, stranger = api(), api(), api()
    first.headers.update(CHROME)
    second.headers.update(FIREFOX)
    post(first, "login", identifier="asha@acme.example", password=PASSWORD)
    assert not inbox, "the first sign-in is not a surprise"
    post(second, "login", 401, identifier="asha@acme.example", password="nope")
    post(second, "login", identifier="asha@acme.example", password=PASSWORD)
    assert "New sign-in" in inbox[-1][1] and "Firefox on Linux" in inbox[-1][2]

    events = first.get("/api/v1/auth/activity").json()
    assert [(e["succeeded"], e["warning"]) for e in events] == [(True, "new_device"), (False, None), (True, None)]
    devices = {d["device"]: d for d in first.get("/api/v1/auth/sessions").json()}
    assert devices["Chrome on Windows"]["current"] and not devices["Firefox on Linux"]["current"]

    post(stranger, "login", identifier="ravi@zenith.example", password=PASSWORD)
    assert stranger.delete(f"/api/v1/auth/sessions/{devices['Firefox on Linux']['id']}").status_code == 404
    post(first, "sessions/end-others", 204)
    assert second.get("/api/v1/auth/me").status_code == 401 and first.get("/api/v1/auth/me").status_code == 200


def test_change_password_keeps_only_this_device(api, inbox):  # noqa: F811
    here, _ = sign_in(api, "asha@acme.example")
    there, _ = sign_in(api, "asha@acme.example")
    post(here, "password", 400, current="wrong", password=STRONG)
    post(here, "password", 204, current=PASSWORD, password=STRONG)
    assert here.get("/api/v1/auth/me").status_code == 200 and there.get("/api/v1/auth/me").status_code == 401


def test_two_step_login(api, db, inbox):  # noqa: F811
    browser, _ = sign_in(api, "asha@acme.example")
    secret = post(browser, "two-factor/setup", password=PASSWORD)["secret"]
    step = int(time.time() // 30)
    recovery = post(browser, "two-factor/enable", code=totp_code(secret, step - 1))["codes"]
    assert len(set(recovery)) == 8

    other, response = sign_in(api, "asha@acme.example")
    assert response.json() == {"step": "two_factor", "account": None, "verify": None}
    assert other.get("/api/v1/auth/me").status_code == 401, "the password alone opens nothing"
    post(other, "login/two-factor", 400, code=totp_code(secret, step - 1))
    waiting = other.cookies[SESSION_COOKIE]
    assert post(other, "login/two-factor", code=totp_code(secret, step))["step"] == "done"
    assert other.cookies[SESSION_COOKIE] != waiting

    lost_phone, _ = sign_in(api, "asha@acme.example")
    post(lost_phone, "login/two-factor", code=recovery[0])
    again, _ = sign_in(api, "asha@acme.example")
    post(again, "login/two-factor", 400, code=recovery[0])
    for _ in range(4):
        post(again, "login/two-factor", 400, code="123123")
    post(again, "login/two-factor", 429, code=recovery[1])

    post(browser, "two-factor/disable", 400, password="wrong")
    post(browser, "two-factor/disable", 204, password=PASSWORD)
    assert sign_in(api, "asha@acme.example")[1].json()["step"] == "done"


def test_other_websites_are_refused(api):  # noqa: F811
    browser, _ = sign_in(api, "asha@acme.example")
    assert browser.post("/api/v1/auth/logout", headers={"origin": "https://evil.example"}).status_code == 403
    assert browser.get("/api/v1/auth/me").status_code == 200
    assert browser.post("/api/v1/auth/logout", headers={"origin": "http://localhost:3000"}).status_code == 204


def test_viewers_cannot_change_data(api, db):  # noqa: F811
    db.execute(update(User).where(User.email == "asha@acme.example").values(role="viewer"))
    browser, _ = sign_in(api, "asha@acme.example")
    assert browser.get("/api/v1/campaigns").status_code == 200
    assert browser.post("/api/v1/offers", json={"customerId": "C1", "offer": "Discount", "message": "15% off for three months"}).status_code == 403


def test_google_sign_in(api, db, monkeypatch, inbox):  # noqa: F811
    browser = api()
    assert browser.get("/api/v1/auth/oauth/google").status_code == 404
    monkeypatch.setattr(settings, "google_client_id", "id")
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("secret"))
    person = oauth.Person("g-1", "asha@acme.example", "Asha")
    monkeypatch.setattr(oauth, "fetch_person", lambda provider, code, verifier: person)

    def visit(browser, state=None):
        start = browser.get("/api/v1/auth/oauth/google", follow_redirects=False)
        query = parse_qs(urlparse(start.headers["location"]).query)
        assert query["redirect_uri"] == ["http://localhost:8000/api/v1/auth/oauth/google/callback"] and "secret" not in start.headers["location"]
        return browser.get(f"/api/v1/auth/oauth/google/callback?code=x&state={state or query['state'][0]}", follow_redirects=False)

    assert visit(api(), state="forged").headers["location"].endswith("/login?error=cancelled")
    assert visit(browser).headers["location"].endswith("/dashboard")
    assert browser.get("/api/v1/auth/me").json()["user"]["name"] == "Asha Rao", "the confirmed email links to the existing account"
    assert db.scalar(select(func.count()).select_from(OAuthAccount)) == 1

    post(api(), "signup", 201, **SIGNUP)
    person = oauth.Person("g-2", SIGNUP["email"], "Neha")
    newcomer = api()
    visit(newcomer)
    account = newcomer.get("/api/v1/auth/me").json()
    assert account["user"]["hasPassword"] is False, "a password from an unconfirmed signup must not survive"
    post(api(), "login", 401, identifier=SIGNUP["email"], password=STRONG)


def test_production_without_email_says_so(api, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "app_env", "production")
    assert "can't send emails" in post(api(), "signup", 503, **SIGNUP)["detail"]
    assert api().get("/api/v1/auth/options").json() == {"google": False, "github": False, "sms": False, "email": "off"}


def test_small_helpers():
    assert totp_code("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59 // 30) == "287082", "the example from RFC 6238"
    assert password_problems(STRONG) == [] and "nothing from your username or email" in password_problems("Nehav-1234", "nehav")
    assert normal_phone("98765 43210") == "+919876543210" and normal_phone("neha99") is None
    assert device_name("") == "Unknown device" and device_name(CHROME["user-agent"]) == "Chrome on Windows"


def test_failed_logins_are_flagged(api, db, inbox):  # noqa: F811
    for _ in range(3):
        sign_in(api, "asha@acme.example", "guess")
    sign_in(api, "asha@acme.example")
    assert db.scalar(select(LoginEvent.warning).where(LoginEvent.succeeded)) == "after_wrong_passwords"


@pytest.mark.parametrize(("query", "status", "words"), [("SELECT 1 / 0", 500, "API window"), ("SELECT missing FROM users", 503, "needs an update")])
def test_a_crash_still_reaches_the_website(api, monkeypatch, query, status, words):  # noqa: F811
    """Without CORS headers the browser would only say that the server can't be reached."""
    monkeypatch.setattr("app.services.auth.find_user", lambda db, _: db.execute(text(query)))
    reply = api().post("/api/v1/auth/verify-email", json={"email": "a@shop.example", "code": "123456"}, headers={"Origin": "http://localhost:3000"})
    assert reply.status_code == status and words in reply.json()["detail"]
    assert reply.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_email_uses_the_login_and_the_sender_separately(monkeypatch):
    """Providers such as Brevo give a login that isn't the sender's address."""
    calls = {}

    class Server:
        def __init__(self, host, port, timeout):
            calls["host"] = host

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def starttls(self, context):
            calls["checked"] = context.check_hostname

        def login(self, user, password):
            if password == "wrong":
                raise smtplib.SMTPAuthenticationError(535, b"Authentication failed")
            calls["login"] = user

        def send_message(self, message):
            calls["message"] = message

    monkeypatch.setattr(smtplib, "SMTP", Server)
    for name, value in {"smtp_host": "smtp-relay.brevo.com", "smtp_user": "1a2b@smtp-brevo.com", "smtp_password": SecretStr("key"), "mail_from": "me@shop.example"}.items():
        monkeypatch.setattr(settings, name, value)
    mailer.send_email("neha@shop.example", "Hello", "Your code is 123456")
    assert calls["login"] == "1a2b@smtp-brevo.com" and calls["message"]["From"] == "RetainIQ <me@shop.example>" and calls["checked"]
    assert [part.get_content_type() for part in calls["message"].walk()] == ["multipart/alternative", "text/plain", "text/html"]
    assert calls["message"]["Date"] and calls["message"]["Auto-Submitted"] == "auto-generated" and calls["message"]["Message-ID"] is None

    monkeypatch.setattr(settings, "smtp_password", SecretStr("wrong"))
    with pytest.raises(mailer.DeliveryError) as failure:
        mailer.send_email("neha@shop.example", "Hello", "Hi")
    assert "login or key is wrong" in str(failure.value)
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(mailer.DeliveryError, match="Try again in a minute"):
        mailer.send_email("neha@shop.example", "Hello", "Hi")


def test_brevo_key_sends_over_https_and_never_shows_the_key(monkeypatch, caplog):
    sent = []
    answer = {"status_code": 201, "json": {"messageId": "1"}}

    def post_to_brevo(url, **options):
        sent.append((url, options))
        return httpx.Response(**answer)

    monkeypatch.setattr(httpx, "post", post_to_brevo)
    monkeypatch.setattr(smtplib, "SMTP", lambda *_, **__: pytest.fail("SMTP was used"))
    for name, value in {"smtp_host": "smtp-relay.brevo.com", "brevo_api_key": SecretStr("xkeysib-secret\n"), "mail_from": "me@shop.example"}.items():
        monkeypatch.setattr(settings, name, value)
    assert mailer.email_delivery() == "email"
    mailer.send_email("neha@shop.example", "Hello", "Your code is 123456")
    url, options = sent[0]
    assert url == "https://api.brevo.com/v3/smtp/email" and options["headers"]["api-key"] == "xkeysib-secret"
    assert options["json"]["sender"] == {"name": "RetainIQ", "email": "me@shop.example"} and options["json"]["to"] == [{"email": "neha@shop.example"}]
    assert "123456" in options["json"]["textContent"] and ">123456<" in options["json"]["htmlContent"]

    for status, message, advice in [
        (401, "Key not found", "BREVO_API_KEY is wrong"), (401, "unrecognised IP address 1.2.3.4", "Authorized IPs"),
        (400, "Sender is not valid", "Verify that address"), (403, "Your SMTP account is not yet activated", "not activated"), (402, "Not enough credits", "300 emails"),
    ]:
        answer = {"status_code": status, "json": {"message": message}}
        with pytest.raises(mailer.DeliveryError, match=advice):
            mailer.send_email("neha@shop.example", "Hello", "Hi")
    monkeypatch.setattr(settings, "brevo_api_key", SecretStr("xkeysib-\nsecret"))
    with pytest.raises(mailer.DeliveryError, match="isn't allowed"):
        mailer.send_email("neha@shop.example", "Hello", "Hi")
    monkeypatch.setattr(httpx, "post", lambda *_, **__: (_ for _ in ()).throw(httpx.ConnectTimeout("timed out")))
    monkeypatch.setattr(settings, "brevo_api_key", SecretStr("xkeysib-secret"))
    with pytest.raises(mailer.DeliveryError, match="Brevo didn't answer"):
        mailer.send_email("neha@shop.example", "Hello", "Hi")
    assert "secret" not in caplog.text


def test_email_check_names_the_problem_and_hides_the_key(api, monkeypatch):  # noqa: F811
    check = lambda: api().get("/api/v1/health/email").json()  # noqa: E731
    sent = []
    answer = [201, "{}"]

    def post_to_brevo(url, **options):
        sent.append(options["json"])
        return httpx.Response(answer[0], text=answer[1])

    monkeypatch.setattr(httpx, "post", post_to_brevo)
    for name, value in {"app_env": "production", "smtp_host": "smtp-relay.brevo.com", "smtp_port": 2525, "mail_from": "me@shop.example"}.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setenv("BREVO_KEY", "xkeysib-secret")
    assert "a similar name" in check()["problem"] and "BREVO_KEY" not in check()["problem"] and not sent
    monkeypatch.setattr(settings, "smtp_password", SecretStr("xkeysib-secret"))
    assert "is in SMTP_PASSWORD" in check()["problem"]
    monkeypatch.setattr(settings, "brevo_api_key", SecretStr("xkeysib-secret"))
    assert check() == {"status": "accepted", "through": "Brevo API", "problem": ""} and sent[0]["headers"]["X-Sib-Sandbox"] == "drop"
    answer[:] = [401, '{"message":"Key not found xkeysib-secret"}']
    found = check()
    assert found["status"] == "failed" and "BREVO_API_KEY is wrong" in found["problem"] and "secret" not in str(found)


def test_new_email_settings_apply_without_a_restart(monkeypatch, tmp_path):
    path = tmp_path / ".env"
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setattr(config, "ENV_FILE", path)
    monkeypatch.setitem(config.Settings.model_config, "env_file", path)
    monkeypatch.setattr(config, "_loaded", None)
    for name in config.Settings.model_fields:
        monkeypatch.setattr(settings, name, getattr(settings, name))
    path.write_text("SMTP_HOST=mail.example\n")
    assert mailer.email_delivery() == "email" and settings.smtp_host == "mail.example"


def test_env_mistakes_are_named(tmp_path):
    path = tmp_path / ".env"
    (tmp_path / ".env.txt").write_text("SMTP_HOST=x")
    assert ".env.txt" in file_problems(path)[0]
    path.write_text("\ufeffSMTP_HOST=mail.example\n#SMTP_USER=me\nSMTP_PASSWORD=x\nMAIL_FROM=a@b.c\nSMTP_HOST=\n", encoding="utf-8")
    found = " ".join(file_problems(path))
    assert "SMTP_HOST is in .env 2 times" in found and "SMTP_USER has a #" in found


def test_password_is_followed_by_an_emailed_code(api, db, inbox, monkeypatch):  # noqa: F811
    email = "neha@shop.co"
    join(api(), inbox, email=email)
    browser, count = api(), len(inbox)
    answer = post(browser, "login", identifier="neha.v", password=STRONG)
    assert answer["step"] == "email_code" and answer["account"] is None and answer["verify"]["email"] == email
    assert inbox[-1][0] == email and browser.get("/api/v1/auth/me").status_code == 401
    # Pressing the button twice keeps the first code.
    post(browser, "login", identifier="neha.v", password=STRONG)
    assert len(inbox) == count + 1
    assert post(browser, "login/code/check", email=email, code=latest_code(inbox))["step"] == "done"
    assert browser.get("/api/v1/auth/me").status_code == 200
    # Signing in again straight away sends a new one.
    post(api(), "login", identifier=email, password=STRONG)
    assert len(inbox) > count + 1 and inbox[-1][1] == "Your RetainIQ sign-in code"

    monkeypatch.setattr(settings, "login_email_code", False)
    assert post(api(), "login", identifier=email, password=STRONG)["step"] == "done"


def test_a_code_that_was_not_sent_can_be_asked_for_again(api, db, inbox, monkeypatch):  # noqa: F811
    join(api(), inbox, email="neha@shop.co")
    working = mailer.send_email

    def fail(*_):
        raise mailer.DeliveryError("The email couldn't be sent.")

    monkeypatch.setattr(mailer, "send_email", fail)
    post(api(), "login", 502, identifier="neha.v", password=STRONG)
    monkeypatch.setattr(mailer, "send_email", working)
    count = len(inbox)
    post(api(), "login", identifier="neha.v", password=STRONG)
    assert len(inbox) == count + 1


def test_email_design_escapes_names_and_only_links_to_us():
    html = to_html("Hello", f"Hi <b>x</b> https://bad.example/a\n\nYour code is 123456\n\nOpen this:\n{settings.website_url}/reset-password?token=abc")
    assert "<b>x" not in html and 'href="https://bad' not in html
    assert ">123456<" in html and f'href="{settings.website_url}/reset-password?token=abc"' in html


@pytest.mark.parametrize(("sender", "host", "risky"), [
    ("RetainIQ <me@gmail.com>", "smtp-relay.brevo.com", True), ("me@gmail.com", "email-smtp.ap-south-1.amazonaws.com", True),
    ("me@gmail.com", "smtp.gmail.com", False), ("hello@retainiq.example", "smtp-relay.brevo.com", False),
])
def test_a_free_address_through_another_provider_is_a_spam_risk(monkeypatch, sender, host, risky):
    monkeypatch.setattr(settings, "mail_from", sender)
    monkeypatch.setattr(settings, "smtp_host", host)
    assert bool(mailer.spam_risk()) is risky


def test_emails_link_to_the_website_only_when_it_is_online(monkeypatch):
    text = lambda: message_for(CodePurpose.RESET_PASSWORD, "Neha", "123456", "abc")[1] + new_password_advice()  # noqa: E731
    monkeypatch.setattr(settings, "website_url", "http://localhost:3000")
    assert "http" not in text()
    monkeypatch.setattr(settings, "website_url", "https://app.shop.example")
    assert "https://app.shop.example/reset-password?token=abc" in text() and "https://app.shop.example/forgot-password" in text()
