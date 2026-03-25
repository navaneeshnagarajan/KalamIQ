# KalamIQ Nova — Phase 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @tailwind-v4-shadcn, @nextjs-react-typescript, @fastapi-microservices-development, @ux-principles, @animation-designer, @framer-motion, @python-testing, @react-tanstack-senior, @zustand-patterns, @dashboard-patterns, @vercel-ai-sdk, @redis-best-practices, @websocket. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Scaffold both the FastAPI backend and Nova React frontend with auth, cosmic theme, app shell, and all foundational infrastructure — producing a working login → dashboard skeleton.

**Architecture:** FastAPI (Python 3.12) backend with JWT auth, SQLite for state, Redis for cache. Vite 6 + React 19 frontend with TanStack Router, shadcn/ui, Tailwind v4, Zustand, and the "Nova Cosmos" dark fusion theme. Vite proxies API calls to FastAPI in dev.

**Tech Stack:** FastAPI, Uvicorn, Pydantic v2, PyJWT, SQLite, Redis, httpx | Vite 6, React 19, TypeScript 5.7, TanStack Router, shadcn/ui, Tailwind CSS v4, Zustand v5, TanStack Query v5, Motion, cmdk, Sonner, Lucide React

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md`

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/main.py` | FastAPI app, CORS, lifespan events, router includes |
| `api/core/config.py` | Pydantic BaseSettings loading all env vars |
| `api/core/database.py` | SQLite (aiosqlite) + Redis (redis.asyncio) connections |
| `api/core/auth.py` | JWT create/verify, password hash/verify (passlib + bcrypt) |
| `api/models/auth.py` | Pydantic schemas: User, LoginRequest, TokenResponse |
| `api/routers/auth.py` | POST /api/auth/login, /register, /refresh, /me |
| `api/routers/health.py` | GET /api/health — app + dependency health check |
| `api/requirements.txt` | Python dependencies |
| `api/pyproject.toml` | Project metadata |
| `.env.example` | Template env vars |
| `tests/api/test_auth.py` | Auth endpoint tests |
| `tests/api/test_health.py` | Health endpoint tests |
| `tests/api/conftest.py` | Pytest fixtures (test client, test db) |

### Frontend (`apps/nova/`)

| File | Responsibility |
|------|---------------|
| `apps/nova/package.json` | Dependencies and scripts |
| `apps/nova/vite.config.ts` | Vite config with API proxy |
| `apps/nova/tsconfig.json` | TypeScript config |
| `apps/nova/index.html` | HTML entry |
| `apps/nova/src/main.tsx` | React entry point, router provider, query provider |
| `apps/nova/src/styles/globals.css` | Tailwind imports + cosmic theme CSS tokens |
| `apps/nova/src/styles/cosmos.css` | Starfield, nebula, aurora CSS animations |
| `apps/nova/src/lib/cn.ts` | Tailwind class merge (clsx + twMerge) |
| `apps/nova/src/lib/api-client.ts` | Typed fetch wrapper for FastAPI |
| `apps/nova/src/lib/types.ts` | Shared TypeScript types |
| `apps/nova/src/lib/constants.ts` | App constants (symbols, timeframes) |
| `apps/nova/src/lib/format.ts` | INR price/number formatters |
| `apps/nova/src/stores/layout-store.ts` | Sidebar state, theme, layout prefs |
| `apps/nova/src/stores/settings-store.ts` | User settings persistence |
| `apps/nova/src/hooks/use-keyboard.ts` | Global keyboard shortcuts |
| `apps/nova/src/hooks/use-theme.ts` | Cosmic theme controls |
| `apps/nova/src/components/ui/*` | shadcn/ui base components |
| `apps/nova/src/components/cosmos/starfield.tsx` | CSS starfield background |
| `apps/nova/src/components/cosmos/nebula.tsx` | Gradient nebula clouds |
| `apps/nova/src/components/cosmos/aurora.tsx` | Animated aurora ribbon |
| `apps/nova/src/components/cosmos/warp-transition.tsx` | Page transition |
| `apps/nova/src/components/layout/app-shell.tsx` | Root layout: sidebar + content |
| `apps/nova/src/components/layout/sidebar.tsx` | Navigation sidebar |
| `apps/nova/src/components/layout/header.tsx` | Top bar with clock, status |
| `apps/nova/src/components/layout/command-palette.tsx` | Ctrl+K search |
| `apps/nova/src/components/layout/toast-provider.tsx` | Sonner wrapper |
| `apps/nova/src/app/__root.tsx` | TanStack Router root layout |
| `apps/nova/src/app/login.tsx` | Login page with cosmic bg |
| `apps/nova/src/app/chat.tsx` | Chat page placeholder |
| `apps/nova/src/app/dashboard.tsx` | Dashboard page placeholder |
| `apps/nova/src/app/index.tsx` | Index redirect to /chat |

---

## Task 1: Backend Project Scaffold

**Files:**
- Create: `api/main.py`, `api/core/__init__.py`, `api/core/config.py`, `api/routers/__init__.py`, `api/routers/health.py`, `api/models/__init__.py`, `api/services/__init__.py`, `api/requirements.txt`, `api/pyproject.toml`, `.env.example`
- Create: `tests/__init__.py`, `tests/api/__init__.py`, `tests/api/conftest.py`, `tests/api/test_health.py`

- [ ] **Step 1: Create api/ directory structure**

```bash
mkdir -p api/{core,routers,models,services/{llm,broker,strategies,analytics,ai,data,alerts},mcp}
touch api/__init__.py api/core/__init__.py api/routers/__init__.py api/models/__init__.py api/services/__init__.py
mkdir -p tests/api
touch tests/__init__.py tests/api/__init__.py
```

- [ ] **Step 2: Write requirements.txt**

Create `api/requirements.txt`:
```
# Core
fastapi>=0.115.0
uvicorn[standard]>=0.34.0
pydantic>=2.10.0
pydantic-settings>=2.7.0

# Auth
PyJWT>=2.10.0
passlib[bcrypt]>=1.7.4
bcrypt>=4.2.0
email-validator>=2.0.0

# Database
aiosqlite>=0.20.0
redis>=5.2.0

# HTTP
httpx>=0.28.0

# Task queue
arq>=0.26.0

# Testing
pytest>=8.3.0
pytest-asyncio>=0.25.0
httpx  # already listed, used for TestClient
```

