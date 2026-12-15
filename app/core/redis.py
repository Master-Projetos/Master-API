lazy import redis.asyncio as redis

lazy from app.core.settings import get_settings

redis_client = redis.from_url(get_settings().REDIS_URL, decode_responses=True)
