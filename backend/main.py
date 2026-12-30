"""FastAPI backend for DripLab — Multi-User Personal AI Wardrobe."""

from __future__ import annotations

import importlib.util
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
UPLOADS_DIR = BASE_DIR / "uploads"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

load_dotenv(PROJECT_ROOT / ".env")

from backend.auth import (  # noqa: E402
    COOKIE_NAME,
    TOKEN_TTL_SECONDS,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.database import (  # noqa: E402
    CATEGORIES,
    get_connection,
    init_db,
    row_to_dict,
    seed_user_wardrobe,
)
from backend.stylist import suggest_outfits_with_gemini  # noqa: E402

ALLOWED_CATEGORIES = set(CATEGORIES)
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def _rembg_available() -> bool:
    return importlib.util.find_spec("rembg") is not None


@asynccontextmanager
async def lifespan(_: FastAPI):
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="DripLab API",
    description="Multi-user Personal AI Wardrobe backend powered by FastAPI, SQLite, and Gemini.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request Models
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    load_samples: bool = False


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class SuggestRequest(BaseModel):
    occasion: str = Field(default="Everyday", max_length=140)
    anchor_item_id: int


class SaveOutfitRequest(BaseModel):
    top_id: int | None = None
    bottom_id: int | None = None
    shoes_id: int | None = None
    accessory_id: int | None = None
    occasion: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=300)


class TryOnRequest(BaseModel):
    top_id: int | None = None
    bottom_id: int | None = None
    shoes_id: int | None = None
    accessory_id: int | None = None
    style_note: str = Field(default="", max_length=240)


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=TOKEN_TTL_SECONDS,
        path="/",
    )


def _env_status() -> dict[str, bool]:
    return {
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "tryon_configured": bool(os.getenv("TRYON_API_KEY", "").strip()),
        "rembg_available": _rembg_available(),
    }


