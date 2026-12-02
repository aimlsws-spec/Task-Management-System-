"""Tests for Feature 1: Founder Multi-Company Management, Logo Upload,
Automatic Code Generation, Authorized Leadership Invitations, Company Editing and Deletion.
"""

import io
import pytest
from sqlalchemy import select

from app.modules.auth.models import User
from app.modules.auth.service import hash_password
from app.modules.org.models import Company, CompanyCEO, Department, Employee
from app.modules.rbac.models import Role, UserRole

API = "/api/v1"
PW = "Demo@12345!"


def test_logo_upload_and_serving(client, as_user, seeded):
    from sqlalchemy import inspect
    from app.modules.org.companies_router import _logos_dir

    headers = as_user("owner")
    fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
    files = {"file": ("test_logo.png", io.BytesIO(fake_png), "image/png")}

    res = client.post(
        f"{API}/companies/upload-logo",
        headers=headers,
        files=files,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert "logo_url" in data
    assert "/api/v1/companies/logos/" in data["logo_url"]

    # Verify company_logos has no primary key and no foreign keys
    with seeded() as s:
        insp = inspect(s.bind)
        assert insp.get_pk_constraint("company_logos")["constrained_columns"] == []
        assert insp.get_foreign_keys("company_logos") == []

    # Verify serving the logo from disk cache & database fallback when local disk file is absent
    filename = data["logo_url"].split("/")[-1]
    disk_file = _logos_dir() / filename
    assert disk_file.is_file()
    get_res = client.get(f"{API}/companies/logos/{filename}")
    assert get_res.status_code == 200
    assert get_res.content == fake_png
    assert "max-age=86400" in get_res.headers.get("cache-control", "")

    # Simulate fresh deployment where local uploads/logos/ directory does not contain the file
    disk_file.unlink()
    assert not disk_file.exists()
    get_db_res = client.get(f"{API}/companies/logos/{filename}")
    assert get_db_res.status_code == 200
    assert get_db_res.content == fake_png
    assert "max-age=86400" in get_db_res.headers.get("cache-control", "")

    assert client.get(f"{API}/companies/logos/nonexistent_logo_file.png").status_code == 404


def test_create_company_auto_code_and_leadership(client, as_user, seeded):
    headers = as_user("owner")

    # 1. Create company without code, inviting an EXISTING user as authorized leadership
    payload = {
        "name": "Alpha Innovations",
        "logo_url": "https://example.com/logo.png",
        "authorized_email": "ceo@demo.example.com",
        "post_name": "Managing Director",
    }
    res = client.post(f"{API}/companies", headers=headers, json=payload)
    assert res.status_code == 201, res.text
    c_data = res.json()
    company_id = c_data["id"]
    assert c_data["name"] == "Alpha Innovations"
    assert c_data["code"].startswith("alpha")

    # Check leadership returned in leaders list for existing user
    assert len(c_data["leaders"]) == 1
    assert c_data["leaders"][0]["email"] == "ceo@demo.example.com"
    assert c_data["leaders"][0]["post_name"] == "Managing Director"

    # 2. Edit company details
    patch_payload = {
        "name": "Alpha Innovations Global",
        "is_active": True,
    }
    patch_res = client.patch(f"{API}/companies/{company_id}", headers=headers, json=patch_payload)
    assert patch_res.status_code == 200, patch_res.text
    assert patch_res.json()["name"] == "Alpha Innovations Global"

    # 3. Cross-company leadership invitation
    # Create another company and authorize the SAME leader with a different post
    payload2 = {
        "name": "Beta Ventures",
        "authorized_email": "ceo@demo.example.com",
        "post_name": "Executive Vice President",
    }
    res2 = client.post(f"{API}/companies", headers=headers, json=payload2)
    assert res2.status_code == 201, res2.text
    c2_data = res2.json()
    beta_id = c2_data["id"]
    assert len(c2_data["leaders"]) == 1
    assert c2_data["leaders"][0]["email"] == "ceo@demo.example.com"

    # 4. Invite non-existing user (creates role_invite)
    payload3 = {
        "name": "Gamma Systems",
        "authorized_email": "future_ceo@example.com",
        "post_name": "Chief Operating Officer",
    }
    res3 = client.post(f"{API}/companies", headers=headers, json=payload3)
    assert res3.status_code == 201, res3.text
    gamma_id = res3.json()["id"]

    # Verify role_invite exists for future_ceo
    inv_res = client.get(f"{API}/role-invites", headers=headers)
    assert inv_res.status_code == 200
    invites_list = inv_res.json()
    assert any(i["email"] == "future_ceo@example.com" and i["company_id"] == gamma_id for i in invites_list)

    # Verify company ceos / leaders endpoint includes pending invite!
    gamma_ceos_res = client.get(f"{API}/companies/{gamma_id}/ceos", headers=headers)
    assert gamma_ceos_res.status_code == 200
    gamma_leaders = gamma_ceos_res.json()
    assert len(gamma_leaders) == 1
    assert gamma_leaders[0]["email"] == "future_ceo@example.com"
    assert gamma_leaders[0]["post_name"] == "Chief Operating Officer"
    assert gamma_leaders[0]["is_pending"] is True
    assert gamma_leaders[0]["invite_id"] is not None

    # Verify Founder can appoint additional leader via POST /companies/{company_id}/ceos
    add_ceo_res = client.post(
        f"{API}/companies/{gamma_id}/ceos",
        headers=headers,
        json={"email": "coo_candidate@example.com", "post_name": "VP Operations"},
    )
    assert add_ceo_res.status_code == 201
    gamma_ceos_res2 = client.get(f"{API}/companies/{gamma_id}/ceos", headers=headers)
    gamma_leaders2 = gamma_ceos_res2.json()
    assert len(gamma_leaders2) == 2
    emails = [l["email"] for l in gamma_leaders2]
    assert "future_ceo@example.com" in emails
    assert "coo_candidate@example.com" in emails

    # 5. Delete company
    del_res = client.delete(f"{API}/companies/{company_id}", headers=headers)
    assert del_res.status_code == 204

    # Verify deleted
    get_res = client.get(f"{API}/companies/{company_id}", headers=headers)
    assert get_res.status_code == 404

    # Clean up beta and gamma
    client.delete(f"{API}/companies/{beta_id}", headers=headers)
    client.delete(f"{API}/companies/{gamma_id}", headers=headers)
