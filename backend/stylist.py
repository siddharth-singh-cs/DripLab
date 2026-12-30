"""Occasion-aware AI Stylist engine with Gemini API support and rule-based fallback."""

from __future__ import annotations

import json
import os
from itertools import product
from typing import Any

import httpx

CATEGORY_KEYS = ("Top Wear", "Bottom Wear", "Shoes", "Accessories")

# ---------------------------------------------------------------------------
# Color Harmony & Occasion Rules (used by fallback scorer & validation)
# ---------------------------------------------------------------------------

NEUTRAL_COLORS = {
    "white", "off-white", "cream", "ivory", "beige", "sand", "khaki",
    "tan", "taupe", "gray", "grey", "charcoal", "silver", "black",
    "navy", "indigo", "denim", "stone", "olive", "brown",
}

COLOR_HARMONY: dict[str, set[str]] = {
    "white": {"black", "charcoal", "navy", "indigo", "sand", "beige", "olive", "cobalt", "blue", "brown", "burgundy", "silver", "gray", "grey"},
    "black": {"white", "off-white", "cream", "sand", "beige", "gray", "grey", "charcoal", "cobalt", "blue", "olive", "silver", "indigo", "brown"},
    "charcoal": {"white", "black", "sand", "beige", "cream", "navy", "indigo", "cobalt", "blue", "silver", "burgundy", "brown"},
    "cobalt": {"black", "white", "sand", "beige", "khaki", "charcoal", "gray", "grey", "indigo", "navy", "silver"},
    "blue": {"white", "black", "sand", "beige", "khaki", "charcoal", "gray", "grey", "navy", "brown", "silver"},
    "navy": {"white", "cream", "sand", "beige", "khaki", "gray", "grey", "charcoal", "brown", "silver", "cobalt"},
    "indigo": {"white", "cream", "cobalt", "blue", "charcoal", "black", "sand", "brown", "silver", "olive"},
    "sand": {"white", "black", "navy", "indigo", "cobalt", "blue", "charcoal", "olive", "brown", "silver"},
    "beige": {"white", "black", "navy", "indigo", "cobalt", "blue", "charcoal", "olive", "brown", "silver"},
    "brown": {"white", "cream", "beige", "sand", "navy", "indigo", "olive", "charcoal", "black", "silver"},
    "silver": {"black", "white", "charcoal", "navy", "indigo", "cobalt", "sand", "gray", "grey", "brown"},
    "olive": {"white", "black", "cream", "sand", "beige", "navy", "indigo", "charcoal", "brown"},
}

# Each occasion profile specifies strongly aligned style tags AND penalised tags
OCCASION_PROFILES: list[tuple[tuple[str, ...], dict[str, set[str]]]] = [
    (
        ("wedding", "gala", "reception", "cocktail", "black tie"),
        {
            "boost": {"formal", "wedding", "evening", "classic", "tailored"},
            "neutral": {"smart casual", "minimal", "office"},
            "penalize": {"gym", "workout", "sport", "athletic", "streetwear", "college", "casual", "weekend"},
            "label": "Wedding Edit",
        },
    ),
    (
        ("interview", "boardroom", "presentation", "formal"),
        {
            "boost": {"interview", "formal", "office", "classic", "tailored", "minimal"},
            "neutral": {"smart casual", "evening"},
            "penalize": {"gym", "workout", "sport", "athletic", "streetwear", "party", "college", "weekend"},
            "label": "Interview Ready",
        },
    ),
    (
        ("office", "work", "business", "meeting", "corporate"),
        {
            "boost": {"office", "smart casual", "classic", "minimal", "formal", "interview"},
            "neutral": {"brunch", "evening"},
            "penalize": {"gym", "workout", "sport", "athletic", "club", "party", "beach"},
            "label": "Office Tailored",
        },
    ),
    (
        ("gym", "workout", "run", "training", "sport", "athletic", "fitness"),
        {
            "boost": {"gym", "workout", "sport", "athletic", "casual"},
            "neutral": {"weekend", "streetwear", "travel"},
            "penalize": {"formal", "wedding", "interview", "office", "evening", "classic"},
            "label": "Active Edit",
        },
    ),
    (
        ("date", "dinner", "anniversary", "evening", "night out"),
        {
            "boost": {"date", "evening", "smart casual", "minimal", "classic", "formal"},
            "neutral": {"party", "office"},
            "penalize": {"gym", "workout", "sport", "athletic", "college"},
            "label": "Evening Sharp",
        },
    ),
    (
        ("party", "club", "concert", "festival", "bar"),
        {
            "boost": {"party", "evening", "streetwear", "date", "minimal"},
            "neutral": {"casual", "smart casual", "weekend"},
            "penalize": {"interview", "office", "gym", "workout", "sport"},
            "label": "After-Hours",
        },
    ),
    (
        ("college", "campus", "university", "class", "lecture"),
        {
            "boost": {"college", "casual", "streetwear", "weekend", "minimal"},
            "neutral": {"smart casual", "travel"},
            "penalize": {"formal", "wedding", "interview"},
            "label": "Campus Clean",
        },
    ),
    (
        ("brunch", "coffee", "cafe", "lunch"),
        {
            "boost": {"brunch", "smart casual", "casual", "minimal", "classic", "weekend"},
            "neutral": {"date", "travel"},
            "penalize": {"gym", "workout", "sport", "interview", "wedding"},
            "label": "Daytime Edit",
        },
    ),
    (
        ("travel", "airport", "flight", "roadtrip", "weekend"),
        {
            "boost": {"travel", "weekend", "casual", "minimal", "streetwear"},
            "neutral": {"smart casual", "college"},
            "penalize": {"formal", "wedding", "interview"},
            "label": "Off-Duty",
        },
    ),
]

