from app.models import Parent

from .conftest import admin_headers


def _say(client, school, text, phone="9779811111111"):
    r = client.post(f"/api/admin/schools/{school.id}/simulator/messages",
                    json={"parent_phone": phone, "parent_name": "Asha Gurung", "text": text}, headers=admin_headers())
    return r.get_json()


def test_full_enrolment_flow(client, sunrise, always_open):
    pid = Parent.query.filter_by(school_id=sunrise.id, phone="9779811111111").first().id
    r = client.post(f"/api/admin/parents/{pid}/enrolment-invite", json={"channel": "simulator"}, headers=admin_headers())
    assert r.status_code == 200 and r.get_json()["mode"] == "buttons"

    out = _say(client, sunrise, "Yes, I'm interested")
    assert out["action"] == "enrolment" and "How old" in out["reply"]
    assert "number" in _say(client, sunrise, "not sure")["reply"]          # bad age, asked again
    assert "address" in _say(client, sunrise, "She is 4 years old")["reply"]
    assert "email" in _say(client, sunrise, "Ward 4, Baneshwor, Kathmandu")["reply"]
    assert "doesn't look like" in _say(client, sunrise, "asha-at-mail")["reply"]
    done = _say(client, sunrise, "asha@example.com")
    assert "https://kidzcorner.live/" in done["reply"] and "Child's age: 4" in done["reply"]

    p = Parent.query.get(pid)
    assert (p.enrol_status, p.child_age, p.address, p.email) == ("completed", 4, "Ward 4, Baneshwor, Kathmandu", "asha@example.com")
    # afterwards, normal questions go back to the FAQ assistant
    assert _say(client, sunrise, "When are fees due?")["action"] != "enrolment"


def test_decline_and_stop(client, sunrise, always_open):
    pid = Parent.query.filter_by(school_id=sunrise.id, phone="9779811111111").first().id
    client.post(f"/api/admin/parents/{pid}/enrolment-invite", json={"channel": "simulator"}, headers=admin_headers())
    assert "change your mind" in _say(client, sunrise, "Not right now")["reply"]
    assert "won't receive promotional" in _say(client, sunrise, "Stop messages")["reply"]
    assert Parent.query.get(pid).opted_out is True
    r = client.post(f"/api/admin/parents/{pid}/enrolment-invite", json={"channel": "simulator"}, headers=admin_headers())
    assert r.status_code == 409


def test_unknown_number_can_start_enrolment(client, sunrise, always_open):
    out = _say(client, sunrise, "yes, i'm interested", phone="9779800000123")
    assert out["action"] == "enrolment"
    assert Parent.query.filter_by(school_id=sunrise.id, phone="9779800000123").first().enrol_status == "asked_age"


def test_urgent_beats_enrolment(client, sunrise, always_open):
    _say(client, sunrise, "Yes, I'm interested")
    assert _say(client, sunrise, "My son has a fever and was sent home")["action"] == "urgent"


def test_typed_yes_after_invite(client, sunrise, always_open):
    pid = Parent.query.filter_by(school_id=sunrise.id, phone="9779811111111").first().id
    client.post(f"/api/admin/parents/{pid}/enrolment-invite", json={"channel": "simulator"}, headers=admin_headers())
    assert "How old" in _say(client, sunrise, "YES")["reply"]


def test_plain_yes_without_invite_goes_to_faq(client, sunrise, always_open):
    assert _say(client, sunrise, "yes")["action"] != "enrolment"


def test_buttons_fall_back_to_text_when_display_name_pending(client, sunrise, monkeypatch):
    from app.extensions import db
    from app.kidzcorner.client import school_cache
    from app.security import encrypt
    from app.whatsapp.gateway import MetaCloudGateway, SendResult

    sunrise.phone_number_id, sunrise.access_token_enc = "123456789", encrypt("token")
    db.session.commit()
    school_cache.invalidate()
    _say(client, sunrise, "Hi")  # opens the 24-hour window
    sent = []
    monkeypatch.setattr(MetaCloudGateway, "send_buttons", lambda *a, **k: SendResult(ok=False, error='HTTP 400: {"code":131037}'))
    monkeypatch.setattr(MetaCloudGateway, "send_text", lambda self, s, to, text: sent.append(text) or SendResult(ok=True, wa_message_id="w"))
    pid = Parent.query.filter_by(school_id=sunrise.id, phone="9779811111111").first().id
    r = client.post(f"/api/admin/parents/{pid}/enrolment-invite", json={"channel": "whatsapp"}, headers=admin_headers()).get_json()
    assert r["ok"] and r["mode"] == "text" and "Reply *YES*" in sent[-1]


def test_dev_mode_sends_simple_text(app, client, sunrise, monkeypatch):
    from app.extensions import db
    from app.kidzcorner.client import school_cache
    from app.security import encrypt
    from app.whatsapp.gateway import MetaCloudGateway, SendResult

    app.config["WHATSAPP_MODE"] = "dev"
    sunrise.phone_number_id, sunrise.access_token_enc = "123456789", encrypt("token")
    db.session.commit()
    school_cache.invalidate()
    texts = []
    no = lambda *a, **k: (_ for _ in ()).throw(AssertionError("dev mode must not use templates or buttons"))
    monkeypatch.setattr(MetaCloudGateway, "send_template", no)
    monkeypatch.setattr(MetaCloudGateway, "send_buttons", no)
    monkeypatch.setattr(MetaCloudGateway, "send_text", lambda self, s, to, text: texts.append(text) or SendResult(ok=True, wa_message_id="w"))
    pid = Parent.query.filter_by(school_id=sunrise.id, phone="9779811111111").first().id

    g = client.post(f"/api/admin/parents/{pid}/greeting", headers=admin_headers()).get_json()
    i = client.post(f"/api/admin/parents/{pid}/enrolment-invite", json={}, headers=admin_headers()).get_json()
    assert g["mode"] == "text" and i["mode"] == "text"
    assert texts[0] == sunrise.greeting and "Reply *YES*" in texts[1]
