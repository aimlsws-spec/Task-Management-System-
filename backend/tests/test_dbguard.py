"""A database that is behind the app gives a clear 503 (not a mystery 500), and server errors still carry CORS headers."""

from app.core import dbguard

ORIGIN = {"Origin": "http://localhost:5173"}


def test_an_outdated_database_answers_503_with_cors_headers(client, monkeypatch):
    monkeypatch.setattr(dbguard, "check", lambda: (False, "The database is not up to date: it is at version 0011, this app needs 0012."))
    r = client.post("/api/v1/auth/login", json={"email": "owner@demo.example.com", "password": "x"}, headers=ORIGIN)
    assert r.status_code == 503 and r.json()["code"] == "DB_OUTDATED" and "0011" in r.json()["message"]
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    h = client.get("/healthz")
    assert h.status_code == 503  # outdated database reports realistic 503 status
    assert h.json()["status"] == "degraded"
    assert h.json()["database"] == "outdated"


def test_healthz_reports_the_database_state(client):
    assert client.get("/healthz").json()["database"] == "ok"


def test_an_unexpected_error_is_json_and_readable_cross_origin(client, monkeypatch):
    from app.modules.auth import service

    def boom(*a, **k):
        raise RuntimeError("table login_otps does not exist")

    monkeypatch.setattr(service, "check_credentials", boom)
    monkeypatch.setattr(service, "login", boom)
    r = client.post("/api/v1/auth/login", json={"email": "owner@demo.example.com", "password": "x"}, headers=ORIGIN)
    assert r.status_code == 500 and r.json()["code"] in ("INTERNAL_ERROR", "INTERNAL") and r.json().get("request_id")
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_healthz_returns_live_runtime_and_schema_details(client, monkeypatch):
    h = client.get("/healthz")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["db_connected"] is True
    assert isinstance(body["db_latency_ms"], (int, float))
    assert body["schema"]["up_to_date"] is True
    assert body["schema"]["expected_revision"] is not None
    assert body["schema"]["current_revision"] == body["schema"]["expected_revision"]
    assert isinstance(body["uptime_seconds"], (int, float))
    assert body["checked_at"].endswith("Z")

    # Outdated DB reports HTTP 503 + status=degraded, database=outdated with real message
    with monkeypatch.context() as mp:
        mp.setattr(dbguard, "check", lambda: (False, "Schema behind"))
        h_deg = client.get("/healthz")
        assert h_deg.status_code == 503
        assert h_deg.json()["status"] == "degraded"
        assert h_deg.json()["database"] == "outdated"
        assert h_deg.json()["message"] == "Schema behind"

    # Unreachable DB reports HTTP 503 + status=error + database=error (never cached 'ok')
    from app.core import db as core_db

    def fail_session():
        raise RuntimeError("MySQL connection refused")

    monkeypatch.setattr(core_db, "SessionLocal", fail_session)
    h_err = client.get("/healthz")
    assert h_err.status_code == 503
    err_body = h_err.json()
    assert err_body["status"] == "error"
    assert err_body["database"] == "error"
    assert err_body["db_connected"] is False
    assert "MySQL connection refused" in err_body["message"]

    # API guard also returns 503 DB_UNAVAILABLE when dbguard.check() hits a live DB exception
    try:
        dbguard.reset()
        monkeypatch.setattr(core_db, "SessionLocal", fail_session)
        api_err = client.post("/api/v1/auth/login", json={"email": "owner@demo.example.com", "password": "x"}, headers=ORIGIN)
        assert api_err.status_code == 503
        assert api_err.json()["code"] == "DB_UNAVAILABLE"
    finally:
        monkeypatch.undo()
        dbguard.reset()
