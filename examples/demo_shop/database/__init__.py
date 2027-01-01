"""PostgreSQL access shared by the Catalog and Checkout services."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg
from fastapi import HTTPException, Request

TIMEOUT_SECONDS = float(os.getenv("DATABASE_TIMEOUT_SECONDS", "2.0"))


def connection_settings() -> dict[str, object]:
    return {
        "host": os.getenv("DATABASE_HOST", "localhost"),
        "port": int(os.getenv("DATABASE_PORT", "5432")),
        "database": os.getenv("DATABASE_NAME", "digital_twin"),
        "user": os.getenv("DATABASE_USER", "twin_user"),
        "password": os.getenv("DATABASE_PASSWORD", "change-me-local-only"),
    }


@asynccontextmanager
async def open_pool() -> AsyncIterator[asyncpg.Pool]:
    """Open a pool that connects on first use, so a service can start before its database."""
    pool = await asyncpg.create_pool(
        **connection_settings(),
        min_size=0,
        max_size=int(os.getenv("DATABASE_POOL_SIZE", "10")),
        timeout=TIMEOUT_SECONDS,
        command_timeout=TIMEOUT_SECONDS,
    )
    try:
        yield pool
    finally:
        await pool.close()


async def query(pool: asyncpg.Pool, sql: str, *args: object) -> list[asyncpg.Record]:
    """Run one statement, reporting database problems as HTTP 503."""
    try:
        async with pool.acquire(timeout=TIMEOUT_SECONDS) as connection:
            return await connection.fetch(sql, *args)
    except (asyncpg.PostgresError, asyncpg.InterfaceError, OSError, TimeoutError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "The database is unavailable", "error_type": type(exc).__name__},
        ) from exc


async def check_database(request: Request) -> None:
    """Readiness check: fails with HTTP 503 if the database cannot answer."""
    await query(request.app.state.pool, "SELECT 1")
