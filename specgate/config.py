from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    db_path: Path
    uploads_dir: Path
    base_url: str
    stripe_checkout_url: str
    admin_token: str
    max_upload_bytes: int
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    from_email: str


def load_settings() -> Settings:
    data_dir = Path(os.getenv("SPECGATE_DATA_DIR", "./data")).resolve()
    uploads_dir = data_dir / "uploads"
    db_path = data_dir / "specgate.db"
    max_mb = int(os.getenv("SPECGATE_MAX_UPLOAD_MB", "15"))
    return Settings(
        data_dir=data_dir,
        db_path=db_path,
        uploads_dir=uploads_dir,
        base_url=os.getenv("SPECGATE_BASE_URL", "http://127.0.0.1:8895").rstrip("/"),
        stripe_checkout_url=os.getenv("SPECGATE_STRIPE_CHECKOUT_URL", "").strip(),
        admin_token=os.getenv("SPECGATE_ADMIN_TOKEN", "").strip(),
        max_upload_bytes=max_mb * 1024 * 1024,
        smtp_host=os.getenv("SPECGATE_SMTP_HOST", "").strip(),
        smtp_port=int(os.getenv("SPECGATE_SMTP_PORT", "587")),
        smtp_user=os.getenv("SPECGATE_SMTP_USER", "").strip(),
        smtp_password=os.getenv("SPECGATE_SMTP_PASSWORD", "").strip(),
        from_email=os.getenv("SPECGATE_FROM_EMAIL", "reminders@specgate.app").strip(),
    )