DEFAULT_PROFILE = {
    "boost": {"smart casual", "minimal", "casual", "classic"},
    "neutral": {"weekend", "office", "brunch", "date"},
    "penalize": set(),
    "label": "Balanced Edit",
}

NEGATIVE_NAME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "formal": ("tee", "t-shirt", "hoodie", "sneaker", "jeans", "denim", "jogger", "shorts", "sunglasses"),
    "wedding": ("tee", "t-shirt", "hoodie", "sneaker", "jeans", "denim", "shorts", "sunglasses"),
    "interview": ("tee", "t-shirt", "hoodie", "sneaker", "jeans", "denim", "shorts", "sunglasses"),
    "gym": ("oxford", "sweater", "loafer", "derby", "wool", "chino", "belt", "sunglasses"),
}


def _tokens(text: str) -> set[str]:
    return {t.strip(" -/,.") for t in (text or "").lower().split() if t.strip(" -/,.")}


def _style_set(styles: str) -> set[str]:
    return {s.strip().lower() for s in (styles or "").split(",") if s.strip()}


def _match_profile(occasion: str) -> dict[str, Any]:
    occ = (occasion or "").lower()
    for keywords, profile in OCCASION_PROFILES:
        if any(kw in occ for kw in keywords):
            return profile
    return DEFAULT_PROFILE


def _item_occasion_score(item: dict[str, Any], profile: dict[str, Any], occasion: str) -> int:
    tags = _style_set(item.get("styles", ""))
    name_l = item.get("name", "").lower()
    occ_l = occasion.lower()

    score = 0
    score += len(tags & profile["boost"]) * 11
    score += len(tags & profile["neutral"]) * 3
    score -= len(tags & profile["penalize"]) * 13

    for occ_key, bad_words in NEGATIVE_NAME_KEYWORDS.items():
        if occ_key in occ_l and any(bw in name_l for bw in bad_words):
            score -= 18

    return score


def _pair_color_score(colors: list[str]) -> tuple[int, str]:
    tokenized = [_tokens(c) for c in colors if c]
    if len(tokenized) < 2:
        return 6, "keeps a calm, understated color palette."

    matches = 0
    total_pairs = 0
    has_accent = False

    for i in range(len(tokenized)):
        for j in range(i + 1, len(tokenized)):
            total_pairs += 1
            a, b = tokenized[i], tokenized[j]
            if any(x in COLOR_HARMONY.get(y, set()) for y in a for x in b):
                matches += 1
                if (a | b) & {"cobalt", "blue", "burgundy", "red", "olive"}:
                    has_accent = True
            elif (a & NEUTRAL_COLORS) and (b & NEUTRAL_COLORS):
                matches += 1

    ratio = matches / max(total_pairs, 1)
    pts = round(ratio * 18)
    if ratio >= 0.85 and has_accent:
        return pts + 3, "anchors the cobalt/accent tone cleanly against versatile neutrals."
    if ratio >= 0.85:
        return pts + 2, "balances crisp tonal neutrals with intentional contrast."
    if ratio >= 0.55:
        return pts, "keeps the palette cohesive across clothes and footwear."
    return pts - 3, "uses deliberate color contrast for a more relaxed, modern mix."


def _format_occasion_note(items: list[dict[str, Any]], occasion: str, color_phrase: str, score: int) -> str:
    names = [i["name"] for i in items if i]
    if len(names) >= 2:
        lead = f"Pairing the {names[0].lower()} with the {names[1].lower()} {color_phrase}"
    else:
        lead = f"This look {color_phrase}"

    if score >= 85:
        fit = f" Every piece aligns strongly with a {occasion.lower()} dress code, creating a sharp, ready-to-wear finish."
    elif score >= 70:
        fit = f" The silhouette adapts naturally to {occasion.lower()} while staying effortless and put-together."
    else:
        fit = f" It offers the strongest available match in your closet for {occasion.lower()}—consider adding a dressier or more tailored piece to raise the formality."
    return lead + fit


