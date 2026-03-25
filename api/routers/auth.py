import aiosqlite
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response

from api.core.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    verify_password,
)
from api.core.config import get_settings
from api.core.database import get_db
from api.models.auth import LoginRequest, RegisterRequest, UserResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _cookie_opts() -> dict:
    settings = get_settings()
    return {
        "httponly": True,
        "samesite": "strict",
        "secure": settings.cookie_secure,  # Environment-driven (security audit H1)
        "path": "/",
    }


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(req: RegisterRequest, db: aiosqlite.Connection = Depends(get_db)):
    # Security audit C2: Registration gated behind config
    settings = get_settings()
    if not settings.registration_enabled:
        raise HTTPException(status_code=403, detail="Registration is disabled")

    cursor = await db.execute("SELECT id FROM users WHERE email = ?", (req.email,))
    if await cursor.fetchone():
        raise HTTPException(status_code=409, detail="Email already registered")

    hashed = hash_password(req.password)
    cursor = await db.execute(
        "INSERT INTO users (email, password_hash) VALUES (?, ?)",
        (req.email, hashed),
    )
    await db.commit()
    return UserResponse(id=cursor.lastrowid, email=req.email)


@router.post("/login", response_model=UserResponse)
async def login(req: LoginRequest, response: Response, db: aiosqlite.Connection = Depends(get_db)):
    cursor = await db.execute(
        "SELECT id, email, password_hash FROM users WHERE email = ?",
        (req.email,),
    )
    row = await cursor.fetchone()
    if not row or not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(row["id"], row["email"])
    refresh_token = create_refresh_token(row["id"])

    response.set_cookie("access_token", access_token, max_age=900, **_cookie_opts())
    response.set_cookie("refresh_token", refresh_token, max_age=604800, **_cookie_opts())

    return UserResponse(id=row["id"], email=row["email"])


@router.post("/refresh", response_model=UserResponse)
async def refresh(
    response: Response, refresh_token: str | None = Cookie(None), db: aiosqlite.Connection = Depends(get_db)
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="No refresh token")

    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")

    user_id = int(payload["sub"])
    cursor = await db.execute("SELECT id, email FROM users WHERE id = ?", (user_id,))
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="User not found")

    new_access = create_access_token(row["id"], row["email"])
    response.set_cookie("access_token", new_access, max_age=900, **_cookie_opts())

    return UserResponse(id=row["id"], email=row["email"])


@router.post("/logout", status_code=204)
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")


@router.get("/me", response_model=UserResponse)
async def get_me(user: dict = Depends(get_current_user)):
    return UserResponse(id=user["id"], email=user["email"])
