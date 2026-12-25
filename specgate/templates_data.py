from __future__ import annotations

from typing import Any

SLOT_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "shopify": [
        {
            "slot_key": "brand_logo",
            "title": "Primary Brand Logo",
            "kind": "image_logo",
            "spec_summary": "SVG or transparent PNG · Min 800px wide · < 5MB",
            "rules": {
                "allowed_exts": ["svg", "png"],
                "min_width": 800,
                "require_transparency": True,
                "max_mb": 5,
            },
        },
        {
            "slot_key": "hero_banner",
            "title": "Homepage Hero Banner",
            "kind": "image_hero",
            "spec_summary": "Landscape JPG/WebP/PNG · Min 1600px wide · < 10MB",
            "rules": {
                "allowed_exts": ["jpg", "jpeg", "webp", "png"],
                "min_width": 1600,
                "require_landscape": True,
                "max_mb": 10,
            },
        },
        {
            "slot_key": "brand_fonts",
            "title": "Brand Webfonts",
            "kind": "font",
            "spec_summary": "WOFF2, OTF, or TTF font file · < 5MB",
            "rules": {
                "allowed_exts": ["woff2", "woff", "otf", "ttf"],
                "max_mb": 5,
            },
        },
        {
            "slot_key": "product_csv",
            "title": "Shopify Product Import CSV",
            "kind": "shopify_csv",
            "spec_summary": "UTF-8 CSV · Required: Handle, Title, Variant Price",
            "rules": {
                "allowed_exts": ["csv"],
                "required_headers": ["Handle", "Title", "Variant Price"],
                "recommended_headers": ["Body (HTML)", "Variant SKU", "Image Src"],
                "max_mb": 10,
            },
        },
        {
            "slot_key": "store_copy",
            "title": "Homepage & Policy Copy",
            "kind": "copy",
            "spec_summary": "TXT or Markdown · Min 40 words · No Lorem Ipsum / TBD",
            "rules": {
                "allowed_exts": ["txt", "md"],
                "min_words": 40,
                "max_mb": 2,
            },
        },
    ],
    "webflow": [
        {
            "slot_key": "brand_logo",
            "title": "Primary Brand Logo",
            "kind": "image_logo",
            "spec_summary": "SVG or transparent PNG · Min 800px wide · < 5MB",
            "rules": {
                "allowed_exts": ["svg", "png"],
                "min_width": 800,
                "require_transparency": True,
                "max_mb": 5,
            },
        },
        {
            "slot_key": "hero_banner",
            "title": "Desktop Hero Visual",
            "kind": "image_hero",
            "spec_summary": "Landscape JPG/WebP/PNG · Min 1600px wide · < 10MB",
            "rules": {
                "allowed_exts": ["jpg", "jpeg", "webp", "png"],
                "min_width": 1600,
                "require_landscape": True,
                "max_mb": 10,
            },
        },
        {
            "slot_key": "brand_fonts",
            "title": "Custom Brand Fonts",
            "kind": "font",
            "spec_summary": "WOFF2, OTF, or TTF font file · < 5MB",
            "rules": {
                "allowed_exts": ["woff2", "woff", "otf", "ttf"],
                "max_mb": 5,
            },
        },
        {
            "slot_key": "cms_csv",
            "title": "Webflow CMS Collection CSV",
            "kind": "webflow_csv",
            "spec_summary": "UTF-8 CSV · Required: Name, Slug",
            "rules": {
                "allowed_exts": ["csv"],
                "required_headers": ["Name", "Slug"],
                "recommended_headers": ["Summary", "Main Image"],
                "max_mb": 10,
            },
        },
        {
            "slot_key": "page_copy",
            "title": "Core Page Copy Deck",
            "kind": "copy",
            "spec_summary": "TXT or Markdown · Min 40 words · No Lorem Ipsum / TBD",
            "rules": {
                "allowed_exts": ["txt", "md"],
                "min_words": 40,
                "max_mb": 2,
            },
        },
    ],
}

SLOT_TEMPLATES["hybrid"] = [
    SLOT_TEMPLATES["shopify"][0],
    SLOT_TEMPLATES["shopify"][1],
    SLOT_TEMPLATES["shopify"][2],
    SLOT_TEMPLATES["shopify"][3],
    SLOT_TEMPLATES["shopify"][4],
]
