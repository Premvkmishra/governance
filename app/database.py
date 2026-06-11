import asyncpg
from supabase import create_client, Client
from app.config import settings
import logging
from typing import Optional

logger = logging.getLogger("sentinelai.database")

# Supabase Client
supabase_client: Optional[Client] = None

try:
    if settings.SUPABASE_URL and settings.SUPABASE_KEY and "your_supabase_anon_key_here" not in settings.SUPABASE_KEY:
        supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
        logger.info("Supabase Python SDK client initialized successfully.")
    else:
        logger.warning("Supabase API credentials are placeholders or not configured. Supabase SDK operations will fall back to direct DB queries.")
except Exception as e:
    logger.warning(f"Failed to initialize Supabase Python SDK client: {e}")

# Postgres asyncpg pool
_pool = None

async def init_db_pool():
    global _pool
    if _pool is None:
        try:
            _pool = await asyncpg.create_pool(
                user=settings.DB_USER,
                password=settings.DB_PASSWORD,
                host=settings.DB_HOST,
                port=settings.DB_PORT,
                database=settings.DB_NAME,
                min_size=2,
                max_size=10
            )
            logger.info("PostgreSQL connection pool initialized successfully.")
        except Exception as e:
            logger.critical(f"Failed to initialize PostgreSQL connection pool: {e}")
            raise e

async def close_db_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        logger.info("PostgreSQL connection pool closed.")

async def get_db():
    if _pool is None:
        raise RuntimeError("Database connection pool is not initialized.")
    async with _pool.acquire() as connection:
        yield connection
