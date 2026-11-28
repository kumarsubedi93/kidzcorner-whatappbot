import hashlib
import hmac
import json
from datetime import datetime, timezone

from app.assistant.ai import KeywordEngine, OpenAIEngine
from app.assistant.hours import is_office_open, next_opening
from app.assistant.urgency import detect_urgency
from app.extensions import db
from app.kidzcorner.client import HttpKidzCornerClient, load_school, school_cache
from app.models import Conversation, Handoff, Message
from app.security import sign
from app.whatsapp import gateway as gw

from .conftest import admin_headers, staff_named


def simulate(client, school, text, phone="9779811111111", **extra):
    resp = client.post(
        f"/api/admin/schools/{school.id}/simulator/messages",
        json={"parent_phone": phone, "parent_name": "Test Parent", "text": text, **extra},
        headers=admin_headers(),
    )
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


# ---------------------------------------------------------------- unit-ish
def test_urgency_keywords():
    assert detect_urgency("My son is sick today").category == "medical"
    assert detect_urgency("someone is bullying my daughter").category == "bullying"
    assert detect_urgency("मेरो छोरा बिरामी छ").is_urgent
    assert detect_urgency("I want to file a complaint").category == "complaint"
    assert not detect_urgency("What time does school start?").is_urgent
    assert not detect_urgency("I'll pay the fees tomorrow, still ok?").is_urgent


def test_office_hours():
    hours = {"mon": [["08:00", "16:00"]], "tue": [], "wed": [], "thu": [], "fri": [], "sat": [], "sun": []}
    monday_9am_npt = datetime(2026, 11, 23, 3, 15, tzinfo=timezone.utc)  # 09:00 Asia/Kathmandu
    assert is_office_open("Asia/Kathmandu", hours, [], monday_9am_npt)
    monday_night = datetime(2026, 11, 23, 14, 0, tzinfo=timezone.utc)
    assert not is_office_open("Asia/Kathmandu", hours, [], monday_night)
    nxt = next_opening("Asia/Kathmandu", hours, [], monday_night)
    assert nxt.weekday() == 0 and nxt.hour == 8 and nxt.day == 30


# ---------------------------------------------------------------- pipeline
def test_faq_answer_and_first_message_greeting(client, sunrise, always_open):
    out = simulate(client, sunrise, "What time does school start?")
    assert out["action"] == "answered"
    assert "8:00 AM" in out["reply"]
    assert out["reply"].startswith("Namaste")  # greeting on first contact
    out2 = simulate(client, sunrise, "when are the fees due")
    assert out2["action"] == "answered" and "10th" in out2["reply"]
    assert not out2["reply"].startswith("Namaste")


def test_unknown_question_is_handed_off(client, sunrise, always_open):
    out = simulate(client, sunrise, "Can my child bring a pet rabbit for show and tell?")
    assert out["action"] == "handoff"
    assert "I've passed your question to the school office" in out["reply"]
    h = db.session.get(Handoff, out["handoff_id"])
    assert h.reason == "no_answer" and h.priority == "normal"
    conv = db.session.get(Conversation, out["conversation_id"])
    assert conv.status == "needs_staff"