def _fetch_outfit_row(conn: sqlite3.Connection, outfit_id: int, user_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            o.id, o.user_id, o.top_id, o.bottom_id, o.shoes_id, o.accessory_id,
            o.occasion, o.note, o.created_at,
            t.name AS top_name, t.color AS top_color, t.image_url AS top_image_url,
            b.name AS bottom_name, b.color AS bottom_color, b.image_url AS bottom_image_url,
            s.name AS shoes_name, s.color AS shoes_color, s.image_url AS shoes_image_url,
            a.name AS accessory_name, a.color AS accessory_color, a.image_url AS accessory_image_url
        FROM saved_outfits o
        LEFT JOIN wardrobe_items t ON t.id = o.top_id
        LEFT JOIN wardrobe_items b ON b.id = o.bottom_id
        LEFT JOIN wardrobe_items s ON s.id = o.shoes_id
        LEFT JOIN wardrobe_items a ON a.id = o.accessory_id
        WHERE o.id = ? AND o.user_id = ?
        """,
        (outfit_id, user_id),
    ).fetchone()
    return row_to_dict(row) if row else None


# ---------------------------------------------------------------------------
# Auth Endpoints
# ---------------------------------------------------------------------------

@app.post("/api/auth/register", status_code=201)
def register(payload: RegisterRequest, response: Response) -> dict[str, Any]:
    clean_name = payload.name.strip()
    clean_email = payload.email.strip().lower()
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if not clean_name:
        raise HTTPException(status_code=400, detail="Please enter your name.")

    pw_hash = hash_password(payload.password)

    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (clean_name, clean_email, pw_hash),
            )
            user_id = cursor.lastrowid
            user_row = conn.execute(
                "SELECT id, name, email, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Please sign in instead.",
        )

    if payload.load_samples:
        seed_user_wardrobe(user_id)

    token = create_access_token(user_id, clean_email)
    _set_auth_cookie(response, token)
    return {
        "user": row_to_dict(user_row),
        "token": token,
        "status": _env_status(),
    }


@app.post("/api/auth/login")
def login(payload: LoginRequest, response: Response) -> dict[str, Any]:
    clean_email = payload.email.strip().lower()
    with get_connection() as conn:
        user_row = conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()

    if not user_row or not verify_password(payload.password, user_row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    token = create_access_token(user_row["id"], user_row["email"])
    _set_auth_cookie(response, token)
    return {
        "user": {
            "id": user_row["id"],
            "name": user_row["name"],
            "email": user_row["email"],
            "created_at": user_row["created_at"],
        },
        "token": token,
        "status": _env_status(),
    }


@app.post("/api/auth/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"logged_out": True}


@app.get("/api/auth/me")
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        item_count = conn.execute(
            "SELECT COUNT(*) FROM wardrobe_items WHERE user_id = ?", (current_user["id"],)
        ).fetchone()[0]
        outfit_count = conn.execute(
            "SELECT COUNT(*) FROM saved_outfits WHERE user_id = ?", (current_user["id"],)
        ).fetchone()[0]
    return {
        "user": current_user,
        "counts": {"items": item_count, "outfits": outfit_count},
        "status": _env_status(),
    }


# ---------------------------------------------------------------------------
# Wardrobe Item Endpoints (Private per user)
# ---------------------------------------------------------------------------

@app.get("/api/items")
def list_items(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    query = (
        "SELECT id, user_id, name, category, color, styles, image_url, created_at "
        "FROM wardrobe_items WHERE user_id = ?"
    )
    params: list[Any] = [current_user["id"]]

    if category and category != "All":
        query += " AND category = ?"
        params.append(category)

    if search and search.strip():
        like = f"%{search.strip()}%"
        query += " AND (name LIKE ? OR color LIKE ? OR styles LIKE ? OR category LIKE ?)"
        params.extend([like, like, like, like])

    query += " ORDER BY id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [row_to_dict(r) for r in rows]


@app.post("/api/items/seed", status_code=201)
def load_sample_wardrobe(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    items = seed_user_wardrobe(current_user["id"])
    return {"seeded": True, "total_items": len(items), "items": items}


@app.post("/api/items", status_code=201)
async def create_item(
    name: str = Form(...),
    category: str = Form(...),
    color: str = Form(...),
    styles: str = Form(default=""),
    image_url: str = Form(default=""),
    remove_bg: bool = Form(default=False),
    image_file: UploadFile | None = File(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    clean_name = name.strip()
    clean_category = category.strip()
    clean_color = color.strip()
    clean_styles = ", ".join(s.strip() for s in styles.split(",") if s.strip())
    clean_url = image_url.strip()

    if not clean_name:
        raise HTTPException(status_code=400, detail="Item name is required.")
    if clean_category not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail="Category must be 'Top Wear', 'Bottom Wear', 'Shoes', or 'Accessories'.",
        )
    if not clean_color:
        raise HTTPException(status_code=400, detail="Color is required.")

    final_image_url = ""
    bg_notice: str | None = None

    if image_file and image_file.filename:
        ext = Path(image_file.filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported image format. Use PNG, JPG, JPEG, WEBP, GIF, or AVIF.",
            )
        content = await image_file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="Image file exceeds 10 MB limit.")

        # Optional background removal using rembg when installed
        if remove_bg:
            if _rembg_available():
                try:
                    from rembg import remove as rembg_remove

                    content = rembg_remove(content)
                    ext = ".png"
                except Exception:
                    bg_notice = "Background removal failed for this image; saved original photo instead."
            else:
                bg_notice = "Background removal skipped: install `rembg[cpu]` to enable automatic cutouts."

        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{uuid.uuid4().hex}{ext}"
        (UPLOADS_DIR / filename).write_bytes(content)
        final_image_url = f"/uploads/{filename}"
    elif clean_url:
        if not clean_url.startswith(("http://", "https://", "data:image/", "/uploads/")):
            raise HTTPException(
                status_code=400,
                detail="Image URL must start with https:// or http://.",
            )
        final_image_url = clean_url
    else:
        raise HTTPException(
            status_code=400,
            detail="Please upload an image file or provide an image URL.",
        )

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO wardrobe_items (user_id, name, category, color, styles, image_url)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (current_user["id"], clean_name, clean_category, clean_color, clean_styles, final_image_url),
        )
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT id, user_id, name, category, color, styles, image_url, created_at FROM wardrobe_items WHERE id = ?",
            (new_id,),
        ).fetchone()
        conn.commit()

    result = row_to_dict(row)
    if bg_notice:
        result["notice"] = bg_notice
    return result


@app.delete("/api/items/{item_id}")
def delete_item(item_id: int, current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, image_url FROM wardrobe_items WHERE id = ? AND user_id = ?",
            (item_id, current_user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Wardrobe item not found.")

        conn.execute("DELETE FROM wardrobe_items WHERE id = ? AND user_id = ?", (item_id, current_user["id"]))
        conn.commit()

    img_url = row["image_url"] or ""
    if img_url.startswith("/uploads/"):
        target = UPLOADS_DIR / Path(img_url).name
        if target.exists() and target.is_file():
            try:
                target.unlink()
            except OSError:
                pass

    return {"deleted": True, "id": item_id}


# ---------------------------------------------------------------------------
# AI Stylist Endpoint
# ---------------------------------------------------------------------------

@app.post("/api/stylist/suggest")
async def suggest_outfits(
    payload: SuggestRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, name, category, color, styles, image_url, created_at
            FROM wardrobe_items
            WHERE user_id = ?
            """,
            (current_user["id"],),
        ).fetchall()

    all_items = [row_to_dict(r) for r in rows]
    anchor = next((i for i in all_items if i["id"] == payload.anchor_item_id), None)
    if not anchor:
        raise HTTPException(status_code=404, detail="Selected anchor item not found in your closet.")

    if len(all_items) < 2:
        raise HTTPException(
            status_code=400,
            detail="Add at least 2 items (or load the sample wardrobe) to generate outfit suggestions.",
        )

    return await suggest_outfits_with_gemini(payload.occasion, anchor, all_items)


