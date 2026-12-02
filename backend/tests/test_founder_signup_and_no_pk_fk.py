"""Tests for Version 1 Part 2: Founder Self-Registration, Account Settings, and PK/FK-free nullable MySQL schema."""

from sqlalchemy import inspect, text

from tests.conftest import PASSWORD, login

API = "/api/v1"


def test_all_tables_have_no_primary_keys_or_foreign_keys_and_are_nullable(seeded):
    with seeded() as s:
        insp = inspect(s.bind)
        tables = insp.get_table_names()
        assert len(tables) >= 65
        for tbl in tables:
            pk_cols = insp.get_pk_constraint(tbl).get("constrained_columns") or []
            fks = insp.get_foreign_keys(tbl)
            assert pk_cols == [], f"{tbl} still has PRIMARY KEY on {pk_cols}"
            assert fks == [], f"{tbl} still has FOREIGN KEYs: {fks}"

        non_nullable = s.execute(
            text(
                "SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME != 'alembic_version' "
                "AND IS_NULLABLE = 'NO' "
                "AND EXTRA NOT LIKE '%auto_increment%' "
                "AND EXTRA NOT LIKE '%GENERATED%'"
            )
        ).fetchall()
        assert non_nullable == [], f"Unexpected NOT NULL columns: {non_nullable}"

        # Verify tables can be cleared in any order without PK/FK errors
        s.execute(text("DELETE FROM tasks"))
        s.execute(text("DELETE FROM projects"))
        s.commit()


def test_founder_self_registration_and_account_settings(client, as_user):
    # 1. Self-register a brand-new Founder
    email = "newfounder@example.com"
    res = client.post(
        f"{API}/auth/founder-signup",
        json={"full_name": "New Founder", "email": email, "password": PASSWORD},
    )
    assert res.status_code == 201, res.text

    # 2. Sign in as the new Founder
    headers = login(client, email, PASSWORD)
    me = client.get(f"{API}/auth/me", headers=headers).json()
    assert "owner" in me["roles"]
    assert me["rank"] >= 120

    # 3. Non-Founder cannot use /auth/me/email (403)
    forbid = client.patch(
        f"{API}/auth/me/email",
        headers=as_user("ceo"),
        json={"new_email": "ceonew@example.com"},
    )
    assert forbid.status_code == 403

    # 4. Founder updates their own email -> 204, new email works
    new_email = "founder.updated@example.com"
    upd = client.patch(
        f"{API}/auth/me/email",
        headers=headers,
        json={"new_email": new_email},
    )
    assert upd.status_code == 204, upd.text

    headers2 = login(client, new_email, PASSWORD)
    me2 = client.get(f"{API}/auth/me", headers=headers2).json()
    assert me2["user"]["email"] == new_email

    # 5. Founder updates their password from Account Settings -> new password works
    new_pw = "FounderNew@9876!"
    cp = client.post(
        f"{API}/auth/change-password",
        headers=headers2,
        json={"current_password": PASSWORD, "new_password": new_pw},
    )
    assert cp.status_code == 204, cp.text
    headers3 = login(client, new_email, new_pw)
    assert client.get(f"{API}/auth/me", headers=headers3).json()["user"]["email"] == new_email
