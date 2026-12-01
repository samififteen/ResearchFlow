"""``python -m app.db`` creates tables (dev shortcut, mirrors Alembic migrations)."""

from __future__ import annotations

import asyncio

from app.db.session import init_db

if __name__ == "__main__":
    asyncio.run(init_db())
    print("Database schema created.")
