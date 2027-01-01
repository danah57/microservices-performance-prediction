"""Apply new SQL migrations, in order, before the services start."""

import asyncio
from pathlib import Path

import asyncpg

from examples.demo_shop.database import connection_settings

MIGRATIONS = Path(__file__).parent / "migrations"
LOCK_ID = 72_1001  # Any fixed number; stops two runs from migrating at the same time.


async def migrate(connection: asyncpg.Connection, directory: Path = MIGRATIONS) -> list[str]:
    """Apply each file not yet recorded, and return the names of those applied."""
    applied = []
    async with connection.transaction():
        await connection.execute("SELECT pg_advisory_xact_lock($1)", LOCK_ID)
        await connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        rows = await connection.fetch("SELECT name FROM schema_migrations")
        done = {row["name"] for row in rows}
        for path in sorted(directory.glob("*.sql")):
            if path.name not in done:
                await connection.execute(path.read_text(encoding="utf-8"))
                await connection.execute(
                    "INSERT INTO schema_migrations (name) VALUES ($1)", path.name
                )
                applied.append(path.name)
    return applied


async def main() -> None:
    connection = await asyncpg.connect(**connection_settings())
    try:
        applied = await migrate(connection)
    finally:
        await connection.close()
    print(f"Applied migrations: {', '.join(applied) or 'none needed'}")


if __name__ == "__main__":
    asyncio.run(main())
