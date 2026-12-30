"""SQLite database setup, schema migration, and per-user sample wardrobe items."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "driplab.db"

CATEGORIES = ("Top Wear", "Bottom Wear", "Shoes", "Accessories")


def _svg_data_url(svg: str) -> str:
    """Encode an inline SVG string as a clean data URL."""
    compact = " ".join(svg.strip().split())
    return f"data:image/svg+xml;utf8,{quote(compact, safe='/:;=@')}"


def get_sample_items() -> list[dict[str, str]]:
    """Return 12 crisp editorial SVG starter items across all 4 categories."""
    # --- TOP WEAR ---
    oxford_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 240">
      <defs>
        <linearGradient id="ox" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#FFFFFF"/>
          <stop offset="100%" stop-color="#ECEBE6"/>
        </linearGradient>
      </defs>
      <g stroke="#1D222B" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M88 46 L38 78 L18 148 L50 158 L72 104 L76 104" fill="url(#ox)"/>
        <path d="M172 46 L222 78 L242 148 L210 158 L188 104 L184 104" fill="url(#ox)"/>
        <path d="M21 138 L53 148 L50 158 L18 148 Z" fill="#F4F3EE"/>
        <path d="M239 138 L207 148 L210 158 L242 148 Z" fill="#F4F3EE"/>
        <path d="M88 46 L104 34 L130 48 L156 34 L172 46 L184 104 L179 208 Q130 220 81 208 L76 104 Z" fill="url(#ox)"/>
        <path d="M104 34 Q130 46 156 34" fill="#E3E1DA"/>
        <path d="M104 34 L130 48 L113 70 L95 49 Z" fill="#FFFFFF"/>
        <path d="M156 34 L130 48 L147 70 L165 49 Z" fill="#FFFFFF"/>
        <line x1="130" y1="48" x2="130" y2="213" stroke="#9AA0AC" stroke-width="1.6"/>
        <path d="M144 96 L168 96 L168 122 L156 128 L144 122 Z" fill="none" stroke="#9AA0AC" stroke-width="1.4"/>
        <circle cx="130" cy="78" r="2.2" fill="#2A303C" stroke="none"/>
        <circle cx="130" cy="105" r="2.2" fill="#2A303C" stroke="none"/>
        <circle cx="130" cy="132" r="2.2" fill="#2A303C" stroke="none"/>
        <circle cx="130" cy="159" r="2.2" fill="#2A303C" stroke="none"/>
        <circle cx="130" cy="186" r="2.2" fill="#2A303C" stroke="none"/>
      </g>
    </svg>
    """

    tee_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 240">
      <defs>
        <linearGradient id="cb" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#285BF0"/>
          <stop offset="100%" stop-color="#153EB8"/>
        </linearGradient>
      </defs>
      <g stroke="#102C80" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M88 42 L34 74 L22 124 L62 136 L78 100" fill="url(#cb)"/>
        <path d="M172 42 L226 74 L238 124 L198 136 L182 100" fill="url(#cb)"/>
        <path d="M88 42 Q130 62 172 42 L182 100 L180 206 Q130 212 80 206 L78 100 Z" fill="url(#cb)"/>
        <path d="M94 44 Q130 68 166 44 Q130 34 94 44 Z" fill="#0F2B7C"/>
        <path d="M88 42 Q130 74 172 42" fill="none" stroke="#4D78F5" stroke-width="4.5"/>
        <path d="M88 42 Q130 74 172 42" fill="none" stroke="#102C80" stroke-width="2"/>
        <path d="M80 198 Q130 204 180 198" fill="none" stroke="#4E78F2" stroke-width="1.2" stroke-dasharray="4 3"/>
      </g>
    </svg>
    """

    sweater_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 240">
      <defs>
        <linearGradient id="kn" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#3E4450"/>
          <stop offset="100%" stop-color="#22262E"/>
        </linearGradient>
      </defs>
      <g stroke="#111318" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M86 50 L38 78 L20 176 L50 182 L72 106" fill="url(#kn)"/>
        <path d="M174 50 L222 78 L240 176 L210 182 L188 106" fill="url(#kn)"/>
        <path d="M86 50 L103 40 Q130 50 157 40 L174 50 L188 106 L181 206 Q130 212 79 206 L72 106 Z" fill="url(#kn)"/>
        <path d="M103 26 Q130 33 157 26 L158 46 Q130 55 102 46 Z" fill="#2A2F39"/>
        <path d="M79 190 Q130 195 181 190 L181 206 Q130 212 79 206 Z" fill="#252932"/>
        <path d="M23 162 L53 168 L50 182 L20 176 Z" fill="#252932"/>
        <path d="M237 162 L207 168 L210 182 L240 176 Z" fill="#252932"/>
        <g stroke="#565E6E" stroke-width="1.2" opacity="0.7">
          <line x1="112" y1="29" x2="112" y2="47"/>
          <line x1="130" y1="31" x2="130" y2="50"/>
          <line x1="148" y1="29" x2="148" y2="47"/>
          <line x1="96" y1="193" x2="96" y2="207"/>
          <line x1="130" y1="194" x2="130" y2="209"/>
          <line x1="164" y1="193" x2="164" y2="207"/>
        </g>
      </g>
    </svg>
    """

    # --- BOTTOM WEAR ---
    chino_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280">
      <defs>
        <linearGradient id="ch" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#D7C9AE"/>
          <stop offset="100%" stop-color="#B9A685"/>
        </linearGradient>
      </defs>
      <g stroke="#4E4331" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
        <path d="M68 22 L172 22 L182 88 L170 256 L132 256 L120 112 L108 256 L70 256 L58 88 Z" fill="url(#ch)"/>
        <rect x="68" y="22" width="104" height="19" rx="2" fill="#CBBBA0"/>
        <line x1="84" y1="22" x2="84" y2="41" stroke-width="2.5"/>
        <line x1="156" y1="22" x2="156" y2="41" stroke-width="2.5"/>
        <circle cx="120" cy="31.5" r="2.8" fill="#6B5C44" stroke="none"/>
        <path d="M120 41 L120 82 Q120 92 114 96" fill="none" stroke="#6E5F47" stroke-width="1.6"/>
        <path d="M68 48 L88 86" fill="none" stroke="#6E5F47" stroke-width="1.5"/>
        <path d="M172 48 L152 86" fill="none" stroke="#6E5F47" stroke-width="1.5"/>
        <line x1="92" y1="100" x2="89" y2="246" stroke="#A08E70" stroke-width="1.4"/>
        <line x1="148" y1="100" x2="151" y2="246" stroke="#A08E70" stroke-width="1.4"/>
      </g>
    </svg>
    """

    denim_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280">
      <defs>
        <linearGradient id="dn" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#3E567B"/>
          <stop offset="100%" stop-color="#253650"/>
        </linearGradient>
      </defs>
      <g stroke="#141E2E" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
        <path d="M64 22 L176 22 L184 94 L174 256 L133 256 L120 112 L107 256 L66 256 L56 94 Z" fill="url(#dn)"/>
        <rect x="64" y="22" width="112" height="19" rx="2" fill="#324769"/>
        <path d="M65 39 L175 39" stroke="#C79E61" stroke-width="1.3" stroke-dasharray="4 3"/>
        <path d="M120 41 L120 84 Q120 94 113 98" fill="none" stroke="#C79E61" stroke-width="1.5"/>
        <path d="M63 68 Q84 68 92 41" fill="none" stroke="#C79E61" stroke-width="1.5"/>
        <path d="M177 68 Q156 68 148 41" fill="none" stroke="#C79E61" stroke-width="1.5"/>
        <circle cx="120" cy="31.5" r="3" fill="#B5B9C2" stroke="#141E2E" stroke-width="1"/>
        <line x1="66" y1="246" x2="107" y2="246" stroke="#C79E61" stroke-width="1.3" stroke-dasharray="4 3"/>
        <line x1="133" y1="246" x2="174" y2="246" stroke="#C79E61" stroke-width="1.3" stroke-dasharray="4 3"/>
      </g>
    </svg>
    """

    wool_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280">
      <defs>
        <linearGradient id="wl" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#272B34"/>
          <stop offset="100%" stop-color="#111318"/>
        </linearGradient>
      </defs>
      <g stroke="#0A0B0E" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
        <path d="M68 22 L172 22 L182 90 L169 256 L131 256 L120 112 L109 256 L71 256 L58 90 Z" fill="url(#wl)"/>
        <rect x="68" y="22" width="104" height="19" rx="2" fill="#1D2027"/>
        <rect x="111" y="26" width="22" height="11" rx="2" fill="#232730" stroke="#454B57" stroke-width="1"/>
        <g stroke="#4A5160" stroke-width="1.4">
          <line x1="93" y1="42" x2="90" y2="250"/>
          <line x1="147" y1="42" x2="150" y2="250"/>
          <path d="M103 42 L101 84" fill="none" stroke-width="1.2"/>
          <path d="M137 42 L139 84" fill="none" stroke-width="1.2"/>
        </g>
      </g>
    </svg>
    """

    # --- SHOES ---
    sneaker_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 170">
      <g stroke="#1D222B" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M36 62 L62 62 Q76 84 96 84 L126 60 L204 106 Q230 114 234 128 L234 142 L34 142 Q26 124 28 96 Z" fill="#FFFFFF"/>
        <path d="M34 126 L234 126 L234 142 Q130 146 34 142 Z" fill="#EAE7DF"/>
        <path d="M32 76 L58 76 Q64 94 42 104" fill="#1A4CE0"/>
        <line x1="128" y1="74" x2="144" y2="66" stroke="#5C6270" stroke-width="2"/>
        <line x1="144" y1="84" x2="160" y2="76" stroke="#5C6270" stroke-width="2"/>
        <line x1="160" y1="94" x2="176" y2="86" stroke="#5C6270" stroke-width="2"/>
        <path d="M180 120 Q205 112 228 122" fill="none" stroke="#D5D2C9" stroke-width="1.4"/>
      </g>
    </svg>
    """

    loafer_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 170">
      <defs>
        <linearGradient id="lf" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#8A6242"/>
          <stop offset="100%" stop-color="#5E3E26"/>
        </linearGradient>
      </defs>
      <g stroke="#362214" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M32 72 Q68 88 106 86 L128 66 Q160 72 192 98 Q228 106 232 124 L232 136 L30 136 L28 96 Z" fill="url(#lf)"/>
        <path d="M30 128 L232 128 L232 138 L92 138 L92 146 L30 146 Z" fill="#2A1C12"/>
        <path d="M116 78 L156 90 L146 106 L108 94 Z" fill="#704B2E"/>
        <line x1="126" y1="88" x2="142" y2="93" stroke="#362214" stroke-width="2"/>
        <path d="M150 96 Q192 104 220 122" fill="none" stroke="#B08968" stroke-width="1.5" stroke-dasharray="3 3"/>
      </g>
    </svg>
    """

    derby_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 170">
      <defs>
        <linearGradient id="db" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#2B303A"/>
          <stop offset="100%" stop-color="#111318"/>
        </linearGradient>
      </defs>
      <g stroke="#090A0D" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M32 62 L62 66 Q80 86 104 82 L126 58 L206 104 Q234 114 236 128 L236 136 L32 136 L28 96 Z" fill="url(#db)"/>
        <path d="M32 129 L236 129 L236 139 L94 139 L94 147 L32 147 Z" fill="#17191F"/>
        <path d="M112 80 Q138 92 162 110" fill="none" stroke="#4D5463" stroke-width="1.6"/>
        <path d="M192 106 Q208 118 228 124" fill="none" stroke="#687082" stroke-width="2" opacity="0.65"/>
        <line x1="128" y1="70" x2="144" y2="62" stroke="#5E6676" stroke-width="2"/>
        <line x1="146" y1="80" x2="162" y2="72" stroke="#5E6676" stroke-width="2"/>
      </g>
    </svg>
    """

    # --- ACCESSORIES ---
    watch_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 240">
      <g stroke="#1D222B" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
        <!-- Steel bracelet -->
        <rect x="86" y="18" width="48" height="62" rx="4" fill="#D2D6DE"/>
        <rect x="86" y="160" width="48" height="62" rx="4" fill="#D2D6DE"/>
        <line x1="86" y1="38" x2="134" y2="38" stroke="#9EA4B0" stroke-width="1.4"/>
        <line x1="86" y1="58" x2="134" y2="58" stroke="#9EA4B0" stroke-width="1.4"/>
        <line x1="86" y1="180" x2="134" y2="180" stroke="#9EA4B0" stroke-width="1.4"/>
        <line x1="86" y1="200" x2="134" y2="200" stroke="#9EA4B0" stroke-width="1.4"/>
        <!-- Crown -->
        <rect x="158" y="113" width="9" height="14" rx="2" fill="#BFC4CE"/>
        <!-- Case -->
        <circle cx="110" cy="120" r="49" fill="#E4E7EC"/>
        <circle cx="110" cy="120" r="41" fill="#151820"/>
        <!-- Minimal cobalt markers & hands -->
        <line x1="110" y1="86" x2="110" y2="94" stroke="#FFFFFF" stroke-width="2.4"/>
        <line x1="110" y1="146" x2="110" y2="154" stroke="#FFFFFF" stroke-width="2"/>
        <line x1="136" y1="120" x2="144" y2="120" stroke="#FFFFFF" stroke-width="2"/>
        <line x1="76" y1="120" x2="84" y2="120" stroke="#FFFFFF" stroke-width="2"/>
        <line x1="110" y1="120" x2="110" y2="96" stroke="#FFFFFF" stroke-width="2.6"/>
        <line x1="110" y1="120" x2="130" y2="110" stroke="#FFFFFF" stroke-width="2"/>
        <line x1="110" y1="120" x2="126" y2="142" stroke="#1A4CE0" stroke-width="1.6"/>
        <circle cx="110" cy="120" r="3.2" fill="#1A4CE0" stroke="none"/>
      </g>
    </svg>
    """

    belt_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 180">
      <g stroke="#111318" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round">
        <!-- Strap coil -->
        <ellipse cx="130" cy="86" rx="86" ry="44" fill="none" stroke="#1D2027" stroke-width="26"/>
        <ellipse cx="130" cy="86" rx="86" ry="44" fill="none" stroke="#363B47" stroke-width="22"/>
        <ellipse cx="130" cy="86" rx="86" ry="44" fill="none" stroke="#111318" stroke-width="1.8" stroke-dasharray="6 4" opacity="0.5"/>
        <!-- Front strap end -->
        <path d="M132 118 L210 118 L224 131 L210 144 L132 144 Z" fill="#1F2229"/>
        <circle cx="176" cy="131" r="2.6" fill="#F7F6F2" stroke="none"/>
        <circle cx="192" cy="131" r="2.6" fill="#F7F6F2" stroke="none"/>
        <!-- Brushed steel buckle -->
        <rect x="86" y="112" width="46" height="38" rx="6" fill="#DFE3EA" stroke="#2D323E" stroke-width="2.4"/>
        <rect x="96" y="120" width="28" height="22" rx="3" fill="#F4F3EE" stroke="#2D323E" stroke-width="1.6"/>
        <line x1="94" y1="131" x2="120" y2="131" stroke="#2D323E" stroke-width="3"/>
      </g>
    </svg>
    """

    sunglasses_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 150">
      <g stroke="#241811" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
        <!-- Temple arms -->
        <path d="M24 58 L72 48" fill="none" stroke="#4D3321" stroke-width="7"/>
        <path d="M236 58 L188 48" fill="none" stroke="#4D3321" stroke-width="7"/>
        <!-- Bridge -->
        <path d="M114 66 Q130 56 146 66" fill="none" stroke="#5A3C26" stroke-width="8"/>
        <!-- Frames -->
        <path d="M26 50 L112 52 Q118 88 94 104 Q66 112 40 102 Q20 88 26 50 Z" fill="#5A3C26"/>
        <path d="M148 52 L234 50 Q240 88 220 102 Q194 112 166 104 Q142 88 148 52 Z" fill="#5A3C26"/>
        <!-- Lenses -->
        <path d="M35 58 L104 59 Q109 86 90 97 Q66 103 45 95 Q30 85 35 58 Z" fill="#1E242E"/>
        <path d="M156 59 L225 58 Q230 85 215 95 Q194 103 170 97 Q151 86 156 59 Z" fill="#1E242E"/>
        <!-- Subtle editorial lens reflection -->
        <path d="M48 64 L64 64 L46 90 L38 88 Z" fill="#FFFFFF" opacity="0.18" stroke="none"/>
        <path d="M169 64 L185 64 L167 90 L159 88 Z" fill="#FFFFFF" opacity="0.18" stroke="none"/>
      </g>
    </svg>
    """

    return [
        # Tops
        {
            "name": "Crisp Oxford Button-Down",
            "category": "Top Wear",
            "color": "White",
            "styles": "Smart Casual, Classic, Minimal, Office, Interview, Brunch",
            "image_url": _svg_data_url(oxford_svg),
        },
        {
            "name": "Heavyweight Crewneck Tee",
            "category": "Top Wear",
            "color": "Cobalt Blue",
            "styles": "Casual, Streetwear, Minimal, Weekend, College, Travel",
            "image_url": _svg_data_url(tee_svg),
        },
        {
            "name": "Merino Mock-Neck Sweater",
            "category": "Top Wear",
            "color": "Charcoal",
            "styles": "Smart Casual, Formal, Evening, Date, Office, Wedding, Minimal",
            "image_url": _svg_data_url(sweater_svg),
        },
        # Bottoms
        {
            "name": "Tailored Chino Trousers",
            "category": "Bottom Wear",
            "color": "Sand",
            "styles": "Smart Casual, Classic, Office, Brunch, Minimal, Date",
            "image_url": _svg_data_url(chino_svg),
        },
        {
            "name": "Relaxed Straight Denim",
            "category": "Bottom Wear",
            "color": "Indigo",
            "styles": "Casual, Streetwear, Weekend, College, Travel, Party",
            "image_url": _svg_data_url(denim_svg),
        },
        {
            "name": "Pleated Wool Trousers",
            "category": "Bottom Wear",
            "color": "Black",
            "styles": "Formal, Wedding, Interview, Evening, Office, Classic, Minimal",
            "image_url": _svg_data_url(wool_svg),
        },
        # Shoes
        {
            "name": "Minimal Leather Sneakers",
            "category": "Shoes",
            "color": "White",
            "styles": "Casual, Streetwear, Weekend, College, Travel, Smart Casual, Minimal",
            "image_url": _svg_data_url(sneaker_svg),
        },
        {
            "name": "Suede Penny Loafers",
            "category": "Shoes",
            "color": "Brown",
            "styles": "Smart Casual, Brunch, Date, Office, Classic, Evening",
            "image_url": _svg_data_url(loafer_svg),
        },
        {
            "name": "Derby Dress Shoes",
            "category": "Shoes",
            "color": "Black",
            "styles": "Formal, Wedding, Interview, Office, Evening, Classic",
            "image_url": _svg_data_url(derby_svg),
        },
        # Accessories
        {
            "name": "Minimal Steel Chronograph",
            "category": "Accessories",
            "color": "Silver",
            "styles": "Formal, Office, Interview, Wedding, Smart Casual, Evening, Classic, Minimal",
            "image_url": _svg_data_url(watch_svg),
        },
        {
            "name": "Structured Leather Belt",
            "category": "Accessories",
            "color": "Black",
            "styles": "Formal, Office, Interview, Wedding, Classic, Date, Evening",
            "image_url": _svg_data_url(belt_svg),
        },
        {
            "name": "Classic Acetate Sunglasses",
            "category": "Accessories",
            "color": "Brown",
            "styles": "Casual, Weekend, Travel, Brunch, Streetwear, College, Smart Casual",
            "image_url": _svg_data_url(sunglasses_svg),
        },
    ]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {r[1] for r in rows}


def init_db() -> None:
    """Create upgraded multi-user schema, safely migrating v1 single-user tables if present."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        # Check if old v1 single-user schema exists (without user_id or shoes_id)
        item_cols = _table_columns(conn, "wardrobe_items")
        outfit_cols = _table_columns(conn, "saved_outfits")

        needs_v2_items = bool(item_cols) and "user_id" not in item_cols
        needs_v2_outfits = bool(outfit_cols) and (
            "user_id" not in outfit_cols or "shoes_id" not in outfit_cols
        )

        if needs_v2_items or needs_v2_outfits:
            # Drop old unowned seed/demo tables cleanly before creating private multi-user tables
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.execute("DROP TABLE IF EXISTS saved_outfits;")
            conn.execute("DROP TABLE IF EXISTS wardrobe_items;")
            conn.execute("PRAGMA foreign_keys = ON;")

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS wardrobe_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL CHECK (category IN ('Top Wear', 'Bottom Wear', 'Shoes', 'Accessories')),
                color TEXT NOT NULL,
                styles TEXT NOT NULL DEFAULT '',
                image_url TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_wardrobe_user_cat
                ON wardrobe_items (user_id, category);

            CREATE TABLE IF NOT EXISTS saved_outfits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                top_id INTEGER,
                bottom_id INTEGER,
                shoes_id INTEGER,
                accessory_id INTEGER,
                occasion TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (top_id) REFERENCES wardrobe_items(id) ON DELETE SET NULL,
                FOREIGN KEY (bottom_id) REFERENCES wardrobe_items(id) ON DELETE SET NULL,
                FOREIGN KEY (shoes_id) REFERENCES wardrobe_items(id) ON DELETE SET NULL,
                FOREIGN KEY (accessory_id) REFERENCES wardrobe_items(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_outfits_user
                ON saved_outfits (user_id);
            """
        )
        conn.commit()


def seed_user_wardrobe(user_id: int) -> list[dict[str, Any]]:
    """Insert starter sample items into a specific user's private wardrobe."""
    samples = get_sample_items()
    with get_connection() as conn:
        existing_names = {
            r["name"].lower()
            for r in conn.execute(
                "SELECT name FROM wardrobe_items WHERE user_id = ?", (user_id,)
            ).fetchall()
        }
        to_insert = [
            {**item, "user_id": user_id}
            for item in samples
            if item["name"].lower() not in existing_names
        ]
        if to_insert:
            conn.executemany(
                """
                INSERT INTO wardrobe_items (user_id, name, category, color, styles, image_url)
                VALUES (:user_id, :name, :category, :color, :styles, :image_url)
                """,
                to_insert,
            )
            conn.commit()
        rows = conn.execute(
            """
            SELECT id, user_id, name, category, color, styles, image_url, created_at
            FROM wardrobe_items
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,),
        ).fetchall()
    return [row_to_dict(r) for r in rows]


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)
