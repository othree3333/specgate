from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from specgate.app import create_app
from specgate.config import Settings


def _make_test_client(tmp_path: Path, admin_token: str = "") -> TestClient:
    cfg = Settings(
        data_dir=tmp_path,
        db_path=tmp_path / "test.db",
        uploads_dir=tmp_path / "uploads",
        base_url="http://testserver",
        stripe_checkout_url="",
        admin_token=admin_token,
        max_upload_bytes=2 * 1024 * 1024,
        smtp_host="",
        smtp_port=587,
        smtp_user="",
        smtp_password="",
        from_email="reminders@specgate.app",
    )
    return TestClient(create_app(cfg))


def _png_bytes(w: int, h: int, rgba: bool = True) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA" if rgba else "RGB", (w, h), (20, 20, 20, 255) if rgba else (20, 20, 20)).save(buf, format="PNG")
    return buf.getvalue()


def test_full_onboarding_lifecycle(tmp_path: Path):
    client = _make_test_client(tmp_path)

    # 1. Landing & Dashboard render cleanly
    assert client.get("/").status_code == 200
    assert client.get("/app").status_code == 200

    # 2. Create custom white-label portal
    res = client.post(
        "/api/portals",
        json={
            "agency_name": "105 Studio",
            "custom_domain": "assets.105.studio",
            "brand_color": "#111827",
            "client_name": "Harbor Tea",
            "client_email": "owner@harbortea.example",
            "project_name": "Shopify Plus Launch",
            "platform": "shopify",
            "reminder_days": "2,5,8",
        },
    )
    assert res.status_code == 201
    portal = res.json()["portal"]
    slug = portal["slug"]

    # 3. White-label Host header routing works at "/"
    wl_res = client.get("/", headers={"host": "assets.105.studio"})
    assert wl_res.status_code == 200
    assert "Harbor Tea" in wl_res.text
    assert "105 Studio" in wl_res.text

    # 4. Soft pre-flight warning on low-res logo does NOT save until confirmed
    bad_logo = _png_bytes(320, 120, rgba=False)
    r1 = client.post(
        f"/api/portals/{slug}/slots/brand_logo/upload",
        files={"file": ("blurry.png", bad_logo, "image/png")},
        data={"force_flagged": "false"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["saved"] is False
    assert d1["needs_confirmation"] is True
    assert d1["delegate_url"].startswith("http://testserver/d/")

    # 5. Client chooses "Submit Anyway (Flagged)" — never hard-blocked!
    r2 = client.post(
        f"/api/portals/{slug}/slots/brand_logo/upload",
        files={"file": ("blurry.png", bad_logo, "image/png")},
        data={"force_flagged": "true"},
    )
    assert r2.status_code == 200
    assert r2.json()["saved"] is True
    assert r2.json()["slot"]["status"] == "flagged"

    # 6. Designer uses 1-click delegate link to replace with crisp SVG -> flips slot to PASSED
    delegate_token = portal["slots"][0]["delegate_token"]
    assert client.get(f"/d/{delegate_token}").status_code == 200
    good_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 40"><rect width="120" height="40"/></svg>'
    r3 = client.post(
        f"/api/delegate/{delegate_token}/upload",
        files={"file": ("final_logo.svg", good_svg, "image/svg+xml")},
        data={"designer_name": "Alex"},
    )
    assert r3.status_code == 200
    assert r3.json()["saved"] is True
    assert r3.json()["slot"]["status"] == "passed"
    assert "Alex" in r3.json()["slot"]["uploaded_by"]

    # 7. Missing-items-only reminder excludes passed Brand Logo!
    rem_preview = client.get(f"/api/portals/{slug}/reminders/preview").json()["preview"]
    assert rem_preview["needed"] is True
    assert "Primary Brand Logo" not in rem_preview["missing_slots"]
    assert "Homepage Hero Banner" in rem_preview["missing_slots"]

    rem_send = client.post(f"/api/portals/{slug}/reminders/send").json()
    assert rem_send["sent"] is True
    assert rem_send["delivery_mode"] == "outbox"

    # 8. Export clean ZIP package includes auto-renamed SVG + MANIFEST.json
    zip_res = client.get(f"/api/portals/{slug}/export.zip")
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        names = zf.namelist()
        assert "MANIFEST.json" in names
        assert any(n.endswith("harbor_tea_brand_logo.svg") for n in names)


def test_admin_token_and_upload_limit(tmp_path: Path):
    client = _make_test_client(tmp_path, admin_token="secret-token")

    # Rejects portal creation without token
    unauth = client.post(
        "/api/portals",
        json={
            "agency_name": "Test",
            "client_name": "C",
            "client_email": "c@example.com",
            "project_name": "P",
        },
    )
    assert unauth.status_code == 401

    # Accepts with token
    auth = client.post(
        "/api/portals",
        headers={"X-Admin-Token": "secret-token"},
        json={
            "agency_name": "Test",
            "client_name": "C",
            "client_email": "c@example.com",
            "project_name": "P",
        },
    )
    assert auth.status_code == 201
    slug = auth.json()["portal"]["slug"]

    # Rejects oversized upload (> 2MB test limit)
    oversized = b"x" * (2 * 1024 * 1024 + 10)
    big_res = client.post(
        f"/api/portals/{slug}/slots/store_copy/upload",
        files={"file": ("huge.txt", oversized, "text/plain")},
    )
    assert big_res.status_code == 413


def test_lead_capture_endpoint(tmp_path: Path):
    client = _make_test_client(tmp_path)
    res = client.post(
        "/api/leads",
        json={
            "email": "founder@studio.com",
            "agency_name": "https://studio.com",
            "plan_label": "Starter Early Bird ($19/mo)",
            "source_agency": "105 Studio",
        },
    )
    assert res.status_code == 201
    assert res.json()["lead"]["email"] == "founder@studio.com"
    assert len(client.get("/api/leads").json()["leads"]) == 1
