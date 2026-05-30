import json
import hashlib
import logging
from typing import Optional, Any

import redis.asyncio as aioredis

from ..config import settings

logger = logging.getLogger(__name__)

_redis: Optional[aioredis.Redis] = None


async def get_redis() -> Optional[aioredis.Redis]:
    """获取 Redis 客户端（懒初始化）。"""
    global _redis
    if not settings.REDIS_ENABLED:
        return None
    if _redis is None:
        try:
            _redis = aioredis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD or None,
                db=settings.REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=2,
            )
            await _redis.ping()
            logger.info("Redis 连接成功")
        except Exception as e:
            logger.warning(f"Redis 连接失败，缓存功能禁用: {e}")
            settings.REDIS_ENABLED = False
            return None
    return _redis


async def close_redis():
    """关闭 Redis 连接。"""
    global _redis
    if _redis:
        await _redis.close()
        _redis = None


def _make_key(prefix: str, content: str) -> str:
    """生成缓存键（基于内容哈希）。"""
    h = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    return f"resume:{prefix}:{h}"


async def get_cache(prefix: str, content: str) -> Optional[dict[str, Any]]:
    """获取缓存。"""
    r = await get_redis()
    if not r:
        return None
    key = _make_key(prefix, content)
    try:
        data = await r.get(key)
        if data:
            logger.info(f"缓存命中: {key}")
            return json.loads(data)
    except Exception as e:
        logger.warning(f"缓存读取失败: {e}")
    return None


async def set_cache(prefix: str, content: str, data: dict[str, Any]):
    """写入缓存。"""
    r = await get_redis()
    if not r:
        return
    key = _make_key(prefix, content)
    try:
        await r.setex(key, settings.REDIS_TTL, json.dumps(data, ensure_ascii=False))
        logger.info(f"缓存写入: {key}")
    except Exception as e:
        logger.warning(f"缓存写入失败: {e}")
