from app.extensions import db
from app.kidzcorner.client import school_cache
from app.security import encrypt
from app.whatsapp.gateway import MetaCloudGateway, SendResult

from .conftest import admin_headers


def test_parent_crud(client, sunrise):
    url = f"/api/admin/schools/{sunrise.id}/parents"
    seeded = client.get(url, headers=admin_headers()).get_json()
    assert [p["name"] for p in seeded] == ["Asha Gurung"]

    r = client.post(url, json={"name": "Maya Rai", "phone": "+977-984 1234567", "child_name": "Anu"}, headers=admin_headers())
    assert r.status_code == 201
    pid = r.get_json()["id"]
    assert r.get_json()["phone"] == "9779841234567"

    assert client.post(url, json={"name": "Dup", "phone": "9779841234567"}, headers=admin_headers()).status_code == 409
    assert client.post(url, json={"name": "Bad", "phone": "12ab"}, headers=admin_headers()).status_code == 400

    r = client.put(f"/api/admin/parents/{pid}", json={"phone": "9779840000000"}, headers=admin_headers())
    assert r.get_json()["phone"] == "9779840000000"
    assert client.delete(f"/api/admin/parents/{pid}", headers=admin_headers()).status_code == 204
    assert len(client.get(url, headers=admin_headers()).get_json()) == 1


def test_greeting_needs_connected_number(client, sunrise):
    pid = client.get(f"/api/admin/schools/{sunrise.id}/parents", headers=admin_headers()).get_json()[0]["id"]
    r = client.post(f"/api/admin/parents/{pid}/greeting", headers=admin_headers())
    assert r.status_code == 409


def test_greeting_uses_template_on_first_contact(app, client, sunrise, monkeypatch):
    sunrise.phone_number_id = "123456789"
    sunrise.access_token_enc = encrypt("token")
    db.session.commit()
    school_cache.invalidate()
    sent = {}

    def fake_template(self, school, to, name, language="en_US"):
        sent.update(to=to, name=name, language=language)
        return SendResult(ok=True, wa_message_id="wamid.test")

    monkeypatch.setattr(MetaCloudGateway, "send_template", fake_template)
    pid = client.get(f"/api/admin/schools/{sunrise.id}/parents", headers=admin_headers()).get_json()[0]["id"]
    r = client.post(f"/api/admin/parents/{pid}/greeting", headers=admin_headers())
    body = r.get_json()
    assert r.status_code == 200 and body["mode"] == "template" and body["ok"]
    assert sent == {"to": "9779811111111", "name": "hello_world", "language": "en_US"}
    conv = client.get(f"/api/admin/conversations/{body['conversation_id']}?as=parent", headers=admin_headers()).get_json()
    assert conv["channel"] == "whatsapp" and conv["messages"][-1]["info"]["kind"] == "greeting"
