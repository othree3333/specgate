from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

FONT_MAGIC_PREFIXES: tuple[bytes, ...] = (
    b"wOF2",  # WOFF2
    b"wOFF",  # WOFF
    b"OTTO",  # OpenType CFF
    b"\x00\x01\x00\x00",  # TrueType
    b"true",  # Apple TrueType
    b"ttcf",  # TrueType Collection
)

PLACEHOLDER_PATTERNS = (
    re.compile(r"\blorem\s+ipsum\b", re.IGNORECASE),
    re.compile(r"\b(?:TBD|TODO|TK)\b"),
    re.compile(r"\[(?:insert|placeholder|copy\s+here)[^\]]*\]", re.IGNORECASE),
)


@dataclass
class PreflightResult:
    status: str  # "passed" | "warning"
    title: str
    summary: str
    metrics: dict[str, Any] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    recommended_filename: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "title": self.title,
            "summary": self.summary,
            "metrics": self.metrics,
            "issues": self.issues,
            "recommended_filename": self.recommended_filename,
        }


def slugify(text: str, fallback: str = "asset") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", (text or "").strip().lower()).strip("_")
    return cleaned[:48] or fallback


def format_bytes(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def _ext_of(filename: str) -> str:
    suffix = Path(filename or "").suffix.lower().lstrip(".")
    return re.sub(r"[^a-z0-9]", "", suffix)[:10]


def run_preflight(
    *,
    kind: str,
    rules: dict[str, Any],
    filename: str,
    content: bytes,
    client_slug: str,
    slot_key: str,
) -> PreflightResult:
    ext = _ext_of(filename)
    size_bytes = len(content)
    recommended_ext = ext or (rules.get("allowed_exts", ["bin"])[0])
    recommended_name = f"{slugify(client_slug, 'client')}_{slugify(slot_key, 'slot')}.{recommended_ext}"

    if size_bytes == 0:
        return PreflightResult(
            status="warning",
            title="Empty file detected",
            summary="The uploaded file is 0 bytes. Please pick a non-empty file or forward this slot to your designer.",
            metrics={"size": "0 B", "format": ext.upper() or "UNKNOWN"},
            issues=["File is 0 bytes and contains no usable data."],
            recommended_filename=recommended_name,
        )

    max_mb = float(rules.get("max_mb", 10))
    if kind in ("image_logo", "image_hero"):
        return _check_image(kind, rules, ext, content, size_bytes, max_mb, recommended_name)
    if kind in ("shopify_csv", "webflow_csv"):
        return _check_csv(kind, rules, ext, content, size_bytes, max_mb, recommended_name)
    if kind == "font":
        return _check_font(rules, ext, content, size_bytes, max_mb, recommended_name)
    if kind == "copy":
        return _check_copy(rules, ext, content, size_bytes, max_mb, recommended_name)

    return PreflightResult(
        status="passed",
        title="File received",
        summary="Asset passed basic integrity checks.",
        metrics={"size": format_bytes(size_bytes), "format": ext.upper() or "FILE"},
        issues=[],
        recommended_filename=recommended_name,
    )


def _check_image(
    kind: str,
    rules: dict[str, Any],
    ext: str,
    content: bytes,
    size_bytes: int,
    max_mb: float,
    recommended_name: str,
) -> PreflightResult:
    allowed = [e.lower() for e in rules.get("allowed_exts", [])]
    issues: list[str] = []
    metrics: dict[str, Any] = {
        "size": format_bytes(size_bytes),
        "format": ext.upper() or "UNKNOWN",
    }

    if size_bytes > max_mb * 1024 * 1024:
        issues.append(f"File is {format_bytes(size_bytes)}, exceeding the {max_mb:g}MB limit.")

    if allowed and ext not in allowed:
        issues.append(
            f"Format .{ext or 'unknown'} is not recommended; expected {', '.join('.' + e for e in allowed)}."
        )

    # Handle SVG deterministically via XML parser
    if ext == "svg" or content.lstrip()[:100].lower().startswith((b"<svg", b"<?xml")):
        try:
            text = content.decode("utf-8", errors="strict")
            root = ET.fromstring(text)
            tag_name = root.tag.split("}")[-1].lower()
            if tag_name != "svg":
                issues.append("XML file is not a valid <svg> vector graphic.")
            else:
                viewbox = root.attrib.get("viewBox") or root.attrib.get("viewbox")
                metrics["dimensions"] = f"Vector SVG ({viewbox})" if viewbox else "Vector SVG"
                metrics["transparency"] = "Vector (transparent)"
                # Reject embedded scripts in SVG as warning
                if "<script" in text.lower():
                    issues.append("SVG contains a <script> tag; please export a clean static SVG.")
        except (UnicodeDecodeError, ET.ParseError):
            issues.append("Could not parse SVG markup — file may be corrupted or not a valid vector SVG.")

        if not issues:
            return PreflightResult(
                status="passed",
                title="Pre-Flight Passed — Crisp Vector Logo",
                summary="Clean SVG vector ready for header, checkout, and retina displays.",
                metrics=metrics,
                issues=[],
                recommended_filename=recommended_name,
            )
        return PreflightResult(
            status="warning",
            title="Soft Warning — SVG needs attention",
            summary="You can still submit flagged for agency review, or forward this slot to your designer.",
            metrics=metrics,
            issues=issues,
            recommended_filename=recommended_name,
        )

    # Raster image inspection with Pillow
    try:
        with Image.open(io.BytesIO(content)) as img:
            width, height = img.size
            img_format = (img.format or ext or "IMAGE").upper()
            has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
            metrics["dimensions"] = f"{width}×{height}px"
            metrics["format"] = img_format
            metrics["transparency"] = "Yes" if has_alpha else "No"

            min_width = int(rules.get("min_width", 0))
            if min_width and width < min_width:
                issues.append(
                    f"Image width is {width}px (minimum recommended is {min_width}px — smaller files will look blurry on retina screens)."
                )

            if rules.get("require_landscape") and width <= height:
                issues.append(
                    f"Hero banner is portrait/square ({width}×{height}px); desktop hero slots require a landscape photo (width > height)."
                )

            if rules.get("require_transparency") and img_format != "SVG" and not has_alpha:
                issues.append(
                    "Logo has no transparent background (solid background will show a box on dark/colored headers). Ask your designer for SVG or transparent PNG."
                )
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        issues.append("File could not be decoded as a safe, valid image. Please upload a standard JPG, PNG, WebP, or SVG.")

    if not issues:
        return PreflightResult(
            status="passed",
            title="Pre-Flight Passed — Ready for Build",
            summary="Image dimensions, format, and size meet agency specs.",
            metrics=metrics,
            issues=[],
            recommended_filename=recommended_name,
        )

    return PreflightResult(
        status="warning",
        title="Soft Warning — Image below recommended spec",
        summary="No worries if you don't have the original file. Submit flagged for review or send a 1-click upload link to your designer.",
        metrics=metrics,
        issues=issues,
        recommended_filename=recommended_name,
    )


def _check_csv(
    kind: str,
    rules: dict[str, Any],
    ext: str,
    content: bytes,
    size_bytes: int,
    max_mb: float,
    recommended_name: str,
) -> PreflightResult:
    issues: list[str] = []
    metrics: dict[str, Any] = {
        "size": format_bytes(size_bytes),
        "format": ext.upper() or "CSV",
    }

    if size_bytes > max_mb * 1024 * 1024:
        issues.append(f"CSV is {format_bytes(size_bytes)}, exceeding the {max_mb:g}MB limit.")
    if ext != "csv":
        issues.append(f"Expected a .csv file, got .{ext or 'unknown'}. Export your spreadsheet as UTF-8 CSV.")

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        issues.append("File is not valid UTF-8 text (may be Excel .xlsx or Latin-1). Re-export as 'CSV UTF-8'.")
        return PreflightResult(
            status="warning",
            title="Soft Warning — CSV encoding issue",
            summary="Submit flagged so the agency can convert it, or forward this slot to your ops/catalog manager.",
            metrics=metrics,
            issues=issues,
            recommended_filename=recommended_name,
        )

    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if not rows:
        issues.append("CSV has no header or data rows.")
        return PreflightResult(
            status="warning",
            title="Soft Warning — Empty CSV",
            summary="The CSV appears empty.",
            metrics=metrics,
            issues=issues,
            recommended_filename=recommended_name,
        )

    headers = [h.strip() for h in rows[0]]
    header_lookup = {h.lower(): idx for idx, h in enumerate(headers)}
    data_rows = rows[1:]
    metrics["columns"] = len(headers)
    metrics["rows"] = len(data_rows)

    required = rules.get("required_headers", [])
    missing_req = [col for col in required if col.lower() not in header_lookup]
    if missing_req:
        issues.append(f"Missing required column(s): {', '.join(missing_req)}.")

    if len(data_rows) == 0:
        issues.append("CSV contains headers only and 0 data rows.")

    # Shopify-specific value checks on first 500 rows
    if kind == "shopify_csv" and data_rows:
        handle_idx = header_lookup.get("handle")
        price_idx = header_lookup.get("variant price")
        empty_handles = 0
        bad_prices = 0
        for row in data_rows[:500]:
            if handle_idx is not None and (handle_idx >= len(row) or not row[handle_idx].strip()):
                empty_handles += 1
            if price_idx is not None and price_idx < len(row):
                raw_price = row[price_idx].strip().replace("$", "").replace(",", "")
                if raw_price:
                    try:
                        val = float(raw_price)
                        if val < 0:
                            bad_prices += 1
                    except ValueError:
                        bad_prices += 1
        if empty_handles:
            issues.append(f"{empty_handles} row(s) are missing a Shopify Handle.")
        if bad_prices:
            issues.append(f"{bad_prices} row(s) have a non-numeric or negative Variant Price.")

    if not issues:
        return PreflightResult(
            status="passed",
            title="Pre-Flight Passed — Clean Import CSV",
            summary=f"Detected {len(data_rows)} valid rows with all required headers.",
            metrics=metrics,
            issues=[],
            recommended_filename=recommended_name,
        )

    return PreflightResult(
        status="warning",
        title="Soft Warning — CSV needs cleanup before import",
        summary="You can submit flagged for your agency to patch, or forward this slot to your catalog/ops lead.",
        metrics=metrics,
        issues=issues,
        recommended_filename=recommended_name,
    )


def _check_font(
    rules: dict[str, Any],
    ext: str,
    content: bytes,
    size_bytes: int,
    max_mb: float,
    recommended_name: str,
) -> PreflightResult:
    allowed = [e.lower() for e in rules.get("allowed_exts", ["woff2", "woff", "otf", "ttf"])]
    issues: list[str] = []
    metrics: dict[str, Any] = {
        "size": format_bytes(size_bytes),
        "format": ext.upper() or "FONT",
    }

    if size_bytes > max_mb * 1024 * 1024:
        issues.append(f"Font file is {format_bytes(size_bytes)}, exceeding {max_mb:g}MB.")
    if ext not in allowed:
        issues.append(f"Expected webfont format ({', '.join('.' + e for e in allowed)}), got .{ext or 'unknown'}.")

    head = content[:4]
    if not any(head.startswith(magic) for magic in FONT_MAGIC_PREFIXES):
        issues.append("File header does not match a standard WOFF2/WOFF/OTF/TTF binary font.")

    if not issues:
        return PreflightResult(
            status="passed",
            title="Pre-Flight Passed — Valid Brand Font",
            summary="Font binary verified and ready for CSS @font-face bundling.",
            metrics=metrics,
            issues=[],
            recommended_filename=recommended_name,
        )

    return PreflightResult(
        status="warning",
        title="Soft Warning — Font file could not be verified",
        summary="Forward this slot to your brand designer to upload the licensed .woff2/.otf files, or submit flagged.",
        metrics=metrics,
        issues=issues,
        recommended_filename=recommended_name,
    )


def _check_copy(
    rules: dict[str, Any],
    ext: str,
    content: bytes,
    size_bytes: int,
    max_mb: float,
    recommended_name: str,
) -> PreflightResult:
    issues: list[str] = []
    metrics: dict[str, Any] = {
        "size": format_bytes(size_bytes),
        "format": ext.upper() or "TEXT",
    }

    if size_bytes > max_mb * 1024 * 1024:
        issues.append(f"Copy file is {format_bytes(size_bytes)}, exceeding {max_mb:g}MB.")

    if content[:4] == b"%PDF":
        issues.append("Uploaded a PDF instead of editable text/Markdown. Scanned or locked PDFs slow down copy layout.")
        return PreflightResult(
            status="warning",
            title="Soft Warning — PDF uploaded for copy slot",
            summary="Please upload editable .txt/.md copy, submit flagged, or forward this slot to your copywriter.",
            metrics=metrics,
            issues=issues,
            recommended_filename=recommended_name,
        )

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        issues.append("File is not plain UTF-8 text (e.g. binary .doc/.pages). Please export as .txt or .md.")
        return PreflightResult(
            status="warning",
            title="Soft Warning — Unreadable copy format",
            summary="Submit flagged for manual extraction or forward to your copywriter.",
            metrics=metrics,
            issues=issues,
            recommended_filename=recommended_name,
        )

    words = re.findall(r"\b\w+\b", text)
    word_count = len(words)
    metrics["words"] = word_count
    min_words = int(rules.get("min_words", 40))
    if word_count < min_words:
        issues.append(f"Copy has only {word_count} words (minimum recommended is {min_words} words for a full page section).")

    for pat in PLACEHOLDER_PATTERNS:
        m = pat.search(text)
        if m:
            issues.append(f"Detected placeholder text '{m.group(0)}' — replace with final approved copy before launch.")
            break

    if not issues:
        return PreflightResult(
            status="passed",
            title="Pre-Flight Passed — Clean Editable Copy",
            summary=f"{word_count} words of clean UTF-8 copy with no placeholders detected.",
            metrics=metrics,
            issues=[],
            recommended_filename=recommended_name,
        )

    return PreflightResult(
        status="warning",
        title="Soft Warning — Copy needs review",
        summary="You can still submit flagged as a draft, or forward this slot to your copywriter.",
        metrics=metrics,
        issues=issues,
        recommended_filename=recommended_name,
    )