# ---------------------------------------------------------------------------
# Saved Outfits Endpoints (4 Categories)
# ---------------------------------------------------------------------------

@app.get("/api/outfits")
def list_outfits(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                o.id, o.user_id, o.top_id, o.bottom_id, o.shoes_id, o.accessory_id,
                o.occasion, o.note, o.created_at,
                t.name AS top_name, t.color AS top_color, t.image_url AS top_image_url,
                b.name AS bottom_name, b.color AS bottom_color, b.image_url AS bottom_image_url,
                s.name AS shoes_name, s.color AS shoes_color, s.image_url AS shoes_image_url,
                a.name AS accessory_name, a.color AS accessory_color, a.image_url AS accessory_image_url
            FROM saved_outfits o
            LEFT JOIN wardrobe_items t ON t.id = o.top_id
            LEFT JOIN wardrobe_items b ON b.id = o.bottom_id
            LEFT JOIN wardrobe_items s ON s.id = o.shoes_id
            LEFT JOIN wardrobe_items a ON a.id = o.accessory_id
            WHERE o.user_id = ?
            ORDER BY o.id DESC
            """,
            (current_user["id"],),
        ).fetchall()
    return [row_to_dict(r) for r in rows]


@app.post("/api/outfits", status_code=201)
def save_outfit(
    payload: SaveOutfitRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    ids_to_check = [
        i for i in (payload.top_id, payload.bottom_id, payload.shoes_id, payload.accessory_id) if i is not None
    ]
    if len(ids_to_check) < 2:
        raise HTTPException(
            status_code=400,
            detail="Select at least two pieces to save an outfit look.",
        )

    with get_connection() as conn:
        placeholders = ",".join("?" for _ in ids_to_check)
        owned_rows = conn.execute(
            f"SELECT id FROM wardrobe_items WHERE user_id = ? AND id IN ({placeholders})",
            [current_user["id"], *ids_to_check],
        ).fetchall()
        owned_ids = {r["id"] for r in owned_rows}
        if not set(ids_to_check).issubset(owned_ids):
            raise HTTPException(
                status_code=404,
                detail="One or more selected garments were not found in your closet.",
            )

        cursor = conn.execute(
            """
            INSERT INTO saved_outfits (user_id, top_id, bottom_id, shoes_id, accessory_id, occasion, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"],
                payload.top_id,
                payload.bottom_id,
                payload.shoes_id,
                payload.accessory_id,
                payload.occasion.strip() or "Everyday",
                payload.note.strip(),
            ),
        )
        new_id = cursor.lastrowid
        conn.commit()
        created = _fetch_outfit_row(conn, new_id, current_user["id"])

    return created or {}