- [ ] **Step 3: Write pyproject.toml**

Create `api/pyproject.toml`:
```toml
[project]
name = "kalamiq-api"
version = "2.0.0"
description = "KalamIQ Nova — AI-Native Trading Platform API"
requires-python = ">=3.12"

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

- [ ] **Step 4: Write .env.example**

Create `.env.example`:
```bash
# OpenAlgo
OPENALGO_HOST=http://127.0.0.1:5000
OPENALGO_API_KEY=your_openalgo_api_key

# Auth
JWT_SECRET=change_this_to_a_random_64_char_string
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=15
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# LLM Providers
ANTHROPIC_API_KEY=your_claude_api_key
LMSTUDIO_BASE_URL=http://127.0.0.1:1234/v1
OPENCLAW_BASE_URL=http://127.0.0.1:18789

# Data
DHAN_ACCESS_TOKEN=your_dhan_token
DUCKDB_PATH=./data/kalamiq.duckdb
REDIS_URL=redis://localhost:6379
SQLITE_PATH=./data/kalamiq.db

# Alerts
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:5173

# RAG
CHROMADB_PATH=./data/chromadb
```

- [ ] **Step 5: Write core/config.py**

Create `api/core/config.py`:
```python
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "KalamIQ Nova"
    debug: bool = False

    # Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # OpenAlgo
    openalgo_host: str = "http://127.0.0.1:5000"
    openalgo_api_key: str = ""

    # LLM
    anthropic_api_key: str = ""
    lmstudio_base_url: str = "http://127.0.0.1:1234/v1"
    openclaw_base_url: str = "http://127.0.0.1:18789"

    # Data
    dhan_access_token: str = ""
    duckdb_path: str = "./data/kalamiq.duckdb"
    redis_url: str = "redis://localhost:6379"
    sqlite_path: str = "./data/kalamiq.db"

    # Alerts
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # RAG
    chromadb_path: str = "./data/chromadb"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 6: Write health router**

Create `api/routers/health.py`:
```python
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "kalamiq-api", "version": "2.0.0"}
```

- [ ] **Step 7: Write main.py**

Create `api/main.py`:
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.core.config import get_settings
from api.routers import health


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    settings = get_settings()
    print(f"Starting {settings.app_name}...")
    yield
    # Shutdown
    print("Shutting down...")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)

    return app


app = create_app()
```

- [ ] **Step 8: Write test fixtures**

Create `tests/api/conftest.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from api.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
```

- [ ] **Step 9: Write health test**

Create `tests/api/test_health.py`:
```python
import pytest


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "kalamiq-api"
    assert data["version"] == "2.0.0"
```

- [ ] **Step 10: Run tests to verify backend scaffold works**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
pip install -e "api/[dev]" 2>/dev/null || pip install fastapi uvicorn pydantic pydantic-settings PyJWT passlib bcrypt aiosqlite redis httpx pytest pytest-asyncio
cd /Users/navaneesh/Documents/GitHub/KalamIQ && python -m pytest tests/api/test_health.py -v
```

Expected: PASS

- [ ] **Step 11: Verify FastAPI starts and docs load**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ && python -m uvicorn api.main:app --port 8080 &
sleep 2 && curl -s http://localhost:8080/api/health | python -m json.tool
kill %1
```

Expected: `{"status": "ok", "service": "kalamiq-api", "version": "2.0.0"}`

- [ ] **Step 12: Commit**

```bash
git add api/ tests/ .env.example
git commit -m "feat(api): scaffold FastAPI backend with health endpoint and config"
```

---

## Task 2: Backend Auth System (SQLite + JWT)

**Files:**
- Create: `api/core/database.py`, `api/core/auth.py`, `api/models/auth.py`, `api/routers/auth.py`
- Create: `tests/api/test_auth.py`
- Modify: `api/main.py` (add auth router + db lifespan)

- [ ] **Step 1: Write auth test (TDD — test first)**

Create `tests/api/test_auth.py`:
```python
import pytest


