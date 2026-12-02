"""Tests for multi-assignee task creation (including shared voice notes) and Product Owner removal."""

from datetime import date, timedelta

from sqlalchemy import select

from app.modules.rbac.models import Role
from .helpers import ABC, API, HR1, eid

WEBM_SAMPLE = b"\x1a\x45\xdf\xa3" + b"\x00" * 64


def test_multi_assignee_task_creation_shares_voice_notes_safely(client, as_user, seeded):
    due = str(date.today() + timedelta(days=5))
    abc_id = eid(seeded, ABC)
    hr1_id = eid(seeded, HR1)

    up = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("multi.webm", WEBM_SAMPLE, "audio/webm")},
        data={"purpose": "description", "duration_seconds": "9"},
    )
    assert up.status_code == 201, up.text
    vn_id = up.json()["id"]

    res = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={
            "title": "Team Security Audit",
            "description": "",
            "voice_note_ids": [vn_id],
            "assignee_ids": [abc_id, hr1_id],
            "priority": "high",
            "due_date": due,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["count"] == 2
    assert len(body["tasks"]) == 2
    t1, t2 = body["tasks"][0], body["tasks"][1]
    assert {t1["assignee"]["id"], t2["assignee"]["id"]} == {abc_id, hr1_id}
    assert len(t1["voice_notes"]) == 1
    assert len(t2["voice_notes"]) == 1
    assert t1["voice_notes"][0]["id"] != t2["voice_notes"][0]["id"]

    # Deleting the voice note from task 1 keeps task 2's audio stream intact on disk
    del_r = client.delete(f"{API}/voice-notes/{t1['voice_notes'][0]['id']}", headers=as_user("owner"))
    assert del_r.status_code == 204, del_r.text
    stream_r = client.get(f"{API}/voice-notes/{t2['voice_notes'][0]['id']}/stream", headers=as_user("hr1"))
    assert stream_r.status_code == 200
    assert stream_r.content == WEBM_SAMPLE


def test_product_owner_role_removed(client, seeded, as_user):
    with seeded() as s:
        assert s.scalar(select(Role).where(Role.code == "product_owner")) is None
    assert client.get(f"{API}/product-owner/stats", headers=as_user("owner")).status_code == 404
