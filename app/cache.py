import json
from redis.asyncio import Redis
from .config import settings
from typing import Optional
from .metrics import track_cache_operation, cache_operations_total

redis: Optional[Redis] = None


async def init_redis():
    global redis
    redis = Redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)


async def close_redis():
    global redis
    if redis:
        await redis.close()


async def cache_get(key: str) -> Optional[dict]:
    if not redis:
        return None
    
    with track_cache_operation('get'):
        data = await redis.get(key)
    
    if not data:
        cache_operations_total.labels(operation='get', result='miss').inc()
        return None
    
    cache_operations_total.labels(operation='get', result='hit').inc()
    return json.loads(data)


async def cache_set(key: str, value: dict, ttl: Optional[int] = None):
    if not redis:
        return
    
    data = json.dumps(value, default=str)
    with track_cache_operation('set'):
        if ttl:
            await redis.set(key, data, ex=ttl)
        else:
            await redis.set(key, data)
    
    cache_operations_total.labels(operation='set', result='success').inc()


async def cache_delete(key: str):
    if not redis:
        return
    
    with track_cache_operation('delete'):
        await redis.delete(key)
    
    cache_operations_total.labels(operation='delete', result='success').inc()
