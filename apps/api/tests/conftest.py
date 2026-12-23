import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db import engine
from app.main import app
from app.seed import run_seed


@pytest_asyncio.fixture(scope="session", autouse=True)
async def seed_database():
    """Ensure the mock collectibles catalog is seeded once before running integration tests."""
    await run_seed()
    yield
    # Dispose pooled asyncpg connections cleanly when the test session finishes
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    """Provide an in-process async HTTP client bound directly to the FastAPI ASGI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client