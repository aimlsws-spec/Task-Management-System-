"""Tests for Task & Project voice notes (audio recording / attachment for description & special note)."""

from datetime import date, timedelta

from .helpers import ABC, API, HR1, eid

WEBM_SAMPLE = b"\x1a\x45\xdf\xa3" + b"\x00" * 64
MP3_SAMPLE = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" * 8
M4A_SAMPLE = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00M4A " + b"\x00" * 32
OGG_SAMPLE = b"OggS\x00\x02" + b"\x00" * 40
WAV_SAMPLE = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32


def test_task_creation_with_voice_note_without_typing_description(client, as_user, seeded):
    due = str(date.today() + timedelta(days=4))
    abc_id = eid(seeded, ABC)

    # Without description AND without voice notes -> 422
    bad = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={"title": "Voice Only Validation", "description": "", "assignee_id": abc_id, "due_date": due},
    )
    assert bad.status_code == 422, bad.text

    # Upload description voice note + special_note voice note as drafts
    up_desc = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("brief.webm", WEBM_SAMPLE, "audio/webm")},
        data={"purpose": "description", "duration_seconds": "18"},
    )
    assert up_desc.status_code == 201, up_desc.text
    desc_vn = up_desc.json()
    assert desc_vn["purpose"] == "description"
    assert desc_vn["duration_seconds"] == 18

    up_note = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("special.m4a", M4A_SAMPLE, "audio/mp4")},
        data={"purpose": "special_note", "duration_seconds": "9"},
    )
    assert up_note.status_code == 201, up_note.text
    note_vn = up_note.json()

    # Create task with empty text description & special_note because voice notes carry both
    created = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={
            "title": "Build Audio Playback Widget",
            "description": "",
            "assignee_id": abc_id,
            "priority": "high",
            "due_date": due,
            "voice_note_ids": [desc_vn["id"], note_vn["id"]],
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()["task"]
    assert task["description"] == ""
    assert len(task["voice_notes"]) == 2
    assert {v["purpose"] for v in task["voice_notes"]} == {"description", "special_note"}

    # Assignee (abc) can stream both audio files inline
    stream = client.get(f"{API}/voice-notes/{desc_vn['id']}/stream", headers=as_user("abc"))
    assert stream.status_code == 200
    assert stream.content == WEBM_SAMPLE

    # Unrelated employee (hr1) out of task visibility CANNOT stream it
    forbidden = client.get(f"{API}/voice-notes/{desc_vn['id']}/stream", headers=as_user("hr1"))
    assert forbidden.status_code in (403, 404)

    # Another user cannot steal someone else's draft voice note
    draft_other = client.post(
        f"{API}/voice-notes",
        headers=as_user("manager"),
        files={"file": ("mgr.mp3", MP3_SAMPLE, "audio/mpeg")},
        data={"purpose": "description"},
    ).json()
    steal = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={
            "title": "Steal Draft Voice",
            "description": "",
            "assignee_id": abc_id,
            "due_date": due,
            "voice_note_ids": [draft_other["id"]],
        },
    )
    assert steal.status_code in (403, 422)


def test_project_and_point_assignment_with_voice_notes(client, as_user, seeded):
    abc_id = eid(seeded, ABC)
    ends = str(date.today() + timedelta(days=10))

    up_proj = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("project-brief.ogg", OGG_SAMPLE, "audio/ogg")},
        data={"purpose": "description", "duration_seconds": "42"},
    )
    assert up_proj.status_code == 201, up_proj.text

    up_proj_note = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("project-note.wav", WAV_SAMPLE, "audio/wav")},
        data={"purpose": "special_note", "duration_seconds": "12"},
    )
    assert up_proj_note.status_code == 201, up_proj_note.text

    proj_res = client.post(
        f"{API}/projects",
        headers=as_user("owner"),
        json={
            "name": "Voice Enabled Project",
            "ends_on": ends,
            "member_ids": [abc_id],
            "voice_note_ids": [up_proj.json()["id"], up_proj_note.json()["id"]],
            "points": [{"title": "Setup Audio CDN"}],
        },
    )
    assert proj_res.status_code == 201, proj_res.text
    pr = proj_res.json()
    assert len(pr["voice_notes"]) == 2
    assert client.get(f"{API}/voice-notes/{up_proj.json()['id']}/stream", headers=as_user("abc")).status_code == 200
    assert client.get(f"{API}/voice-notes/{up_proj.json()['id']}/stream", headers=as_user("hr1")).status_code in (403, 404)

    # Assigning a project point as a task with a Special Note voice note
    point_id = pr["points"][0]["id"]
    up_pt = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("pt-note.webm", WEBM_SAMPLE, "audio/webm")},
        data={"purpose": "special_note"},
    ).json()
    assigned = client.post(
        f"{API}/projects/{pr['id']}/points/{point_id}/assign",
        headers=as_user("owner"),
        json={"assignee_id": abc_id, "priority": "high", "voice_note_ids": [up_pt["id"]]},
    )
    assert assigned.status_code == 201, assigned.text
    pt_task = assigned.json()["task"]
    assert any(v["id"] == up_pt["id"] and v["purpose"] == "special_note" for v in pt_task["voice_notes"])


def test_rejects_spoofed_non_audio_upload_and_allows_delete_by_owner(client, as_user):
    bad = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("fake.webm", b"not-a-real-webm-header-payload", "audio/webm")},
        data={"purpose": "description"},
    )
    assert bad.status_code == 415

    good = client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("valid.mp3", MP3_SAMPLE, "audio/mpeg")},
        data={"purpose": "general"},
    )
    assert good.status_code == 201
    vid = good.json()["id"]

    # Out-of-scope user cannot delete
    assert client.delete(f"{API}/voice-notes/{vid}", headers=as_user("abc")).status_code in (403, 404)
    # Uploader can delete draft
    assert client.delete(f"{API}/voice-notes/{vid}", headers=as_user("owner")).status_code == 204
