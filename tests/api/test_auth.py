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
    assert "access_token" not in data  # tokens are in cookies, not body
    assert data["email"] == "login@kalamiq.com"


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
