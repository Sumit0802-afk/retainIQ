"""The assistant with a pretend Gemini, so these tests need no key and no internet."""

import json

import httpx2
import pytest
from google.genai import errors, types
from pydantic import SecretStr

from app.api.deps import SESSION_COOKIE
from app.core.config import settings
from app.models import Organization, User
from app.services import ai_assistant
from app.services.auth import start_session
from app.services.fact_check import figures, find_problems
from tests.test_api import client, get  # noqa: F401


class FakeGemini:
    """Plays back prepared replies and keeps what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.sent = []
        self.asked = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.sent.append(list(contents))
        self.asked.append(model)
        self.config = config
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model", parts=[reply]))])


def call(name, **args):
    return types.Part(function_call=types.FunctionCall(id="call-1", name=name, args=args), thought_signature=b"signed")


@pytest.fixture
def ask(client, monkeypatch):  # noqa: F811
    def run(gemini, question="Which customers should I call this week?", history=()):
        monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
        monkeypatch.setattr(ai_assistant, "RETRY_AFTER_SECONDS", 0)
        monkeypatch.setattr(ai_assistant, "make_client", lambda: gemini)
        response = client.post("/api/v1/assistant/messages", json={"question": question, "history": list(history)})
        assert response.status_code == 200, response.text
        return response.json()

    return run


def results(gemini):
    return gemini.sent[-1][-1].parts[0].function_response


def test_gemini_answers_from_our_data(ask, client):  # noqa: F811
    gemini = FakeGemini(call("find_customers", segment="at-risk", sort="revenue_at_risk", limit=3), types.Part(text="Call these customers first."))
    reply = ask(gemini)
    assert reply["text"] == "Call these customers first." and "note" not in reply
    assert len(reply["table"]["rows"]) == 3
    assert reply["links"] == [{"label": "View customers", "href": "/customers?segment=at-risk"}]

    everyone = get(client, "/customers?segment=at-risk&page_size=200")["rows"]
    top = sorted(everyone, key=lambda c: -c["churnProbability"] * c["mrr"])[:3]
    sent = results(gemini)
    assert sent.id == "call-1"
    assert [c["name"] for c in sent.response["listed"]] == [c["name"] for c in top] == [row[0] for row in reply["table"]["rows"]]
    # Gemini's own message must go back unchanged, signature included.
    assert gemini.sent[-1][-2].parts[0].thought_signature == b"signed"


def test_every_tool_runs_and_hides_emails(ask, client):  # noqa: F811
    person = get(client, "/customers?page_size=1")["rows"][0]
    for name, args in [("get_overview", {"range": "90d"}), ("find_customers", {"status": "cancelled"}), ("get_customer", {"customer_id": person["id"]}),
                       ("get_leaving_risk", {}), ("get_ltv", {}), ("get_segments", {}), ("get_campaigns", {})]:
        gemini = FakeGemini(call(name, **args), types.Part(text="ok"))
        ask(gemini)
        sent = json.dumps(results(gemini).response)
        assert "error" not in sent and "@" not in sent, (name, sent)


def test_wrong_arguments_go_back_to_gemini(ask):
    for bad in [call("find_customers", segment="nope"), call("get_overview", range="1y"), call("drop_table"), call("get_ltv", extra=1), call("get_customer", customer_id="X")]:
        gemini = FakeGemini(bad, types.Part(text="ok"))
        assert ask(gemini)["text"] == "ok"
        assert "error" in results(gemini).response


def test_follow_up_questions_keep_the_chat(ask):
    gemini = FakeGemini(types.Part(text="ok"))
    ask(gemini, "And the second one?", [{"role": "user", "text": "Top customers?"}, {"role": "assistant", "text": "Asha, Ravi"}])
    assert [(c.role, c.parts[0].text) for c in gemini.sent[0]] == [("user", "Top customers?"), ("model", "Asha, Ravi"), ("user", "And the second one?")]


@pytest.mark.parametrize("problem, words", [
    (errors.ClientError(429, {"error": {"message": "quota"}}), "usage limit"),
    (errors.ClientError(400, {"error": {"message": "API key not valid."}}), "refused the API key"),
    (errors.ServerError(503, {"error": {"message": "busy"}}), "very busy"),
    (errors.ServerError(504, {"error": {"message": "Deadline expired"}}), "too long"),
    (ConnectionError("offline"), "couldn't be reached"),
    (call("get_ltv"), "too many steps"),
    (types.Part(text=""), "empty answer"),
])
def test_basic_reply_when_gemini_fails(ask, problem, words):
    reply = ask(FakeGemini(problem), "Show top high-risk customers")
    assert words in reply["note"]
    assert "leaving risk of" in reply["text"]


BUSY = errors.ServerError(503, {"error": {"message": "high demand"}})
SLOW = errors.ServerError(504, {"error": {"message": "Deadline expired"}})
LIMIT = errors.ClientError(429, {"error": {"message": "quota"}})


@pytest.mark.parametrize("problems, models", [
    ([BUSY], ["main", "main"]),
    ([BUSY, BUSY], ["main", "main", "spare"]),
    ([LIMIT], ["main", "spare"]),
    ([BUSY, SLOW], ["main", "main", "spare"]),
    ([httpx2.ReadTimeout("slow")], ["main", "spare"]),
    ([BUSY, BUSY, BUSY], ["main", "main", "spare", "last"]),
    ([call("find_customers"), BUSY], ["main", "main", "main"]),
])
def test_busy_model_is_retried_then_replaced(ask, monkeypatch, problems, models):
    monkeypatch.setattr(settings, "gemini_model", "main")
    monkeypatch.setattr(settings, "gemini_fallback_models", "spare, last")
    gemini = FakeGemini(*problems, types.Part(text="ok"))
    reply = ask(gemini)
    assert reply == {"text": "ok"}
    assert gemini.asked == models
    assert len(gemini.sent[-1]) == 1


def test_no_key_uses_the_basic_reply(client):  # noqa: F811
    reply = client.post("/api/v1/assistant/messages", json={"question": "Show top high-risk customers"}).json()
    assert "GEMINI_API_KEY" in reply["note"] and reply["table"]


# The fact check

TWO = [{"matching": "183", "listed": [
    {"customer_id": "CUST0000001", "name": "Dev Chatterjee", "company": "Tarang Labs", "leaving_risk": "66%", "monthly_revenue": "₹5,229", "ltv": "₹1.6L"},
    {"customer_id": "CUST0000002", "name": "Dev Naidu", "company": "Coral Analytics", "leaving_risk": "28%", "monthly_revenue": "₹5,727", "ltv": "₹28,579"},
]}, {"change": "+3.2%", "at_risk_means": "leaving risk of 15% or more in the next 30 days"}]
NAMES = ["Dev Chatterjee", "Dev Naidu", "Pranav Kulkarni"]


@pytest.mark.parametrize("text", [
    "Dev Chatterjee comes first, with a 66% risk and ₹5,229 a month. Dev Naidu is next at 28 percent.",
    "Call Dev Chatterjee first, whose LTV is ₹1.6 lakh. These 2 customers matter most.",
    "183 customers match. Revenue grew 3% and at risk means 15% or more in 30 days.",
    "Dev Naidu pays Rs. 5,727 (₹5727).",
    "Dev Chatterjee's risk is high.",
    "I can't help with that.",
])
def test_supported_answers_pass(text):
    assert find_problems(text, TWO, "Who?", [], NAMES) == []


@pytest.mark.parametrize("text, problem", [
    ("Dev Chatterjee has a 28% risk.", "28% for Dev Chatterjee"),
    ("Dev Naidu pays Rs.9,000 a month.", "Rs.9,000 for Dev Naidu"),
    ("Together they pay ₹10,956.", "₹10,956"),
    ("There are 184 customers.", "184"),
    ("The risk is 183%.", "183%"),
    ("Call Dev Kulkarni first.", "Dev Kulkarni"),
    ("Call Pranav Kulkarni first.", "Pranav Kulkarni"),
])
def test_unsupported_answers_are_found(text, problem):
    assert find_problems(text, TWO, "Who?", [], NAMES) == [problem]


def test_earlier_ai_answers_are_not_proof():
    history = [{"role": "user", "text": "Is 77 a lot?"}, {"role": "assistant", "text": "Dev Naidu pays ₹8,888."}]
    assert find_problems("Dev Naidu pays ₹8,888, and 77 is a lot.", [], "Sure?", history, NAMES) == ["₹8,888"]


def test_figures_are_read_in_indian_units():
    assert [(f.value, f.kind) for f in figures("₹1.45Cr, 2 lakh, 1,60,000 and ६६%")] == [(pytest.approx(1.45e7), "money"), (2e5, "money"), (160000, "plain"), (66, "percent")]


def test_wrong_figure_is_corrected(ask):
    gemini = FakeGemini(call("get_ltv"), types.Part(text="Average LTV is ₹98,76,543."), types.Part(text="Sorry, here is the forecast."))
    reply = ask(gemini)
    assert reply["text"] == "Sorry, here is the forecast." and "note" not in reply
    assert "₹98,76,543" in gemini.sent[-1][-1].parts[0].text


def test_answer_that_stays_wrong_is_never_shown(ask):
    wrong = types.Part(text="They pay ₹98,76,543.")
    reply = ask(FakeGemini(call("find_customers"), wrong))
    assert "98,76,543" not in reply["text"] and reply["table"] and "didn't match" in reply["note"]
    reply = ask(FakeGemini(wrong), "Show top high-risk customers")
    assert "98,76,543" not in reply["text"] and reply["note"].startswith("Basic reply")


def test_assistant_stays_inside_the_company(ask, client, db):  # noqa: F811
    ours = get(client, "/customers?page_size=200")["rows"]
    other = Organization(name="Other", slug="other")
    db.add(other)
    db.flush()
    stranger = User(organization_id=other.id, email="s@other.example", full_name="S", role="admin")
    db.add(stranger)
    db.flush()
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, start_session(db, stranger))
    assert get(client, "/customers")["total"] == 0

    tools = [("get_overview", {}), ("find_customers", {"status": "all", "limit": 10}), ("find_customers", {"search": ours[0]["name"]}),
             ("get_customer", {"customer_id": ours[0]["id"]}), ("get_leaving_risk", {"range": "12m"}), ("get_ltv", {}), ("get_segments", {}), ("get_campaigns", {})]
    for name, args in tools:
        gemini = FakeGemini(call(name, **args), types.Part(text="ok"))
        reply = ask(gemini)
        told = json.dumps([results(gemini).response, reply], ensure_ascii=False)
        assert not [c["name"] for c in ours if c["name"] in told or c["email"] in told], name
    client.cookies.clear()
    assert client.post("/api/v1/assistant/messages", json={"question": "Top customers?"}).status_code == 401

