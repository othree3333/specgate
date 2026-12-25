from __future__ import annotations

import io
from PIL import Image

from specgate.preflight import run_preflight
from specgate.templates_data import SLOT_TEMPLATES


def _make_png(width: int, height: int, rgba: bool = True) -> bytes:
    mode = "RGBA" if rgba else "RGB"
    color = (79, 70, 229, 255) if rgba else (79, 70, 229)
    buf = io.BytesIO()
    Image.new(mode, (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def test_logo_svg_passes():
    slot = SLOT_TEMPLATES["shopify"][0]
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 60"><rect width="200" height="60"/></svg>'
    res = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="brand.svg",
        content=svg,
        client_slug="Nordic Roast",
        slot_key=slot["slot_key"],
    )
    assert res.status == "passed"
    assert res.recommended_filename == "nordic_roast_brand_logo.svg"


def test_logo_low_res_opaque_png_soft_warns():
    slot = SLOT_TEMPLATES["shopify"][0]
    png = _make_png(400, 200, rgba=False)
    res = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="screenshot.png",
        content=png,
        client_slug="Nordic Roast",
        slot_key=slot["slot_key"],
    )
    assert res.status == "warning"
    assert any("400px" in i for i in res.issues)
    assert any("transparent" in i.lower() for i in res.issues)


def test_hero_landscape_high_res_passes():
    slot = SLOT_TEMPLATES["shopify"][1]
    png = _make_png(1920, 1080, rgba=False)
    res = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="hero.png",
        content=png,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert res.status == "passed"
    assert res.metrics["dimensions"] == "1920×1080px"


def test_hero_portrait_soft_warns():
    slot = SLOT_TEMPLATES["shopify"][1]
    png = _make_png(1000, 1600, rgba=False)
    res = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="vertical.png",
        content=png,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert res.status == "warning"
    assert any("landscape" in i.lower() for i in res.issues)


def test_shopify_csv_valid_and_broken():
    slot = SLOT_TEMPLATES["shopify"][3]
    good_csv = b"Handle,Title,Variant Price\nclassic-mug,Classic Mug,24.00\nespresso-cup,Espresso Cup,18.50\n"
    ok = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="products.csv",
        content=good_csv,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert ok.status == "passed"
    assert ok.metrics["rows"] == 2

    bad_csv = b"SKU,Product Name,Cost\n101,Mug,twenty\n"
    warn = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="broken.csv",
        content=bad_csv,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert warn.status == "warning"
    assert any("Handle" in i for i in warn.issues)


def test_font_magic_bytes():
    slot = SLOT_TEMPLATES["shopify"][2]
    good_woff2 = b"wOF2" + b"\x00" * 128
    ok = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="inter.woff2",
        content=good_woff2,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert ok.status == "passed"

    fake_font = b"NOT_A_FONT_FILE"
    warn = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="fake.woff2",
        content=fake_font,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert warn.status == "warning"


def test_copy_placeholder_and_pdf_checks():
    slot = SLOT_TEMPLATES["shopify"][4]
    good_text = (" ".join(["specialty", "coffee", "roasters", "brooklyn"] * 15)).encode("utf-8")
    ok = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="homepage.md",
        content=good_text,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert ok.status == "passed"

    lorem = b"Lorem ipsum dolor sit amet " * 10
    warn_lorem = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="draft.txt",
        content=lorem,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert warn_lorem.status == "warning"
    assert any("placeholder" in i.lower() for i in warn_lorem.issues)

    pdf_bytes = b"%PDF-1.7 fake scanned pdf"
    warn_pdf = run_preflight(
        kind=slot["kind"],
        rules=slot["rules"],
        filename="scanned.pdf",
        content=pdf_bytes,
        client_slug="Acme",
        slot_key=slot["slot_key"],
    )
    assert warn_pdf.status == "warning"
