from __future__ import annotations

import json
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .preflight import slugify
from .templates_data import SLOT_TEMPLATES


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Database:
    def __init__(self, db_path: Path, uploads_dir: Path) -> None:
        self.db_path = db_path
        self.uploads_dir = uploads_dir
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS portals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    agency_name TEXT NOT NULL,
                    custom_domain TEXT NOT NULL DEFAULT '',
                    brand_color TEXT NOT NULL DEFAULT '#4f46e5',
                    client_name TEXT NOT NULL,
                    client_email TEXT NOT NULL,
                    project_name TEXT NOT NULL,
                    platform TEXT NOT NULL DEFAULT 'shopify',
                    reminder_days TEXT NOT NULL DEFAULT '2,5,8',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS slots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portal_id INTEGER NOT NULL REFERENCES portals(id) ON DELETE CASCADE,
                    slot_key TEXT NOT NULL,
                    title TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    spec_summary TEXT NOT NULL,
                    rules_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'missing', -- missing | flagged | passed
                    delegate_token TEXT UNIQUE NOT NULL,
                    uploaded_by TEXT NOT NULL DEFAULT '',
                    original_filename TEXT NOT NULL DEFAULT '',
                    stored_filename TEXT NOT NULL DEFAULT '',
                    recommended_filename TEXT NOT NULL DEFAULT '',
                    preflight_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL,
                    UNIQUE(portal_id, slot_key)
                );

                CREATE TABLE IF NOT EXISTS reminder_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portal_id INTEGER NOT NULL REFERENCES portals(id) ON DELETE CASCADE,
                    recipient_email TEXT NOT NULL,
                    day_step INTEGER NOT NULL,
                    missing_slots_json TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    delivery_mode TEXT NOT NULL, -- outbox | smtp
                    sent_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    agency_name TEXT NOT NULL DEFAULT '',
                    plan_label TEXT NOT NULL DEFAULT 'Founding $19/mo',
                    source_agency TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )

    def seed_demo_portal_if_empty(self) -> dict[str, Any]:
        with self.connect() as conn:
            existing = conn.execute("SELECT slug FROM portals ORDER BY id ASC LIMIT 1").fetchone()
            if existing:
                return self.get_portal_by_slug(existing["slug"])  # type: ignore[return-value]

        return self.create_portal(
            agency_name="Northwind Digital",
            custom_domain="assets.northwind.agency",
            brand_color="#4f46e5",
            client_name="Nordic Roast Coffee",
            client_email="founder@nordicroast.example",
            project_name="Shopify 2.0 Store Redesign",
            platform="shopify",
            reminder_days="2,5,8",
            slug_override="nordic-roast-shopify",
        )

    def create_portal(
        self,
        *,
        agency_name: str,
        custom_domain: str,
        brand_color: str,
        client_name: str,
        client_email: str,
        project_name: str,
        platform: str = "shopify",
        reminder_days: str = "2,5,8",
        slug_override: str | None = None,
    ) -> dict[str, Any]:
        platform_key = platform.lower() if platform.lower() in SLOT_TEMPLATES else "shopify"
        base_slug = slug_override or f"{slugify(client_name, 'client').replace('_', '-')}-{secrets.token_hex(3)}"
        now = utc_now_iso()
        clean_domain = (custom_domain or "").strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
        clean_color = (
            brand_color.strip()
            if re.fullmatch(r"#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?", (brand_color or "").strip())
            else "#4f46e5"
        )

        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO portals (
                    slug, agency_name, custom_domain, brand_color,
                    client_name, client_email, project_name, platform,
                    reminder_days, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    base_slug,
                    agency_name.strip() or "Your Agency",
                    clean_domain,
                    clean_color,
                    client_name.strip() or "Client",
                    client_email.strip(),
                    project_name.strip() or "Website Onboarding",
                    platform_key,
                    reminder_days.strip() or "2,5,8",
                    now,
                ),
            )
            portal_id = cur.lastrowid

            for tpl in SLOT_TEMPLATES[platform_key]:
                conn.execute(
                    """
                    INSERT INTO slots (
                        portal_id, slot_key, title, kind, spec_summary,
                        rules_json, status, delegate_token, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'missing', ?, ?)
                    """,
                    (
                        portal_id,
                        tpl["slot_key"],
                        tpl["title"],
                        tpl["kind"],
                        tpl["spec_summary"],
                        json.dumps(tpl["rules"]),
                        secrets.token_urlsafe(12),
                        now,
                    ),
                )

        portal = self.get_portal_by_slug(base_slug)
        assert portal is not None
        return portal

    def list_portals(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM portals ORDER BY id DESC").fetchall()
            result = []
            for row in rows:
                portal = dict(row)
                slots = self._get_slots(conn, portal["id"])
                portal["slots"] = slots
                portal["stats"] = self._compute_stats(slots)
                portal["reminder_count"] = conn.execute(
                    "SELECT COUNT(*) FROM reminder_logs WHERE portal_id = ?", (portal["id"],)
                ).fetchone()[0]
                result.append(portal)
            return result

    def get_portal_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM portals WHERE slug = ?", (slug,)).fetchone()
            if not row:
                return None
            return self._hydrate_portal(conn, row)

    def get_portal_by_domain(self, host: str) -> dict[str, Any] | None:
        clean_host = host.strip().lower().split(":")[0]
        if not clean_host or clean_host in ("localhost", "127.0.0.1"):
            return None
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM portals WHERE lower(custom_domain) = ? ORDER BY id DESC LIMIT 1",
                (clean_host,),
            ).fetchone()
            if not row:
                return None
            return self._hydrate_portal(conn, row)

    def get_slot_by_delegate_token(self, token: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
        with self.connect() as conn:
            slot_row = conn.execute("SELECT * FROM slots WHERE delegate_token = ?", (token,)).fetchone()
            if not slot_row:
                return None
            portal_row = conn.execute("SELECT * FROM portals WHERE id = ?", (slot_row["portal_id"],)).fetchone()
            if not portal_row:
                return None
            portal = self._hydrate_portal(conn, portal_row)
            slot = self._hydrate_slot(slot_row)
            return portal, slot

    def get_slot(self, portal_id: int, slot_key: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM slots WHERE portal_id = ? AND slot_key = ?",
                (portal_id, slot_key),
            ).fetchone()
            return self._hydrate_slot(row) if row else None

    def save_slot_upload(
        self,
        *,
        slot_id: int,
        status: str,
        uploaded_by: str,
        original_filename: str,
        stored_filename: str,
        recommended_filename: str,
        preflight: dict[str, Any],
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE slots
                SET status = ?, uploaded_by = ?, original_filename = ?,
                    stored_filename = ?, recommended_filename = ?,
                    preflight_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    uploaded_by.strip() or "Client",
                    original_filename,
                    stored_filename,
                    recommended_filename,
                    json.dumps(preflight),
                    now,
                    slot_id,
                ),
            )
            row = conn.execute("SELECT * FROM slots WHERE id = ?", (slot_id,)).fetchone()
            return self._hydrate_slot(row)

    def log_reminder(
        self,
        *,
        portal_id: int,
        recipient_email: str,
        day_step: int,
        missing_slots: list[str],
        subject: str,
        body: str,
        delivery_mode: str,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO reminder_logs (
                    portal_id, recipient_email, day_step, missing_slots_json,
                    subject, body, delivery_mode, sent_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    portal_id,
                    recipient_email,
                    day_step,
                    json.dumps(missing_slots),
                    subject,
                    body,
                    delivery_mode,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM reminder_logs WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._hydrate_reminder(row)

    def list_reminders(self, portal_id: int) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM reminder_logs WHERE portal_id = ? ORDER BY id DESC",
                (portal_id,),
            ).fetchall()
            return [self._hydrate_reminder(r) for r in rows]

    def create_lead(
        self,
        *,
        email: str,
        agency_name: str = "",
        plan_label: str = "Founding $19/mo",
        source_agency: str = "",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO leads (email, agency_name, plan_label, source_agency, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (email.strip(), agency_name.strip(), plan_label.strip(), source_agency.strip(), now),
            )
            row = conn.execute("SELECT * FROM leads WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_leads(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def _hydrate_portal(self, conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
        portal = dict(row)
        slots = self._get_slots(conn, portal["id"])
        portal["slots"] = slots
        portal["stats"] = self._compute_stats(slots)
        portal["reminders"] = [
            self._hydrate_reminder(r)
            for r in conn.execute(
                "SELECT * FROM reminder_logs WHERE portal_id = ? ORDER BY id DESC",
                (portal["id"],),
            ).fetchall()
        ]
        return portal

    def _get_slots(self, conn: sqlite3.Connection, portal_id: int) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT * FROM slots WHERE portal_id = ? ORDER BY id ASC", (portal_id,)
        ).fetchall()
        return [self._hydrate_slot(r) for r in rows]

    @staticmethod
    def _hydrate_slot(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["rules"] = json.loads(d.pop("rules_json") or "{}")
        d["preflight"] = json.loads(d.pop("preflight_json") or "{}")
        return d

    @staticmethod
    def _hydrate_reminder(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["missing_slots"] = json.loads(d.pop("missing_slots_json") or "[]")
        return d

    @staticmethod
    def _compute_stats(slots: list[dict[str, Any]]) -> dict[str, int]:
        total = len(slots)
        passed = sum(1 for s in slots if s["status"] == "passed")
        flagged = sum(1 for s in slots if s["status"] == "flagged")
        missing = sum(1 for s in slots if s["status"] == "missing")
        pct = int(round((passed / total) * 100)) if total else 0
        return {
            "total": total,
            "passed": passed,
            "flagged": flagged,
            "missing": missing,
            "percent_ready": pct,
        }
