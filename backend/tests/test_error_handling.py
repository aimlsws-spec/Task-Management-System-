"""Verify clear, user-friendly error handling across authentication, validation, HTTP routes, and OTP."""

from sqlalchemy import select

from app.modules.auth.models import User


def test_login_distinguishes_unknown_user_wrong_password_inactive_and_locked(client, seeded):
    # 1. Unknown / new user trying to sign in before creating account
    r_ghost = client.post("/api/v1/auth/login", json={"email": "newperson@demo.example.com", "password": "SomePassword@1"})
    assert r_ghost.status_code == 401
    assert r_ghost.json()["code"] == "USER_NOT_FOUND"
    assert "User not available" in r_ghost.json()["message"]

    # 2. Existing user with wrong password gets remaining attempts
    r_bad = client.post("/api/v1/auth/login", json={"email": "abc@demo.example.com", "password": "WrongPassword!1"})
    assert r_bad.status_code == 401
    assert r_bad.json()["code"] == "INCORRECT_PASSWORD"
    assert "Incorrect password" in r_bad.json()["message"]
    assert "attempt" in r_bad.json()["message"]

    # 3. Lockout after 5 failures gives explicit locked message
    for _ in range(4):
        client.post("/api/v1/auth/login", json={"email": "abc@demo.example.com", "password": "WrongPassword!1"})
    r_locked = client.post("/api/v1/auth/login", json={"email": "abc@demo.example.com", "password": "Demo@12345!"})
    assert r_locked.status_code == 401
    assert r_locked.json()["code"] == "ACCOUNT_LOCKED"
    assert "locked" in r_locked.json()["message"].lower()

    # 4. Deactivated user gets clear deactivation message
    with seeded() as s:
        u = s.scalar(select(User).where(User.email == "hr1@demo.example.com"))
        u.is_active = False
        s.commit()
    r_inact = client.post("/api/v1/auth/login", json={"email": "hr1@demo.example.com", "password": "Demo@12345!"})
    assert r_inact.status_code == 401
    assert r_inact.json()["code"] == "ACCOUNT_INACTIVE"
    assert "deactivated" in r_inact.json()["message"].lower()


def test_validation_and_http_errors_return_human_friendly_messages(client, as_user):
    # Invalid email format on login shows readable field error (never opaque "Invalid request")
    bad_val = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "x"})
    assert bad_val.status_code == 422
    body = bad_val.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] != "Invalid request"
    assert "Email" in body["message"]

    # Missing required field on task creation names the exact field clearly
    bad_task = client.post("/api/v1/tasks", headers=as_user("owner"), json={"title": "ab"})
    assert bad_task.status_code == 422
    tbody = bad_task.json()
    assert tbody["code"] == "VALIDATION_ERROR"
    assert "Title" in tbody["message"] or "Assignee" in tbody["message"]

    # 404 and 405 return standard structured JSON messages
    r404 = client.get("/api/v1/does-not-exist", headers=as_user("owner"))
    assert r404.status_code == 404
    assert r404.json()["code"] == "NOT_FOUND"

    r405 = client.delete("/api/v1/auth/login")
    assert r405.status_code == 405
    assert r405.json()["code"] == "METHOD_NOT_ALLOWED"
