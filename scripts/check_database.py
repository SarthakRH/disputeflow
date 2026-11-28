"""Check the configured database without printing credentials."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from backend.db.session import engine


async def main():
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        print("DATABASE_CONNECTION_OK")
        return 0
    except Exception as exc:
        print("DATABASE_CONNECTION_FAILED: " + type(exc).__name__)
        original = getattr(exc, "orig", None)
        if original is not None:
            print("DRIVER_ERROR=" + type(original).__name__)
            print("SQLSTATE=" + str(getattr(original, "sqlstate", None)))
            print("DUPLICATE_STATEMENT=" + str("DuplicatePreparedStatement" in str(original)))
            print("MISSING_TABLE=" + str("UndefinedTable" in str(original)))
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
