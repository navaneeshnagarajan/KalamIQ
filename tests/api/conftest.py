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


@pytest.fixture
async def authed_client(app):
    """Client with a pre-registered + logged-in user (auth cookies set)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        # Register
        await c.post("/api/auth/register", json={
            "email": "trader@kalamiq.com",
            "password": "TestPass123!",
        })
        # Login (sets cookies)
        login_resp = await c.post("/api/auth/login", json={
            "email": "trader@kalamiq.com",
            "password": "TestPass123!",
        })
        # Transfer cookies for subsequent requests
        c.cookies = login_resp.cookies
        yield c
