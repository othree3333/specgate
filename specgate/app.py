from __future__ import annotations

import io
import json
import secrets
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from .config import Settings, load_settings
from .db import Database
from .preflight import run_preflight
from .reminders import build_missing_item_reminder, dispatch_reminder

TEMPLATES_DIR = Path(__file__).parent / "templates"


class CreatePortalPayload(BaseModel):
    agency_name: str = Field(..., min_length=1, max_length=100)
    custom_domain: str = Field("", max_length=120)
    brand_color: str = Field("#4f46e5", max_length=16)
    client_name: str = Field(..., min_length=1, max_length=100)
    client_email: str = Field(..., min_length=3, max_length=160)
    project_name: str = Field(..., min_length=1, max_length=120)
    platform: str = Field("shopify", max_length=20)
    reminder_days: str = Field("2,5,8", max_length=40)


class CreateLeadPayload(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    agency_name: str = Field("", max_length=120)
    plan_label: str = Field("Founding $19/mo", max_length=80)
    source_agency: str = Field("", max_length=120)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    db = Database(cfg.db_path, cfg.uploads_dir)
    demo_portal = db.seed_demo_portal_if_empty()

    app = FastAPI(title="SpecGate", version="0.1.0")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    app.state.settings = cfg
    app.state.db = db

    def _require_admin(x_admin_token: str | None) -> None:
        if cfg.admin_token and not secrets.compare_digest(x_admin_token or "", cfg.admin_token):
            raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Token")

    def _base_url(request: Request) -> str:
        return str(request.base_url).rstrip("/")

    def _portal_url(request: Request, slug: str) -> str:
        return f"{_base_url(request)}/p/{slug}"

    def _delegate_url(request: Request, token: str) -> str:
        return f"{_base_url(request)}/d/{token}"

    async def _read_upload_bounded(upload: UploadFile) -> bytes:
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await upload.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > cfg.max_upload_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds maximum allowed size ({cfg.max_upload_bytes // (1024 * 1024)}MB).",
                )
            chunks.append(chunk)
        return b"".join(chunks)

    def _persist_upload_bytes(content: bytes, ext_hint: str) -> str:
        safe_ext = "".join(c for c in ext_hint.lower() if c.isalnum())[:10] or "bin"
        stored_name = f"{secrets.token_hex(16)}.{safe_ext}"
        target = (cfg.uploads_dir / stored_name).resolve()
        if not str(target).startswith(str(cfg.uploads_dir.resolve())):
            raise HTTPException(status_code=400, detail="Invalid storage path")
        target.write_bytes(content)
        return stored_name

    # ── Public HTML Routes ────────────────────────────────────────────────

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        # White-label custom domain routing via Host header
        host_header = request.headers.get("host", "")
        domain_portal = db.get_portal_by_domain(host_header)
        if domain_portal:
            return templates.TemplateResponse(
                request,
                "portal.html",
                {
                    "portal": domain_portal,
                    "base_url": _base_url(request),
                    "white_label_mode": True,
                },
            )

        agency_q = request.query_params.get("agency", "").strip()[:80]
        domain_q = request.query_params.get("domain", "").strip()[:100]
        brand_q = request.query_params.get("brand", "").strip()[:16]
        return templates.TemplateResponse(
            request,
            "landing.html",
            {
                "stripe_checkout_url": cfg.stripe_checkout_url,
                "demo_portal_slug": demo_portal["slug"],
                "agency_prefill": agency_q,
                "domain_prefill": domain_q,
                "brand_prefill": brand_q if brand_q.startswith("#") else "",
            },
        )

    @app.get("/app", response_class=HTMLResponse)
    async def agency_dashboard(request: Request) -> HTMLResponse:
        portals = db.list_portals()
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "portals": portals,
                "base_url": _base_url(request),
            },
        )

    @app.get("/p/{slug}", response_class=HTMLResponse)
    async def client_portal_page(request: Request, slug: str) -> HTMLResponse:
        portal = db.get_portal_by_slug(slug)
        if not portal:
            raise HTTPException(status_code=404, detail="Portal not found")
        return templates.TemplateResponse(
            request,
            "portal.html",
            {
                "portal": portal,
                "base_url": _base_url(request),
                "white_label_mode": False,
            },
        )

    @app.get("/d/{token}", response_class=HTMLResponse)
    async def designer_delegate_page(request: Request, token: str) -> HTMLResponse:
        found = db.get_slot_by_delegate_token(token)
        if not found:
            raise HTTPException(status_code=404, detail="Designer handoff link not found")
        portal, slot = found
        return templates.TemplateResponse(
            request,
            "delegate.html",
            {
                "portal": portal,
                "slot": slot,
                "base_url": _base_url(request),
            },
        )

    # ── REST APIs ─────────────────────────────────────────────────────────

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "service": "specgate"}

    @app.get("/api/portals")
    async def list_portals_api(x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        _require_admin(x_admin_token)
        return {"portals": db.list_portals()}

    @app.post("/api/portals", status_code=201)
    async def create_portal_api(
        payload: CreatePortalPayload,
        request: Request,
        x_admin_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_admin(x_admin_token)
        portal = db.create_portal(
            agency_name=payload.agency_name,
            custom_domain=payload.custom_domain,
            brand_color=payload.brand_color,
            client_name=payload.client_name,
            client_email=payload.client_email,
            project_name=payload.project_name,
            platform=payload.platform,
            reminder_days=payload.reminder_days,
        )
        return {
            "portal": portal,
            "portal_url": _portal_url(request, portal["slug"]),
        }

    @app.get("/api/portals/{slug}")
    async def get_portal_api(slug: str) -> dict[str, Any]:
        portal = db.get_portal_by_slug(slug)
        if not portal:
            raise HTTPException(status_code=404, detail="Portal not found")
        return {"portal": portal}

    @app.post("/api/portals/{slug}/slots/{slot_key}/upload")
    async def upload_slot_api(
        request: Request,
        slug: str,
        slot_key: str,
        file: UploadFile = File(...),
        force_flagged: bool = Form(False),
        uploaded_by: str = Form("Client"),
    ) -> JSONResponse:
        portal = db.get_portal_by_slug(slug)
        if not portal:
            raise HTTPException(status_code=404, detail="Portal not found")
        slot = db.get_slot(portal["id"], slot_key)
        if not slot:
            raise HTTPException(status_code=404, detail="Slot not found")

        content = await _read_upload_bounded(file)
        orig_name = Path(file.filename or "upload.bin").name
        preflight = run_preflight(
            kind=slot["kind"],
            rules=slot["rules"],
            filename=orig_name,
            content=content,
            client_slug=portal["client_name"],
            slot_key=slot["slot_key"],
        )

        delegate_link = _delegate_url(request, slot["delegate_token"])

        # Soft pre-flight: warn first unless client explicitly chooses Submit Flagged
        if preflight.status == "warning" and not force_flagged:
            return JSONResponse(
                status_code=200,
                content={
                    "saved": False,
                    "needs_confirmation": True,
                    "preflight": preflight.to_dict(),
                    "delegate_url": delegate_link,
                    "slot": slot,
                },
            )

        ext_hint = Path(orig_name).suffix.lstrip(".")
        stored_name = _persist_upload_bytes(content, ext_hint)
        new_status = "passed" if preflight.status == "passed" else "flagged"
        updated_slot = db.save_slot_upload(
            slot_id=slot["id"],
            status=new_status,
            uploaded_by=uploaded_by,
            original_filename=orig_name,
            stored_filename=stored_name,
            recommended_filename=preflight.recommended_filename,
            preflight=preflight.to_dict(),
        )
        updated_portal = db.get_portal_by_slug(slug)
        return JSONResponse(
            status_code=200,
            content={
                "saved": True,
                "needs_confirmation": False,
                "preflight": preflight.to_dict(),
                "delegate_url": delegate_link,
                "slot": updated_slot,
                "stats": updated_portal["stats"] if updated_portal else {},
            },
        )

    @app.post("/api/delegate/{token}/upload")
    async def delegate_upload_api(
        request: Request,
        token: str,
        file: UploadFile = File(...),
        force_flagged: bool = Form(False),
        designer_name: str = Form("External Designer"),
    ) -> JSONResponse:
        found = db.get_slot_by_delegate_token(token)
        if not found:
            raise HTTPException(status_code=404, detail="Designer handoff link not found")
        portal, slot = found

        content = await _read_upload_bounded(file)
        orig_name = Path(file.filename or "upload.bin").name
        preflight = run_preflight(
            kind=slot["kind"],
            rules=slot["rules"],
            filename=orig_name,
            content=content,
            client_slug=portal["client_name"],
            slot_key=slot["slot_key"],
        )

        if preflight.status == "warning" and not force_flagged:
            return JSONResponse(
                status_code=200,
                content={
                    "saved": False,
                    "needs_confirmation": True,
                    "preflight": preflight.to_dict(),
                    "slot": slot,
                },
            )

        ext_hint = Path(orig_name).suffix.lstrip(".")
        stored_name = _persist_upload_bytes(content, ext_hint)
        new_status = "passed" if preflight.status == "passed" else "flagged"
        who = designer_name.strip() or "External Designer"
        updated_slot = db.save_slot_upload(
            slot_id=slot["id"],
            status=new_status,
            uploaded_by=f"Designer ({who})",
            original_filename=orig_name,
            stored_filename=stored_name,
            recommended_filename=preflight.recommended_filename,
            preflight=preflight.to_dict(),
        )
        return JSONResponse(
            status_code=200,
            content={
                "saved": True,
                "needs_confirmation": False,
                "preflight": preflight.to_dict(),
                "slot": updated_slot,
            },
        )

    @app.get("/api/portals/{slug}/reminders/preview")
    async def preview_reminder_api(request: Request, slug: str) -> dict[str, Any]:
        portal = db.get_portal_by_slug(slug)
        if not portal:
            raise HTTPException(status_code=404, detail="Portal not found")
        preview = build_missing_item_reminder(portal, _portal_url(request, slug))
        return {"preview": preview, "history": portal["reminders"]}

    @app.post("/api/portals/{slug}/reminders/send")
    def send_reminder_api(
        request: Request,
        slug: str,
        x_admin_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_admin(x_admin_token)
        portal = db.get_portal_by_slug(slug)
        if not portal:
            raise HTTPException(status_code=404, detail="Portal not found")
        result = dispatch_reminder(db, cfg, portal, _portal_url(request, slug))
        return result

    @app.get("/api/portals/{slug}/export.zip")
    async def export_portal_zip(slug: str) -> StreamingResponse:
        portal = db.get_portal_by_slug(slug)
        if not portal:
            raise HTTPException(status_code=404, detail="Portal not found")

        buf = io.BytesIO()
        manifest: list[dict[str, Any]] = []
        uploads_root = cfg.uploads_dir.resolve()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for idx, slot in enumerate(portal["slots"], start=1):
                entry: dict[str, Any] = {
                    "slot_key": slot["slot_key"],
                    "title": slot["title"],
                    "status": slot["status"],
                    "uploaded_by": slot["uploaded_by"],
                    "original_filename": slot["original_filename"],
                    "recommended_filename": slot["recommended_filename"],
                    "issues": slot["preflight"].get("issues", []),
                }
                if slot["stored_filename"]:
                    disk_path = (uploads_root / slot["stored_filename"]).resolve()
                    if str(disk_path).startswith(str(uploads_root)) and disk_path.is_file():
                        arcname = f"{idx:02d}_{slot['recommended_filename'] or slot['stored_filename']}"
                        zf.write(disk_path, arcname=arcname)
                        entry["exported_as"] = arcname
                manifest.append(entry)
            zf.writestr(
                "MANIFEST.json",
                json.dumps(
                    {
                        "agency_name": portal["agency_name"],
                        "client_name": portal["client_name"],
                        "project_name": portal["project_name"],
                        "stats": portal["stats"],
                        "slots": manifest,
                    },
                    indent=2,
                ),
            )

        buf.seek(0)
        headers = {
            "Content-Disposition": f'attachment; filename="{portal["slug"]}-assets.zip"'
        }
        return StreamingResponse(buf, media_type="application/zip", headers=headers)

    @app.post("/api/leads", status_code=201)
    async def create_lead_api(payload: CreateLeadPayload) -> dict[str, Any]:
        lead = db.create_lead(
            email=payload.email,
            agency_name=payload.agency_name,
            plan_label=payload.plan_label,
            source_agency=payload.source_agency,
        )
        return {
            "lead": lead,
            "redirect_url": (
                f"{cfg.stripe_checkout_url}{'&' if '?' in cfg.stripe_checkout_url else '?'}"
                f"prefilled_email={quote(payload.email, safe='')}"
                if cfg.stripe_checkout_url
                else ""
            ),
        }

    @app.get("/api/leads")
    async def list_leads_api(x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        _require_admin(x_admin_token)
        return {"leads": db.list_leads()}

    return app


app = create_app()