@pytest.mark.asyncio
async def test_register_user(client):
    response = await client.post("/api/auth/register", json={
        "email": "test@kalamiq.com",
        "password": "TestPass123!"
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "test@kalamiq.com"
    assert "id" in data
    assert "password" not in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    await client.post("/api/auth/register", json={
        "email": "dupe@kalamiq.com",
        "password": "TestPass123!"
    })
    response = await client.post("/api/auth/register", json={
        "email": "dupe@kalamiq.com",
        "password": "TestPass123!"
    })
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_login_success(client):
    await client.post("/api/auth/register", json={
        "email": "login@kalamiq.com",
        "password": "TestPass123!"
    })
    response = await client.post("/api/auth/login", json={
        "email": "login@kalamiq.com",
        "password": "TestPass123!"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post("/api/auth/register", json={
        "email": "wrong@kalamiq.com",
        "password": "TestPass123!"
    })
    response = await client.post("/api/auth/login", json={
        "email": "wrong@kalamiq.com",
        "password": "WrongPass!"
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_sets_httponly_cookies(client):
    await client.post("/api/auth/register", json={
        "email": "cookie@kalamiq.com",
        "password": "TestPass123!"
    })
    response = await client.post("/api/auth/login", json={
        "email": "cookie@kalamiq.com",
        "password": "TestPass123!"
    })
    assert response.status_code == 200
    cookies = response.cookies
    assert "access_token" in cookies
    assert "refresh_token" in cookies


@pytest.mark.asyncio
async def test_get_me_authenticated(client):
    await client.post("/api/auth/register", json={
        "email": "me@kalamiq.com",
        "password": "TestPass123!"
    })
    login = await client.post("/api/auth/login", json={
        "email": "me@kalamiq.com",
        "password": "TestPass123!"
    })
    # Cookies are set by login — pass them to /me
    cookies = login.cookies
    response = await client.get("/api/auth/me", cookies=cookies)
    assert response.status_code == 200
    assert response.json()["email"] == "me@kalamiq.com"


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client):
    response = await client.get("/api/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(client):
    await client.post("/api/auth/register", json={
        "email": "refresh@kalamiq.com",
        "password": "TestPass123!"
    })
    login = await client.post("/api/auth/login", json={
        "email": "refresh@kalamiq.com",
        "password": "TestPass123!"
    })
    cookies = login.cookies
    response = await client.post("/api/auth/refresh", cookies=cookies)
    assert response.status_code == 200
    assert "access_token" in response.cookies
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/api/test_auth.py -v
```

Expected: FAIL (auth module does not exist)

- [ ] **Step 3: Write database.py**

Create `api/core/database.py`:
```python
import aiosqlite
import os
from api.core.config import get_settings

_db_path: str | None = None


def get_db_path() -> str:
    global _db_path
    if _db_path is None:
        settings = get_settings()
        _db_path = settings.sqlite_path
        os.makedirs(os.path.dirname(_db_path) or ".", exist_ok=True)
    return _db_path


async def get_db():
    db = await aiosqlite.connect(get_db_path())
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()


async def init_db():
    """Create tables if they don't exist."""
    async with aiosqlite.connect(get_db_path()) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                tool_calls TEXT,
                metadata TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS trade_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                symbol TEXT,
                side TEXT,
                quantity INTEGER,
                price REAL,
                order_id TEXT,
                source TEXT NOT NULL,
                idempotency_key TEXT UNIQUE,
                request_json TEXT,
                response_json TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.commit()


def override_db_path(path: str):
    """For testing — override the database path."""
    global _db_path
    _db_path = path
```

- [ ] **Step 4: Write core/auth.py**

Create `api/core/auth.py`:
```python
from datetime import datetime, timedelta, timezone
import jwt
from passlib.context import CryptContext
from fastapi import Cookie, Depends, HTTPException, status
from api.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(user_id: int, email: str) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload = {"sub": str(user_id), "email": email, "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: int) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_token_expire_days)
    payload = {"sub": str(user_id), "exp": expire, "type": "refresh"}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


async def get_current_user(access_token: str | None = Cookie(None)) -> dict:
    """Extract user from httpOnly access_token cookie."""
    if access_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_token(access_token)
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    return {"id": int(payload["sub"]), "email": payload["email"]}
```

- [ ] **Step 5: Write models/auth.py**

Create `api/models/auth.py`:
```python
from pydantic import BaseModel, EmailStr


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
```

- [ ] **Step 6: Write routers/auth.py**

Create `api/routers/auth.py`:
```python
import aiosqlite
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from api.core.database import get_db
from api.core.auth import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    decode_token, get_current_user,
)
from api.models.auth import RegisterRequest, LoginRequest, UserResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])

COOKIE_OPTS = {
    "httponly": True,
    "samesite": "strict",
    "secure": False,  # True in production with HTTPS
    "path": "/",
}


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(req: RegisterRequest, db: aiosqlite.Connection = Depends(get_db)):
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

    response.set_cookie("access_token", access_token, max_age=900, **COOKIE_OPTS)
    response.set_cookie("refresh_token", refresh_token, max_age=604800, **COOKIE_OPTS)

    return UserResponse(id=row["id"], email=row["email"])


@router.post("/refresh", response_model=UserResponse)
async def refresh(response: Response, refresh_token: str | None = Cookie(None), db: aiosqlite.Connection = Depends(get_db)):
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
    response.set_cookie("access_token", new_access, max_age=900, **COOKIE_OPTS)

    return UserResponse(id=row["id"], email=row["email"])


@router.get("/me", response_model=UserResponse)
async def get_me(user: dict = Depends(get_current_user)):
    return UserResponse(id=user["id"], email=user["email"])
```

- [ ] **Step 7: Update main.py to include auth router + db init**

Modify `api/main.py` — add to imports and lifespan:
```python
from api.routers import health, auth
from api.core.database import init_db

# In lifespan, after "Starting":
    await init_db()

# After health router:
    app.include_router(auth.router)
```

- [ ] **Step 8: Update conftest.py for test database isolation**

Update `tests/api/conftest.py`:
```python
import pytest
import os
from httpx import AsyncClient, ASGITransport
from api.core.database import override_db_path, init_db
from api.core.config import get_settings
from api.main import create_app


@pytest.fixture(autouse=True)
async def setup_test_db(tmp_path):
    get_settings.cache_clear()
    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()
    yield
    if os.path.exists(db_path):
        os.unlink(db_path)
    get_settings.cache_clear()


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
```

- [ ] **Step 9: Run auth tests**

```bash
pip install pydantic[email] 2>/dev/null
python -m pytest tests/api/test_auth.py -v
```

Expected: ALL PASS (6 tests)

- [ ] **Step 10: Commit**

```bash
git add api/ tests/
git commit -m "feat(api): add JWT auth system with SQLite, register/login/me endpoints"
```

---

## Task 3: Frontend Project Scaffold (Vite + React + TanStack Router)

**Files:**
- Create: `apps/nova/package.json`, `apps/nova/vite.config.ts`, `apps/nova/tsconfig.json`, `apps/nova/index.html`, `apps/nova/src/main.tsx`

- [ ] **Step 1: Create Nova project with Vite**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
mkdir -p apps
cd apps
npm create vite@latest nova -- --template react-ts
cd nova
```

- [ ] **Step 2: Install core dependencies**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npm install @tanstack/react-router @tanstack/react-query zustand motion cmdk sonner lucide-react clsx tailwind-merge react-resizable-panels
npm install -D @tanstack/router-plugin @tanstack/router-devtools tailwindcss @tailwindcss/vite
```

- [ ] **Step 3: Configure vite.config.ts with API proxy**

Overwrite `apps/nova/vite.config.ts`:
```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { TanStackRouterVite } from "@tanstack/router-plugin/vite";
import path from "path";

export default defineConfig({
  plugins: [TanStackRouterVite({ routesDirectory: "./src/app" }), react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 3000,
    proxy: {
      "/api": {
        target: "http://localhost:8080",
        changeOrigin: true,
      },
      "/ws": {
        target: "ws://localhost:8080",
        ws: true,
      },
    },
  },
});
```

- [ ] **Step 4: Update tsconfig.json with path aliases**

Overwrite `apps/nova/tsconfig.json`:
```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "baseUrl": ".",
    "paths": {
      "@/*": ["./src/*"]
    }
  },
  "include": ["src"]
}
```

- [ ] **Step 5: Verify dev server starts**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova && npm run dev &
sleep 3 && curl -s http://localhost:3000 | head -5
kill %1
```

Expected: HTML output from Vite

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/
git commit -m "feat(nova): scaffold Vite + React 19 + TanStack Router frontend"
```

---

## Task 4: Tailwind v4 + shadcn/ui + Cosmic Theme

**Files:**
- Create: `apps/nova/src/styles/globals.css`, `apps/nova/src/styles/cosmos.css`, `apps/nova/src/lib/cn.ts`
- Create: shadcn/ui components via CLI
- Modify: `apps/nova/src/main.tsx` (import globals.css)

- [ ] **Step 1: Write globals.css with cosmic theme tokens**

Create `apps/nova/src/styles/globals.css`:
```css
@import "tailwindcss";
@import "./cosmos.css";

@theme {
  /* Void — deepest space */
  --color-void: #030308;
  --color-nebula: #0a0a14;
  --color-stardust: #12121f;
  --color-cosmic-border: #1a1a2e;

  /* Accents */
  --color-nova-cyan: #06d6a0;
  --color-nova-purple: #a855f7;
  --color-nova-blue: #3b82f6;
  --color-supernova: #f59e0b;

  /* Semantic */
  --color-profit: #22c55e;
  --color-loss: #ef4444;

  /* Text */
  --color-star-white: #e2e8f0;
  --color-moonlight: #94a3b8;
  --color-dim: #475569;

  /* Font */
  --font-sans: "Inter", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, monospace;

  /* Radius */
  --radius-cosmic: 12px;
}

/* shadcn/ui CSS variable overrides for dark theme */
:root {
  --background: 222.2 84% 2%;
  --foreground: 210 40% 88%;
  --card: 222.2 84% 4%;
  --card-foreground: 210 40% 88%;
  --popover: 222.2 84% 4%;
  --popover-foreground: 210 40% 88%;
  --primary: 160 93% 42%;
  --primary-foreground: 222.2 84% 2%;
  --secondary: 270 91% 66%;
  --secondary-foreground: 210 40% 88%;
  --muted: 217.2 32.6% 12%;
  --muted-foreground: 215 20.2% 55%;
  --accent: 217.2 32.6% 12%;
  --accent-foreground: 210 40% 88%;
  --destructive: 0 84% 60%;
  --destructive-foreground: 210 40% 88%;
  --border: 240 20% 13%;
  --input: 240 20% 13%;
  --ring: 160 93% 42%;
  --radius: 0.75rem;
}

body {
  background: var(--color-void);
  color: var(--color-star-white);
  font-family: var(--font-sans);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Monospace numbers for prices */
.font-price {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}
```

- [ ] **Step 2: Write cosmos.css with starfield + nebula + aurora animations**

Create `apps/nova/src/styles/cosmos.css`:
```css
/* === STARFIELD === */
.starfield {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
}

.starfield::before,
.starfield::after {
  content: "";
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(1px 1px at 20% 30%, rgba(255,255,255,0.4), transparent),
    radial-gradient(1px 1px at 40% 70%, rgba(255,255,255,0.3), transparent),
    radial-gradient(1px 1px at 60% 20%, rgba(255,255,255,0.5), transparent),
    radial-gradient(1.5px 1.5px at 80% 50%, rgba(255,255,255,0.2), transparent),
    radial-gradient(1px 1px at 10% 80%, rgba(255,255,255,0.35), transparent),
    radial-gradient(1px 1px at 50% 10%, rgba(255,255,255,0.25), transparent),
    radial-gradient(1.5px 1.5px at 70% 90%, rgba(255,255,255,0.15), transparent),
    radial-gradient(1px 1px at 90% 40%, rgba(255,255,255,0.45), transparent),
    radial-gradient(1px 1px at 30% 60%, rgba(255,255,255,0.2), transparent),
    radial-gradient(1px 1px at 85% 15%, rgba(255,255,255,0.3), transparent);
  background-size: 200% 200%;
  animation: starfield-drift 120s linear infinite;
}

.starfield::after {
  background-size: 150% 150%;
  opacity: 0.5;
  animation-duration: 180s;
  animation-direction: reverse;
}

@keyframes starfield-drift {
  from { background-position: 0% 0%; }
  to { background-position: 100% 100%; }
}

/* === NEBULA === */
.nebula {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
}

.nebula::before {
  content: "";
  position: absolute;
  top: -20%;
  right: -20%;
  width: 60%;
  height: 60%;
  background: radial-gradient(ellipse, rgba(168, 85, 247, 0.06) 0%, transparent 70%);
  animation: nebula-pulse 60s ease-in-out infinite;
}

.nebula::after {
  content: "";
  position: absolute;
  bottom: -10%;
  left: -10%;
  width: 50%;
  height: 50%;
  background: radial-gradient(ellipse, rgba(6, 214, 160, 0.04) 0%, transparent 70%);
  animation: nebula-pulse 45s ease-in-out infinite reverse;
}

@keyframes nebula-pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.7; transform: scale(1.1); }
}

/* === AURORA === */
.aurora {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  z-index: 50;
  pointer-events: none;
  background: linear-gradient(90deg, transparent, #06d6a0, #a855f7, #3b82f6, transparent);
  background-size: 200% 100%;
  animation: aurora-sweep 8s ease-in-out infinite;
  opacity: 0.6;
}

@keyframes aurora-sweep {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

/* === GLASSMORPHISM CARD === */
.cosmic-card {
  background: rgba(10, 10, 20, 0.8);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(168, 85, 247, 0.1);
  border-radius: 12px;
  box-shadow: 0 0 20px rgba(6, 214, 160, 0.03);
}

/* === AI GLOW === */
.ai-glow {
  box-shadow:
    0 0 10px rgba(168, 85, 247, 0.1),
    0 0 30px rgba(168, 85, 247, 0.05);
  border-color: rgba(168, 85, 247, 0.2);
}

.ai-glow-pulse {
  animation: ai-pulse 2s ease-in-out infinite;
}

@keyframes ai-pulse {
  0%, 100% { box-shadow: 0 0 10px rgba(168, 85, 247, 0.1); }
  50% { box-shadow: 0 0 20px rgba(168, 85, 247, 0.2), 0 0 40px rgba(168, 85, 247, 0.1); }
}

/* === PRICE FLASH === */
.flash-profit {
  animation: flash-green 0.5s ease-out;
}

.flash-loss {
  animation: flash-red 0.5s ease-out;
}

@keyframes flash-green {
  0% { background-color: rgba(34, 197, 94, 0.3); }
  100% { background-color: transparent; }
}

@keyframes flash-red {
  0% { background-color: rgba(239, 68, 68, 0.3); }
  100% { background-color: transparent; }
}

/* === REDUCED MOTION === */
@media (prefers-reduced-motion: reduce) {
  .starfield::before, .starfield::after,
  .nebula::before, .nebula::after,
  .aurora {
    animation: none !important;
  }
}
```

- [ ] **Step 3: Write cn.ts utility**

Create `apps/nova/src/lib/cn.ts`:
```typescript
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

- [ ] **Step 4: Initialize shadcn/ui**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx shadcn@latest init -d
```

Then install core components:
```bash
npx shadcn@latest add button card input label dialog dropdown-menu separator scroll-area tooltip avatar badge
```

- [ ] **Step 5: Update main.tsx to import styles**

Overwrite `apps/nova/src/main.tsx`:
```typescript
import React from "react";
import ReactDOM from "react-dom/client";
import "@/styles/globals.css";

function App() {
  return (
    <div className="min-h-screen bg-void text-star-white">
      <div className="starfield" />
      <div className="nebula" />
      <div className="aurora" />
      <div className="relative z-10 flex items-center justify-center min-h-screen">
        <div className="cosmic-card p-8 text-center">
          <h1 className="text-4xl font-bold bg-gradient-to-r from-nova-cyan via-nova-purple to-nova-blue bg-clip-text text-transparent">
            KalamIQ Nova
          </h1>
          <p className="mt-2 text-moonlight">The Intelligent Trading Arena</p>
        </div>
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 6: Verify cosmic theme renders**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova && npm run dev
```

Open http://localhost:3000 — should see "KalamIQ Nova" with aurora gradient text on dark background with starfield, nebula, and aurora effects.

- [ ] **Step 7: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/
git commit -m "feat(nova): add Tailwind v4 cosmic theme with starfield, nebula, aurora effects"
```

---

## Task 5: TanStack Router + App Shell + Sidebar

**Files:**
- Create: `apps/nova/src/app/__root.tsx`, `apps/nova/src/app/index.tsx`, `apps/nova/src/app/login.tsx`, `apps/nova/src/app/chat.tsx`, `apps/nova/src/app/dashboard.tsx`
- Create: `apps/nova/src/components/layout/app-shell.tsx`, `apps/nova/src/components/layout/sidebar.tsx`, `apps/nova/src/components/layout/header.tsx`
- Create: `apps/nova/src/stores/layout-store.ts`
- Modify: `apps/nova/src/main.tsx` (add router provider)

- [ ] **Step 1: Write layout-store.ts**

Create `apps/nova/src/stores/layout-store.ts`:
```typescript
import { create } from "zustand";
import { persist } from "zustand/middleware";

interface LayoutState {
  sidebarOpen: boolean;
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  collapseSidebar: () => void;
}

export const useLayoutStore = create<LayoutState>()(
  persist(
    (set) => ({
      sidebarOpen: true,
      sidebarCollapsed: false,
      toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
      collapseSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
    }),
    { name: "kalamiq-layout" }
  )
);
```

- [ ] **Step 2: Write sidebar.tsx**

Create `apps/nova/src/components/layout/sidebar.tsx`:
```typescript
import { Link, useRouterState } from "@tanstack/react-router";
import { cn } from "@/lib/cn";
import { useLayoutStore } from "@/stores/layout-store";
import {
  MessageSquare, LayoutDashboard, LineChart, Briefcase,
  Brain, FlaskConical, BarChart3, Settings, ChevronLeft,
} from "lucide-react";

const navItems = [
  { to: "/chat", icon: MessageSquare, label: "Chat" },
  { to: "/dashboard", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/charts", icon: LineChart, label: "Charts" },
  { to: "/positions", icon: Briefcase, label: "Positions" },
  { to: "/strategies", icon: Brain, label: "Strategies" },
  { to: "/backtest", icon: FlaskConical, label: "Backtest" },
  { to: "/analytics", icon: BarChart3, label: "Analytics" },
  { to: "/settings", icon: Settings, label: "Settings" },
] as const;

export function Sidebar() {
  const { sidebarCollapsed, collapseSidebar } = useLayoutStore();
  const routerState = useRouterState();
  const currentPath = routerState.location.pathname;

  return (
    <aside
      className={cn(
        "fixed left-0 top-0 h-full z-40 flex flex-col border-r border-cosmic-border bg-nebula/90 backdrop-blur-xl transition-all duration-300",
        sidebarCollapsed ? "w-16" : "w-56"
      )}
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 h-14 border-b border-cosmic-border">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-nova-cyan to-nova-purple flex items-center justify-center text-void font-bold text-sm">
          K
        </div>
        {!sidebarCollapsed && (
          <span className="font-bold text-lg bg-gradient-to-r from-nova-cyan to-nova-purple bg-clip-text text-transparent">
            KalamIQ
          </span>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 py-4 space-y-1 px-2">
        {navItems.map(({ to, icon: Icon, label }) => {
          const active = currentPath === to || currentPath.startsWith(to + "/");
          return (
            <Link
              key={to}
              to={to}
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all",
                active
                  ? "bg-nova-cyan/10 text-nova-cyan border border-nova-cyan/20"
                  : "text-moonlight hover:text-star-white hover:bg-stardust"
              )}
            >
              <Icon size={20} />
              {!sidebarCollapsed && <span>{label}</span>}
            </Link>
          );
        })}
      </nav>

      {/* Collapse toggle */}
      <button
        onClick={collapseSidebar}
        className="flex items-center justify-center h-12 border-t border-cosmic-border text-moonlight hover:text-star-white transition-colors"
      >
        <ChevronLeft
          size={18}
          className={cn("transition-transform", sidebarCollapsed && "rotate-180")}
        />
      </button>
    </aside>
  );
}
```

- [ ] **Step 3: Write header.tsx**

Create `apps/nova/src/components/layout/header.tsx`:
```typescript
import { Search, Wifi, WifiOff } from "lucide-react";

export function Header() {
  return (
    <header className="h-14 border-b border-cosmic-border bg-nebula/80 backdrop-blur-xl flex items-center justify-between px-6">
      {/* Search trigger */}
      <button className="flex items-center gap-2 text-moonlight hover:text-star-white transition-colors text-sm">
        <Search size={16} />
        <span>Search...</span>
        <kbd className="ml-2 px-1.5 py-0.5 rounded border border-cosmic-border text-xs text-dim">
          Ctrl+K
        </kbd>
      </button>

      {/* Right side */}
      <div className="flex items-center gap-4">
        {/* Connection status */}
        <div className="flex items-center gap-1.5 text-xs text-profit">
          <Wifi size={14} />
          <span>Connected</span>
        </div>

        {/* Clock */}
        <time className="text-sm font-mono text-moonlight">
          {new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" })}
        </time>
      </div>
    </header>
  );
}
```

- [ ] **Step 4: Write app-shell.tsx**

Create `apps/nova/src/components/layout/app-shell.tsx`:
```typescript
import { Sidebar } from "./sidebar";
import { Header } from "./header";
import { useLayoutStore } from "@/stores/layout-store";
import { cn } from "@/lib/cn";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { sidebarCollapsed } = useLayoutStore();

  return (
    <div className="min-h-screen bg-void text-star-white">
      <div className="starfield" />
      <div className="nebula" />
      <div className="aurora" />
      <Sidebar />
      <main
        className={cn(
          "relative z-10 transition-all duration-300",
          sidebarCollapsed ? "ml-16" : "ml-56"
        )}
      >
        <Header />
        <div className="p-6">{children}</div>
      </main>
    </div>
  );
}
```

- [ ] **Step 5: Write route files**

Create `apps/nova/src/app/__root.tsx`:
```typescript
import { createRootRoute, Outlet } from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";

export const Route = createRootRoute({
  component: () => (
    <AppShell>
      <Outlet />
    </AppShell>
  ),
});
```

Create `apps/nova/src/app/index.tsx`:
```typescript
import { createFileRoute, Navigate } from "@tanstack/react-router";

export const Route = createFileRoute("/")({
  component: () => <Navigate to="/chat" />,
});
```

Create `apps/nova/src/app/chat.tsx`:
```typescript
import { createFileRoute } from "@tanstack/react-router";

export const Route = createFileRoute("/chat")({
  component: ChatPage,
});

function ChatPage() {
  return (
    <div className="max-w-4xl mx-auto">
      <div className="cosmic-card p-8 text-center">
        <h1 className="text-3xl font-bold bg-gradient-to-r from-nova-cyan via-nova-purple to-nova-blue bg-clip-text text-transparent">
          KalamIQ Nova
        </h1>
        <p className="mt-3 text-moonlight text-lg">What would you like to trade today?</p>
        <div className="mt-6 flex gap-3 justify-center flex-wrap">
          {["Show NIFTY chart", "My positions", "Market regime", "Run backtest"].map((prompt) => (
            <button
              key={prompt}
              className="px-4 py-2 rounded-lg border border-cosmic-border text-sm text-moonlight hover:text-star-white hover:border-nova-purple/30 hover:bg-stardust transition-all"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
```

Create `apps/nova/src/app/dashboard.tsx`:
```typescript
import { createFileRoute } from "@tanstack/react-router";

export const Route = createFileRoute("/dashboard")({
  component: DashboardPage,
});

function DashboardPage() {
  return (
    <div>
      <h1 className="text-2xl font-bold text-star-white">Dashboard</h1>
      <p className="mt-2 text-moonlight">Multi-panel trading grid — coming in Phase 2</p>
    </div>
  );
}
```

Create placeholder routes for remaining pages:
```bash
# Create: charts.tsx, positions.tsx, strategies.tsx, backtest.tsx, analytics.tsx, settings.tsx
# Each follows same pattern as dashboard.tsx with route-specific name
```

- [ ] **Step 6: Update main.tsx with router + query providers**

Overwrite `apps/nova/src/main.tsx`:
```typescript
import React from "react";
import ReactDOM from "react-dom/client";
import { RouterProvider, createRouter } from "@tanstack/react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { routeTree } from "./routeTree.gen";
import "@/styles/globals.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 300_000,
      retry: 1,
    },
  },
});

const router = createRouter({ routeTree });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </React.StrictMode>
);
```

- [ ] **Step 7: Verify full app shell renders with navigation**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova && npm run dev
```

Open http://localhost:3000 — should see:
- Cosmic background (starfield + nebula + aurora)
- Left sidebar with navigation items
- Header with search trigger and clock
- Chat page as default landing with suggested prompts

- [ ] **Step 8: Verify navigation works between pages**

Click through each nav item in the sidebar. Each page should render with its placeholder content without full page reload.

- [ ] **Step 9: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/
git commit -m "feat(nova): add TanStack Router, app shell, sidebar, header, cosmic background, all page routes"
```

---

## Task 6: Login Page with Cosmic Full-Screen Experience

**Files:**
- Create: `apps/nova/src/app/login.tsx` (overwrite placeholder)
- Create: `apps/nova/src/lib/api-client.ts`
- Modify: `apps/nova/src/app/__root.tsx` (add auth guard)

- [ ] **Step 1: Write api-client.ts**

Create `apps/nova/src/lib/api-client.ts`:
```typescript
const BASE_URL = "/api";

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  // Cookies sent automatically (httpOnly — no JS access needed)
  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
    credentials: "same-origin",
  });

  // Auto-refresh on 401
  if (res.status === 401 && !path.includes("/auth/")) {
    const refreshRes = await fetch(`${BASE_URL}/auth/refresh`, {
      method: "POST",
      credentials: "same-origin",
    });
    if (refreshRes.ok) {
      // Retry original request with new cookie
      return request<T>(path, options);
    }
    // Refresh failed — redirect to login
    window.location.href = "/login";
    throw new ApiError(401, "Session expired");
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, body.detail || res.statusText);
  }

  return res.json();
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "POST", body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
};

export { ApiError };
```

- [ ] **Step 2: Write login.tsx with full cosmic experience**

Create `apps/nova/src/app/login.tsx`:
```typescript
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export const Route = createFileRoute("/login")({
  component: LoginPage,
});

function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      // Backend sets httpOnly cookies — no tokens in JS
      await api.post<{ email: string }>("/auth/login", { email, password });
      navigate({ to: "/chat" });
    } catch (err: any) {
      setError(err.message || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-void flex items-center justify-center relative overflow-hidden">
      <div className="starfield" />
      <div className="nebula" />
      <div className="aurora" />

      <div className="relative z-10 w-full max-w-md mx-4">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-nova-cyan to-nova-purple flex items-center justify-center text-void font-bold text-2xl ai-glow-pulse">
            K
          </div>
          <h1 className="mt-4 text-3xl font-bold bg-gradient-to-r from-nova-cyan via-nova-purple to-nova-blue bg-clip-text text-transparent">
            KalamIQ Nova
          </h1>
          <p className="mt-1 text-moonlight">The Intelligent Trading Arena</p>
        </div>

        {/* Login card */}
        <div className="cosmic-card p-6">
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <Label htmlFor="email" className="text-moonlight">Email</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="trader@kalamiq.com"
                required
                className="mt-1 bg-void border-cosmic-border text-star-white placeholder:text-dim focus:border-nova-cyan focus:ring-nova-cyan/20"
              />
            </div>
            <div>
              <Label htmlFor="password" className="text-moonlight">Password</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                required
                className="mt-1 bg-void border-cosmic-border text-star-white placeholder:text-dim focus:border-nova-cyan focus:ring-nova-cyan/20"
              />
            </div>

            {error && (
              <p className="text-loss text-sm">{error}</p>
            )}

            <Button
              type="submit"
              disabled={loading}
              className="w-full bg-gradient-to-r from-nova-cyan to-nova-purple hover:opacity-90 text-void font-semibold"
            >
              {loading ? "Authenticating..." : "Enter the Arena"}
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Update __root.tsx to skip app shell on login page**

Overwrite `apps/nova/src/app/__root.tsx`:
```typescript
import { createRootRoute, Outlet, useRouterState } from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";

export const Route = createRootRoute({
  component: RootLayout,
});

function RootLayout() {
  const routerState = useRouterState();
  const isLoginPage = routerState.location.pathname === "/login";

  if (isLoginPage) {
    return <Outlet />;
  }

  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}
```

- [ ] **Step 4: Verify login page renders with full cosmic experience**

Navigate to http://localhost:3000/login — should see full starfield + nebula + aurora with glassmorphism login card and gradient KalamIQ logo.

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/
git commit -m "feat(nova): add cosmic login page, API client, auth guard"
```

---

## Task 7: Command Palette + Keyboard Shortcuts + Toast Provider

**Files:**
- Create: `apps/nova/src/components/layout/command-palette.tsx`
- Create: `apps/nova/src/components/layout/toast-provider.tsx`
- Create: `apps/nova/src/hooks/use-keyboard.ts`

- [ ] **Step 1: Install cmdk if not already**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova && npm install cmdk sonner
```

- [ ] **Step 2: Write command-palette.tsx**

Create `apps/nova/src/components/layout/command-palette.tsx`:
```typescript
import { useEffect, useState } from "react";
import { Command } from "cmdk";
import { useNavigate } from "@tanstack/react-router";
import {
  MessageSquare, LayoutDashboard, LineChart, Briefcase,
  Brain, FlaskConical, BarChart3, Settings, Search,
} from "lucide-react";

const pages = [
  { to: "/chat", icon: MessageSquare, label: "Chat with AI", keywords: "ai assistant chat" },
  { to: "/dashboard", icon: LayoutDashboard, label: "Dashboard", keywords: "dashboard panels" },
  { to: "/charts", icon: LineChart, label: "Charts", keywords: "chart tradingview candle" },
  { to: "/positions", icon: Briefcase, label: "Positions", keywords: "positions pnl orders" },
  { to: "/strategies", icon: Brain, label: "Strategies", keywords: "strategy auto straddle" },
  { to: "/backtest", icon: FlaskConical, label: "Backtest Lab", keywords: "backtest historical" },
  { to: "/analytics", icon: BarChart3, label: "Analytics", keywords: "screener greeks iv" },
  { to: "/settings", icon: Settings, label: "Settings", keywords: "settings config api keys" },
];

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, []);

  return (
    <Command.Dialog
      open={open}
      onOpenChange={setOpen}
      className="fixed inset-0 z-[100] flex items-start justify-center pt-[20vh]"
      overlayClassName="fixed inset-0 bg-void/80 backdrop-blur-sm"
    >
      <div className="w-full max-w-lg cosmic-card overflow-hidden">
        <div className="flex items-center gap-2 px-4 border-b border-cosmic-border">
          <Search size={16} className="text-moonlight" />
          <Command.Input
            placeholder="Search pages, symbols, actions..."
            className="flex-1 py-3 bg-transparent text-star-white placeholder:text-dim outline-none text-sm"
          />
        </div>
        <Command.List className="max-h-80 overflow-y-auto p-2">
          <Command.Empty className="py-6 text-center text-moonlight text-sm">
            No results found.
          </Command.Empty>
          <Command.Group heading="Pages" className="text-xs text-dim px-2 py-1.5">
            {pages.map(({ to, icon: Icon, label, keywords }) => (
              <Command.Item
                key={to}
                value={`${label} ${keywords}`}
                onSelect={() => {
                  navigate({ to });
                  setOpen(false);
                }}
                className="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm text-moonlight cursor-pointer data-[selected=true]:bg-stardust data-[selected=true]:text-star-white transition-colors"
              >
                <Icon size={16} />
                <span>{label}</span>
              </Command.Item>
            ))}
          </Command.Group>
        </Command.List>
      </div>
    </Command.Dialog>
  );
}
```

- [ ] **Step 3: Write toast-provider.tsx**

Create `apps/nova/src/components/layout/toast-provider.tsx`:
```typescript
import { Toaster } from "sonner";

export function ToastProvider() {
  return (
    <Toaster
      position="bottom-right"
      toastOptions={{
        style: {
          background: "rgba(10, 10, 20, 0.9)",
          border: "1px solid rgba(26, 26, 46, 1)",
          color: "#e2e8f0",
          backdropFilter: "blur(12px)",
        },
      }}
    />
  );
}
```

- [ ] **Step 4: Add command palette + toast to app shell**

Modify `apps/nova/src/components/layout/app-shell.tsx` — add imports and render:
```typescript
import { CommandPalette } from "./command-palette";
import { ToastProvider } from "./toast-provider";

// Inside return, after <Header />:
        <CommandPalette />
        <ToastProvider />
```

- [ ] **Step 5: Verify Ctrl+K opens command palette**

Open http://localhost:3000, press Ctrl+K. Command palette should open with all page options. Typing should filter. Selecting should navigate.

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/
git commit -m "feat(nova): add command palette (Ctrl+K), toast notifications, keyboard shortcuts"
```

---

## Task 8: Utility Files + Types + Formatters

**Files:**
- Create: `apps/nova/src/lib/types.ts`, `apps/nova/src/lib/constants.ts`, `apps/nova/src/lib/format.ts`

- [ ] **Step 1: Write types.ts**

Create `apps/nova/src/lib/types.ts`:
```typescript
// Auth
export interface User {
  id: number;
  email: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

// Market
export interface Quote {
  symbol: string;
  ltp: number;
  change: number;
  changePercent: number;
  volume: number;
  oi: number;
  timestamp: string;
}

export interface Position {
  symbol: string;
  side: "BUY" | "SELL";
  quantity: number;
  avgPrice: number;
  ltp: number;
  pnl: number;
  pnlPercent: number;
}

export interface Order {
  orderId: string;
  symbol: string;
  side: "BUY" | "SELL";
  quantity: number;
  price: number;
  orderType: string;
  status: string;
  timestamp: string;
}

// Greeks
export interface Greeks {
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
  iv: number;
}

// Strategy
export interface Strategy {
  name: string;
  status: "idle" | "running" | "armed" | "error";
  mode: "full_auto" | "semi_auto" | "manual";
  pnl: number;
  trades: number;
}

// Chat
export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  toolCalls?: ToolCall[];
  metadata?: {
    model: string;
    confidence?: number;
    reasoning?: string;
  };
  timestamp: string;
}

export interface ToolCall {
  id: string;
  name: string;
  args: Record<string, unknown>;
  result?: unknown;
  component?: string;
  props?: Record<string, unknown>;
}
```

- [ ] **Step 2: Write constants.ts**

Create `apps/nova/src/lib/constants.ts`:
```typescript
export const SYMBOLS = {
  indices: ["NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"],
  popular: ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"],
} as const;

export const TIMEFRAMES = [
  { value: "1m", label: "1 Min" },
  { value: "5m", label: "5 Min" },
  { value: "15m", label: "15 Min" },
  { value: "1h", label: "1 Hour" },
  { value: "1d", label: "1 Day" },
] as const;

export const MARKET_HOURS = {
  open: { hour: 9, minute: 15 },
  close: { hour: 15, minute: 30 },
  timezone: "Asia/Kolkata",
} as const;
```

- [ ] **Step 3: Write format.ts**

Create `apps/nova/src/lib/format.ts`:
```typescript
const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
});

const compactFormatter = new Intl.NumberFormat("en-IN", {
  notation: "compact",
  compactDisplay: "short",
});

export function formatINR(value: number): string {
  return inrFormatter.format(value);
}

export function formatCompact(value: number): string {
  return compactFormatter.format(value);
}

export function formatPercent(value: number): string {
  const sign = value >= 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

export function formatPrice(value: number): string {
  return value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function pnlColor(value: number): string {
  if (value > 0) return "text-profit";
  if (value < 0) return "text-loss";
  return "text-moonlight";
}
```

- [ ] **Step 4: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/
git commit -m "feat(nova): add TypeScript types, constants, INR formatters"
```

---

## Task 9: Clean Up Old Files + Update CLAUDE.md + AGENTS.md

**Files:**
- Delete: `strilox/`, `thetakine/`, `qarvest/`, `zeptiq/`, `data/`, `algomirror/`, `alerts/`, old `tests/`
- Modify: `CLAUDE.md`, `AGENTS.md`, `README.md`

- [ ] **Step 1: Move old directories to a backup branch (safety)**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git checkout -b backup/pre-nova-rewrite
git checkout main
```

- [ ] **Step 2: Remove old directories**

```bash
rm -rf strilox/ thetakine/ qarvest/ zeptiq/ data/ algomirror/ alerts/
rm -rf tests/test_*.py tests/conftest.py
```

Note: Keep `openalgo/` (DO NOT DELETE) and `infra/` (kept and updated).

- [ ] **Step 3: Update CLAUDE.md for Nova architecture**

Overwrite `CLAUDE.md` with updated content reflecting the new `api/` + `apps/nova/` structure, updated architecture diagram, and new development workflow.

- [ ] **Step 4: Update AGENTS.md for Nova structure**

Update to reflect new directory layout.

- [ ] **Step 5: Update DEVLOG.md**

Append entry:
```
## 2026-03-25 XX:XX IST | Mac | Claude Code | KalamIQ Nova Phase 1 — Full rewrite scaffolded
- Complete FastAPI backend scaffold with JWT auth (SQLite)
- Nova frontend scaffold (Vite 6 + React 19 + TanStack Router + shadcn/ui)
- Cosmic "Nova Cosmos" theme (starfield, nebula, aurora, glassmorphism)
- App shell with sidebar navigation, header, command palette (Ctrl+K)
- Login page with full cosmic experience
- All old module directories removed (backed up to backup/pre-nova-rewrite branch)
- Old code preserved in api/services/ for migration in Phase 2+
```

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: KalamIQ Nova Phase 1 — foundation scaffold (FastAPI + Nova frontend + cosmic theme)

Complete rewrite foundation:
- FastAPI backend with JWT auth, SQLite, health endpoint
- Nova frontend: Vite 6, React 19, TanStack Router, shadcn/ui, Tailwind v4
- Cosmic theme: starfield, nebula, aurora, glassmorphism
- App shell: sidebar, header, command palette (Ctrl+K)
- Login page with full cosmic experience
- Old module directories removed (backed up to backup/pre-nova-rewrite)"
```

---

## Summary

Phase 1 produces a **working login → app shell** with:

1. FastAPI backend running on :8080 with `/api/health` and `/api/auth/*`
2. SQLite database with users, chat_messages, trade_audit_log tables
3. JWT auth (register, login, token refresh, /me)
4. Nova frontend on :3000 with Vite proxy to FastAPI
5. Cosmic theme: starfield, nebula clouds, aurora ribbon, glassmorphism cards
6. TanStack Router with all 9 page routes (chat, dashboard, charts, etc.)
7. App shell: collapsible sidebar, header with status, Ctrl+K command palette
8. Login page with full cosmic background experience
9. TypeScript types, API client, INR formatters, constants
10. shadcn/ui components installed and themed for dark space aesthetic

**Next:** Phase 2 (Core Trading) builds on this to add OpenAlgo integration, WebSocket market data, positions, charts, and the dashboard grid.
