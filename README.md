<p align="center">
  <img src="frontend/logo.png" alt="DripLab — Personal AI Wardrobe" width="180" />
</p>

<h1 align="center">DripLab</h1>
<p align="center">
  <strong>Personal AI Wardrobe</strong> — Multi-user closet manager, occasion-aware AI stylist, and editorial Outfit Studio built with FastAPI, SQLite, and vanilla HTML/CSS/JS.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-111318?style=flat-square" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-0.115%2B-1A4CE0?style=flat-square" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Database-SQLite-5C6270?style=flat-square" alt="SQLite" />
  <img src="https://img.shields.io/badge/License-MIT-111318?style=flat-square" alt="MIT License" />
</p>

---

## Features

- **Multi-User Authentication (Private Closets)**
  - Account registration and login backed by salted `scrypt` password hashing and HS256 JWT sessions (`HttpOnly` cookies + `Bearer` token support).
  - Each user has an isolated wardrobe and saved outfits gallery.
  - Optional 1-click **Load Sample Wardrobe** (12 curated inline-SVG garments across all 4 categories) so new users can explore immediately without polluting other accounts.

- **4-Category Wardrobe Manager (`My Wardrobe`)**
  - Categories: **Top Wear**, **Bottom Wear**, **Shoes**, and **Accessories**.
  - Filter pills with live item counts, real-time search by name/color/style/category.
  - Add Item modal supporting direct image uploads (stored locally in `backend/uploads/`) or image URLs, plus an optional **background removal** hook (`rembg`).

- **Occasion-Aware AI Stylist (`AI Stylist`)**
  - Pick an occasion (e.g., *Office*, *Wedding Reception*, *Job Interview*, *Date Night*, *College Campus*, *Gym*, *Brunch*, *Travel*) and one anchor item from any category.
  - **Live Gemini Mode:** When `GEMINI_API_KEY` is configured in `.env`, calls **Gemini 2.5 Flash** with strict structured JSON output to return 3 complete 4-piece outfits, occasion fit scores, and 2-sentence editorial styling explanations.
  - **Smart Rule-Based Fallback:** When no API key is set, runs a deterministic occasion scorer that penalizes formality mismatches (e.g., sneakers for weddings, dress shoes for the gym), weights color harmony and style overlap, and returns 3 distinct outfits with an honest fit score.

- **Outfit Studio (`Outfit Studio`)**
  - **Editorial Flat-Lay View:** Clean 2×2 bento layout for Top Wear, Bottom Wear, Shoes, and Accessory with a 4-tab sidebar picker, individual remove controls, **Clear**, **Randomize**, and **Save Look**.
  - **Virtual Try-On View:** Ready-to-connect `POST /api/tryon` endpoint designed for providers like **FASHN** or **Replicate** via `.env`.
  - **Saved Looks Shelf:** View, reload into the studio, or delete saved 2–4 piece outfit combos.

- **Editorial Design System**
  - Warm paper background `#F7F6F2`, crisp `#FFFFFF` cards, `#E4E2DC` hairline borders, `#111318` primary ink, `#1A4CE0` cobalt accent, and `#5C6270` muted text — matched directly to `frontend/logo.png`.

---

## Project Structure

```text
DripLab/
├── backend/
│   ├── auth.py              # scrypt password hashing & HS256 JWT sessions
│   ├── database.py          # SQLite schema, safe v1→v2 migration & sample items
│   ├── main.py              # FastAPI app, API routes, static & upload mounts
│   ├── requirements.txt     # Python dependencies
│   ├── stylist.py           # Gemini 2.5 Flash stylist + occasion rule fallback
│   └── uploads/             # Local user-uploaded images (gitignored)
├── frontend/
│   ├── app.js               # SPA state, auth flow, wardrobe, stylist & studio
│   ├── index.html           # Editorial 3-tab UI + auth screen + Add Item modal
│   ├── logo.png             # DripLab brand mark
│   └── styles.css           # Clean editorial design system
├── .env.example             # Environment variable template
├── .gitignore
├── LICENSE
└── README.md
```

---

## Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/siddharth-singh-cs/DripLab.git
cd DripLab
```

### 2. Install Python dependencies
```bash
python -m pip install -r backend/requirements.txt
```
*(Optional — enable automatic photo background removal on upload:)*
```bash
python -m pip install "rembg[cpu]"
```

### 3. Configure environment variables *(optional)*
Copy `.env.example` to `.env` and add your keys if you want live AI features:
```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# macOS / Linux
cp .env.example .env
```

| Variable | Required | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | Optional | Enables live **Gemini 2.5 Flash** outfit styling in `/api/stylist/suggest`. Without it, DripLab uses its occasion-aware rule scorer. |
| `TRYON_PROVIDER` | Optional | Provider name for virtual try-on (`fashn` or `replicate`). |
| `TRYON_API_KEY` | Optional | API key for plugging into `generate_virtual_tryon()` in `backend/main.py`. |
| `JWT_SECRET` | Optional | Secret used to sign session tokens. If blank, DripLab auto-generates a persistent local secret at `backend/.jwt_secret`. |

### 4. Start the server
```bash
python -m uvicorn backend.main:app --reload
```

Open:
- **App:** http://127.0.0.1:8000
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

---

## API Overview

| Method | Endpoint | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register` | Public | Create a private account (optional `load_samples`) |
| `POST` | `/api/auth/login` | Public | Sign in and receive an `HttpOnly` JWT cookie + token |
| `POST` | `/api/auth/logout` | Public | Clear session cookie |
| `GET` | `/api/auth/me` | Required | Current user profile, closet counts & AI config status |
| `GET` | `/api/items` | Required | List user's items (optional `?category=` and `?search=`) |
| `POST` | `/api/items` | Required | Add item via multipart file upload (`remove_bg` optional) or URL |
| `POST` | `/api/items/seed` | Required | Load 12 starter sample garments into current user's closet |
| `DELETE` | `/api/items/{id}` | Required | Delete item (and its local uploaded image file) |
| `POST` | `/api/stylist/suggest` | Required | Generate 3 complete 4-piece outfits for an occasion & anchor item |
| `GET` | `/api/outfits` | Required | List user's saved outfits |
| `POST` | `/api/outfits` | Required | Save a 2–4 piece outfit (`top_id`, `bottom_id`, `shoes_id`, `accessory_id`) |
| `DELETE` | `/api/outfits/{id}` | Required | Delete a saved outfit |
| `POST` | `/api/tryon` | Required | Virtual Try-On endpoint (ready for FASHN / Replicate) |

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, SQLite (`sqlite3`), HTTPX, python-dotenv, python-multipart
- **Auth & Security:** `hashlib.scrypt` password hashing, HMAC-SHA256 JWT tokens, `HttpOnly; SameSite=Lax` cookies, per-user SQL scoping
- **AI Integration:** Google Gemini 2.5 Flash REST API (structured JSON schema output) + deterministic occasion-aware fallback scorer
- **Frontend:** Vanilla HTML5, CSS3, ES2020 JavaScript (zero build step)

---

## License

Licensed under the [MIT License](LICENSE).