@app.delete("/api/outfits/{outfit_id}")
def delete_outfit(outfit_id: int, current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM saved_outfits WHERE id = ? AND user_id = ?",
            (outfit_id, current_user["id"]),
        )
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Saved look not found.")
    return {"deleted": True, "id": outfit_id}


# ---------------------------------------------------------------------------
# Virtual Try-On Endpoint (Placeholder ready for FASHN / Replicate)
# ---------------------------------------------------------------------------

@app.post("/api/tryon")
async def generate_virtual_tryon(
    payload: TryOnRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Generate a photorealistic Virtual Try-On image.

    -------------------------------------------------------------------------
    VIRTUAL TRY-ON INTEGRATION POINT (FASHN / Replicate):
    1. Add `TRYON_PROVIDER=fashn` (or `replicate`) and `TRYON_API_KEY=...`
       to your project root `.env` file.
    2. For FASHN API (https://api.fashn.ai/v1/run), send the base model image
       plus the garment image URLs for top/bottom/shoes/accessory.
    3. For Replicate (e.g., IDM-VTON), upload the garment PNGs and poll the
       prediction until `status == "succeeded"`, then return `result_image_url`.
    -------------------------------------------------------------------------
    """
    selected_ids = [
        i for i in (payload.top_id, payload.bottom_id, payload.shoes_id, payload.accessory_id) if i is not None
    ]
    if not selected_ids:
        raise HTTPException(status_code=400, detail="Select at least one garment before generating a try-on.")

    with get_connection() as conn:
        placeholders = ",".join("?" for _ in selected_ids)
        rows = conn.execute(
            f"SELECT id, name, category, color, image_url FROM wardrobe_items WHERE user_id = ? AND id IN ({placeholders})",
            [current_user["id"], *selected_ids],
        ).fetchall()

    items = [row_to_dict(r) for r in rows]
    api_key = os.getenv("TRYON_API_KEY", "").strip()
    provider = os.getenv("TRYON_PROVIDER", "fashn").strip().lower()

    if not api_key:
        return {
            "configured": False,
            "provider": provider,
            "result_image_url": None,
            "message": (
                "Virtual Try-On is ready to connect! Add TRYON_API_KEY (and optional TRYON_PROVIDER=fashn "
                "or replicate) to D:\\DripLab\\.env to generate photorealistic try-on renders."
            ),
            "selected_items": items,
        }

    # Placeholder when a key is present — ready to wire straight into FASHN / Replicate SDK/HTTP calls
    return {
        "configured": True,
        "provider": provider,
        "result_image_url": None,
        "message": (
            f"TRYON_API_KEY detected for provider '{provider}'. Plug in your base model image URL and "
            "provider request inside generate_virtual_tryon() in backend/main.py to return live renders."
        ),
        "selected_items": items,
    }


# ---------------------------------------------------------------------------
# Static File Mounts
# ---------------------------------------------------------------------------

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
