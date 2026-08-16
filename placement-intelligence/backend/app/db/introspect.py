"""
Utility: print the real tables and columns in your placement_agent DB so you can
fill in app/db/schema_map.py accurately.

    python -m app.db.introspect
"""
from __future__ import annotations
import asyncio
from sqlalchemy import text
from app.db.session import get_session
from app.core.config import get_settings


async def main() -> None:
    s = get_settings()
    async for session in get_session():
        rows = (await session.execute(text(
            """
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = :schema
            ORDER BY table_name, ordinal_position
            """
        ), {"schema": s.database_schema})).all()
        current = None
        for table, col, dtype in rows:
            if table != current:
                print(f"\n# table: {table}")
                current = table
            print(f"    {col:<28} {dtype}")
        break


if __name__ == "__main__":
    asyncio.run(main())