def test_closed_office_tells_parent_when(client, sunrise):
    sunrise.office_hours = {d: [] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    sunrise.office_hours["mon"] = [["08:00", "08:01"]]
    db.session.commit()
    school_cache.invalidate()
    out = simulate(client, sunrise, "Can my child bring a pet rabbit?")
    assert "closed right now" in out["reply"]


def test_urgent_goes_to_staff_without_ai(client, sunrise, always_open, monkeypatch):
    called = []
    monkeypatch.setattr(KeywordEngine, "answer", lambda *a, **k: called.append(1))
    out = simulate(client, sunrise, "My daughter got injured on the bus")
    assert out["action"] == "urgent" and not called
    h = db.session.get(Handoff, out["handoff_id"])
    assert h.priority == "urgent" and h.urgent_category == "medical"


def test_nepali_reply_language(client, sunrise, always_open):
    out = simulate(client, sunrise, "मेरो छोरा बिरामी छ")
    assert out["action"] == "urgent"
    assert "विद्यालय" in out["reply"]


def test_school_data_separation(client, sunrise, green, always_open):
    a = simulate(client, sunrise, "What are the school timings?", phone="9779822222222")
    b = simulate(client, green, "What are the school timings?", phone="9779822222222")
    assert "8:00 AM" in a["reply"] and "9:00 AM" in b["reply"]
    assert a["conversation_id"] != b["conversation_id"]
    # Green Valley has no uniform FAQ even though Sunrise does.
    c = simulate(client, green, "What is the uniform?", phone="9779822222222")
    assert c["action"] == "handoff"
    assert Message.query.filter_by(school_id=green.id).count() == 4
    assert Message.query.filter_by(school_id=sunrise.id).count() == 2


def test_takeover_pauses_assistant_and_staff_reply(client, sunrise, always_open):
    first = simulate(client, sunrise, "hello")
    assert first["action"] == "greeting"
    conv_id = first["conversation_id"]
    principal = staff_named("Sita Sharma")
    accounts = staff_named("Hari Karki")

    r = client.post(f"/api/admin/conversations/{conv_id}/takeover", headers=admin_headers(principal))
    assert r.get_json()["status"] == "taken_over"
    paused = simulate(client, sunrise, "What time does school start?")
    assert paused["action"] == "paused" and paused["reply"] is None

    denied = client.post(f"/api/admin/conversations/{conv_id}/reply", json={"text": "hi"}, headers=admin_headers(accounts))
    assert denied.status_code == 403

    ok = client.post(f"/api/admin/conversations/{conv_id}/reply", json={"text": "Hello, this is the principal."},
                     headers=admin_headers(principal))
    assert ok.status_code == 200 and ok.get_json()["ok"]
    staff_msgs = Message.query.filter_by(conversation_id=conv_id, sender="staff").all()
    assert len(staff_msgs) == 1 and staff_msgs[0].delivery_status == "sent"

    client.post(f"/api/admin/conversations/{conv_id}/release", headers=admin_headers(principal))
    assert simulate(client, sunrise, "What time does school start?")["action"] == "answered"


def test_assistant_switched_off(client, sunrise, always_open):
    client.put(f"/api/admin/schools/{sunrise.id}", json={"assistant_enabled": False}, headers=admin_headers())
    out = simulate(client, sunrise, "What time does school start?")
    assert out["action"] == "assistant_off" and out["reply"] is None


def test_unanswered_to_faq_applies_immediately(client, sunrise, always_open):
    out = simulate(client, sunrise, "Is there a swimming pool at school?")
    assert out["action"] == "handoff"
    load_school(sunrise.id)  # warm the cache
    staff = staff_named("Ram Thapa")
    r = client.post(f"/api/admin/handoffs/{out['handoff_id']}/convert",
                    json={"answer": "No, but students visit the city pool every Friday.", "keywords": "swimming, pool, swim"},
                    headers=admin_headers(staff))
    assert r.status_code == 403  # only the principal
    r = client.post(f"/api/admin/handoffs/{out['handoff_id']}/convert",
                    json={"answer": "No, but students visit the city pool every Friday.", "keywords": "swimming, pool, swim"},
                    headers=admin_headers(staff_named("Sita Sharma")))
    assert r.status_code == 201
    again = simulate(client, sunrise, "do you have a swimming pool?")
    assert again["action"] == "answered" and "Friday" in again["reply"]


def test_voice_without_openai_uses_mock_transcript_or_hands_off(client, sunrise, always_open):
    r = client.post(f"/api/admin/schools/{sunrise.id}/simulator/messages",
                    data={"parent_phone": "9779833333333", "mock_transcript": "when are fees due"},
                    headers=admin_headers(), content_type="multipart/form-data")
    assert r.get_json()["action"] == "answered"
    r = client.post(f"/api/admin/schools/{sunrise.id}/simulator/messages",
                    data={"parent_phone": "9779833333333"}, headers=admin_headers(), content_type="multipart/form-data")
    assert r.get_json()["action"] == "handoff"


def test_reports(client, sunrise, always_open):
    simulate(client, sunrise, "What time does school start?")
    simulate(client, sunrise, "My son is sick")
    simulate(client, sunrise, "Pet rabbit allowed?")
    rep = client.get(f"/api/admin/schools/{sunrise.id}/reports", headers=admin_headers()).get_json()
    assert rep["total_questions"] == 3
    assert rep["answered_by_assistant"] == 1
    assert rep["passed_to_staff"] == 2 and rep["urgent"] == 1
    assert rep["top_topics"][0]["topic"] == "timings"


def test_admin_requires_token(client):
    assert client.get("/api/admin/schools").status_code == 401


# ---------------------------------------------------------------- Meta webhook
def _meta_payload(pnid, text, msg_id="wamid.TEST1"):
    return {
        "object": "whatsapp_business_account",
        "entry": [{"id": "WABA", "changes": [{"field": "messages", "value": {
            "messaging_product": "whatsapp",
            "metadata": {"display_phone_number": "9779800000001", "phone_number_id": pnid},
            "contacts": [{"profile": {"name": "Asha"}, "wa_id": "9779844444444"}],
            "messages": [{"from": "9779844444444", "id": msg_id, "timestamp": "1700000000", "type": "text",
                          "text": {"body": text}}],
        }}]}],
    }


def test_meta_webhook_signature_and_idempotency(client, sunrise, always_open, monkeypatch):
    sent = []
    monkeypatch.setattr(gw.MetaCloudGateway, "send_text",
                        lambda self, school, to, text: sent.append((school.name, to, text)) or gw.SendResult(True, "wamid.OUT"))
    body = json.dumps(_meta_payload(sunrise.phone_number_id, "when are fees due?")).encode()
    assert client.post("/webhooks/whatsapp", data=body, content_type="application/json").status_code == 401
    sig = "sha256=" + hmac.new(b"meta-test-secret", body, hashlib.sha256).hexdigest()
    for _ in range(2):  # Meta may redeliver
        r = client.post("/webhooks/whatsapp", data=body, content_type="application/json",
                        headers={"X-Hub-Signature-256": sig})
        assert r.status_code == 200
    assert len(sent) == 1
    assert sent[0][0] == "Sunrise Primary School" and sent[0][1] == "9779844444444" and "10th" in sent[0][2]


def test_meta_webhook_verification(client):
    r = client.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=42")
    assert r.status_code == 200 and r.data == b"42"
    assert client.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=nope&hub.challenge=1").status_code == 403


# ---------------------------------------------------------------- signed KidzCorner channel
def _signed(secret, method, path, body=b""):
    return sign(secret, method, path, body, "kidzcorner")


def test_kidzcorner_endpoints_require_signature(client, sunrise, always_open):
    assert client.get("/api/v1/kidzcorner/health").status_code == 401
    bad = _signed("wrong-secret", "GET", "/api/v1/kidzcorner/health")
    assert client.get("/api/v1/kidzcorner/health", headers=bad).status_code == 401
    good = _signed("kc-to-assistant-test-secret", "GET", "/api/v1/kidzcorner/health")
    assert client.get("/api/v1/kidzcorner/health", headers=good).status_code == 200
    # replaying the same signed request is rejected
    assert client.get("/api/v1/kidzcorner/health", headers=good).status_code == 401

    conv = simulate(client, sunrise, "hello")["conversation_id"]
    body = json.dumps({"school_id": sunrise.id, "conversation_id": conv, "text": "Reply from KidzCorner",
                       "staff_id": staff_named("Ram Thapa").id}).encode()
    r = client.post("/api/v1/kidzcorner/messages", data=body, content_type="application/json",
                    headers=_signed("kc-to-assistant-test-secret", "POST", "/api/v1/kidzcorner/messages", body))
    assert r.status_code == 200, r.get_json()


class _FlaskSession:
    """requests.Session look-alike that routes to the Flask test client."""

    def __init__(self, client):
        self.client = client

    def request(self, method, url, data=None, headers=None, timeout=None):
        path = url.split("http://testserver", 1)[1]
        resp = self.client.open(path, method=method, data=data, headers=headers)

        class R:
            status_code = resp.status_code
            content = resp.data
            text = resp.get_data(as_text=True)

            def json(self_inner):
                return resp.get_json()

        return R()


def test_http_client_against_mock_kidzcorner(app, client, sunrise):
    kc = HttpKidzCornerClient("http://testserver/mock-kidzcorner", "assistant-to-kc-test-secret", "assistant",
                              session=_FlaskSession(client))
    ctx = kc.get_school_by_phone_number_id(sunrise.phone_number_id)
    assert ctx.name == "Sunrise Primary School" and len(ctx.faqs) == 9
    conv = kc.upsert_conversation(ctx.id, "9779855555555", "Bina", "simulator")
    assert conv.is_new
    mid = kc.log_message(ctx.id, conv.id, {"direction": "inbound", "sender": "parent", "body": "hi"})
    assert kc.recent_messages(ctx.id, conv.id)[0]["id"] == mid
    assert kc.create_handoff(ctx.id, {"conversation_id": conv.id, "question": "hi", "reason": "no_answer"})
    assert kc.get_school_by_phone_number_id("nope") is None
    bad = HttpKidzCornerClient("http://testserver/mock-kidzcorner", "wrong", "assistant", session=_FlaskSession(client))
    try:
        bad.get_school(ctx.id)
        raise AssertionError("expected failure")
    except Exception as exc:
        assert "401" in str(exc)


# ---------------------------------------------------------------- OpenAI guardrails
class _FakeOpenAI:
    def __init__(self, payload):
        self.payload = payload
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        class Msg:
            content = json.dumps(self.payload)

        class Choice:
            message = Msg()

        class Resp:
            choices = [Choice()]

        return Resp()


def test_openai_answer_must_cite_real_faq(app, sunrise):
    ctx = load_school(sunrise.id)
    engine = OpenAIEngine("k", "m", client=_FakeOpenAI(
        {"intent": "faq", "answered": True, "answer": "Fees are Rs 5000", "faq_ids": ["made-up"], "language": "en"}))
    res = engine.answer("how much are fees", ctx)
    assert not res.answered and res.answer == ""

    real_id = ctx.faqs[3].id
    engine = OpenAIEngine("k", "m", client=_FakeOpenAI(
        {"intent": "faq", "answered": True, "answer": "Fees are due by the 10th.", "faq_ids": [real_id], "language": "ne"}))
    res = engine.answer("fees kahile", ctx)
    assert res.answered and res.language == "ne"

    engine = OpenAIEngine("k", "m", client=_FakeOpenAI(
        {"intent": "faq", "answered": True, "answer": "x", "faq_ids": [real_id], "urgent": True, "urgent_category": "safety"}))
    res = engine.answer("someone strange waiting at gate", ctx)
    assert res.urgent and not res.answered