def _group_by_category(items: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {k: [] for k in CATEGORY_KEYS}
    for item in items:
        cat = item.get("category")
        if cat in grouped:
            grouped[cat].append(item)
    return grouped


def suggest_outfits_fallback(
    occasion: str,
    anchor_item: dict[str, Any],
    all_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Deterministic occasion-aware stylist generating up to 3 distinct complete outfits."""
    clean_occasion = (occasion or "Everyday").strip() or "Everyday"
    profile = _match_profile(clean_occasion)
    grouped = _group_by_category(all_items)

    # Fix anchor category to the selected anchor item; allow None when a category is empty
    slots: dict[str, list[dict[str, Any] | None]] = {}
    for cat in CATEGORY_KEYS:
        if anchor_item["category"] == cat:
            slots[cat] = [anchor_item]
        elif grouped[cat]:
            # Rank top candidates per category first so combinations stay fast & high quality
            ranked_cat = sorted(
                grouped[cat],
                key=lambda x: _item_occasion_score(x, profile, clean_occasion),
                reverse=True,
            )
            slots[cat] = ranked_cat[:5]
        else:
            slots[cat] = [None]

    combos: list[tuple[int, dict[str, dict[str, Any] | None], str]] = []
    for top, bottom, shoes, acc in product(
        slots["Top Wear"], slots["Bottom Wear"], slots["Shoes"], slots["Accessories"]
    ):
        present = [x for x in (top, bottom, shoes, acc) if x is not None]
        occ_pts = sum(_item_occasion_score(x, profile, clean_occasion) for x in present)
        color_pts, color_phrase = _pair_color_score([x["color"] for x in present])

        # Shared style cohesion bonus
        style_sets = [_style_set(x.get("styles", "")) for x in present]
        shared_hits = 0
        for i in range(len(style_sets)):
            for j in range(i + 1, len(style_sets)):
                shared_hits += min(len(style_sets[i] & style_sets[j]), 2)

        raw_score = occ_pts + color_pts * 2 + shared_hits * 3
        combos.append(
            (
                raw_score,
                {"top": top, "bottom": bottom, "shoes": shoes, "accessory": acc},
                color_phrase,
            )
        )

    combos.sort(key=lambda c: -c[0])

    # Select up to 3 DIVERSE outfits (prioritise different non-anchor garments)
    selected: list[tuple[int, dict[str, dict[str, Any] | None], str]] = []
    used_signatures: set[tuple[int | None, ...]] = set()
    used_secondary_ids: set[int] = set()

    def _sig(combo_map: dict[str, dict[str, Any] | None]) -> tuple[int | None, ...]:
        return tuple(combo_map[k]["id"] if combo_map[k] else None for k in ("top", "bottom", "shoes", "accessory"))

    # Pass 1: maximize diversity (prefer combinations introducing unused pieces)
    for entry in combos:
        sig = _sig(entry[1])
        if sig in used_signatures:
            continue
        non_anchor_ids = {
            item["id"] for item in entry[1].values() if item and item["id"] != anchor_item["id"]
        }
        if not selected or len(non_anchor_ids - used_secondary_ids) >= 2:
            selected.append(entry)
            used_signatures.add(sig)
            used_secondary_ids.update(non_anchor_ids)
        if len(selected) == 3:
            break

    # Pass 2: relax diversity rule if fewer than 3 found
    if len(selected) < 3:
        for entry in combos:
            sig = _sig(entry[1])
            if sig in used_signatures:
                continue
            selected.append(entry)
            used_signatures.add(sig)
            if len(selected) == 3:
                break

    # Normalize raw scores into honest 0–100 occasion fit scores
    max_possible = 120
    suggestions: list[dict[str, Any]] = []
    for idx, (raw, combo_map, color_phrase) in enumerate(selected, start=1):
        present = [x for x in combo_map.values() if x is not None]
        pct = max(46, min(97, round(54 + (raw / max_possible) * 44)))
        if idx == 1:
            label = f"Top {profile['label']}" if pct >= 76 else "Best Available"
        elif idx == 2:
            label = "Smart Alternative"
        else:
            label = "Versatile Option"

        suggestions.append(
            {
                "rank": idx,
                "label": label,
                "occasion": clean_occasion,
                "occasion_score": pct,
                "top": combo_map["top"],
                "bottom": combo_map["bottom"],
                "shoes": combo_map["shoes"],
                "accessory": combo_map["accessory"],
                "explanation": _format_occasion_note(present, clean_occasion, color_phrase, pct),
            }
        )

    return {
        "engine": "rule_based",
        "notice": "Using DripLab's smart rule-based stylist. Add GEMINI_API_KEY to .env for live Gemini AI recommendations.",
        "anchor": anchor_item,
        "occasion": clean_occasion,
        "suggestions": suggestions,
    }


def _compact_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item["id"],
        "name": item["name"],
        "color": item["color"],
        "styles": item["styles"],
    }


async def suggest_outfits_with_gemini(
    occasion: str,
    anchor_item: dict[str, Any],
    all_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Call Gemini REST API with structured JSON output; falls back gracefully on any error."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return suggest_outfits_fallback(occasion, anchor_item, all_items)

    clean_occasion = (occasion or "Everyday").strip() or "Everyday"
    grouped = _group_by_category(all_items)
    items_by_id = {item["id"]: item for item in all_items}

    wardrobe_payload = {
        cat: [_compact_item(i) for i in grouped[cat]] for cat in CATEGORY_KEYS
    }

    prompt = (
        "You are an expert personal fashion stylist for DripLab.\n"
        f"Occasion: {clean_occasion}\n"
        f"Mandatory Anchor Item (MUST appear in every outfit in its category): "
        f"{json.dumps({'category': anchor_item['category'], **_compact_item(anchor_item)})}\n\n"
        f"User's Complete Wardrobe (ONLY pick IDs from this JSON):\n"
        f"{json.dumps(wardrobe_payload, indent=2)}\n\n"
        "Return EXACTLY 3 distinct, well-matched complete outfits appropriate for the occasion. "
        "Include top_id, bottom_id, shoes_id, and accessory_id (use null only if that category has no items). "
        "Strongly respect formality—do not pair gym/casual pieces with weddings or formal interviews. "
        "Give each outfit an honest occasion_score (0-100), a short editorial label (2-3 words), "
        "and a crisp 2-sentence styling reason explaining color harmony and occasion fit."
    )

    schema = {
        "type": "OBJECT",
        "properties": {
            "outfits": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "label": {"type": "STRING"},
                        "occasion_score": {"type": "INTEGER"},
                        "top_id": {"type": "INTEGER", "nullable": True},
                        "bottom_id": {"type": "INTEGER", "nullable": True},
                        "shoes_id": {"type": "INTEGER", "nullable": True},
                        "accessory_id": {"type": "INTEGER", "nullable": True},
                        "explanation": {"type": "STRING"},
                    },
                    "required": ["label", "occasion_score", "explanation"],
                },
            }
        },
        "required": ["outfits"],
    }

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
            "responseSchema": schema,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(endpoint, json=body)
            resp.raise_for_status()
            data = resp.json()

        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        outfits_raw = parsed.get("outfits", [])[:3]

        suggestions: list[dict[str, Any]] = []
        cat_field = {
            "Top Wear": "top_id",
            "Bottom Wear": "bottom_id",
            "Shoes": "shoes_id",
            "Accessories": "accessory_id",
        }
        anchor_field = cat_field[anchor_item["category"]]

        for rank, entry in enumerate(outfits_raw, start=1):
            resolved: dict[str, dict[str, Any] | None] = {}
            for cat, key in (
                ("Top Wear", "top_id"),
                ("Bottom Wear", "bottom_id"),
                ("Shoes", "shoes_id"),
                ("Accessories", "accessory_id"),
            ):
                if key == anchor_field:
                    resolved[cat] = anchor_item
                    continue
                val = entry.get(key)
                candidate = items_by_id.get(val) if isinstance(val, int) else None
                if candidate and candidate["category"] == cat:
                    resolved[cat] = candidate
                else:
                    resolved[cat] = grouped[cat][0] if grouped[cat] else None

            score = max(1, min(100, int(entry.get("occasion_score", 80))))
            suggestions.append(
                {
                    "rank": rank,
                    "label": str(entry.get("label") or f"Look 0{rank}")[:32],
                    "occasion": clean_occasion,
                    "occasion_score": score,
                    "top": resolved["Top Wear"],
                    "bottom": resolved["Bottom Wear"],
                    "shoes": resolved["Shoes"],
                    "accessory": resolved["Accessories"],
                    "explanation": str(entry.get("explanation") or "").strip(),
                }
            )

        if not suggestions:
            raise ValueError("Gemini returned no outfits.")

        return {
            "engine": "gemini",
            "notice": None,
            "anchor": anchor_item,
            "occasion": clean_occasion,
            "suggestions": suggestions,
        }
    except Exception as exc:
        fallback = suggest_outfits_fallback(occasion, anchor_item, all_items)
        fallback["notice"] = f"Gemini API call failed ({exc.__class__.__name__}). Showing smart rule-based matches instead."
        return fallback

