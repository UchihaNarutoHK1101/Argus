"""Upload limit per IP for the public deployment (HA-34). Off by default."""

import time

from arq import ArqRedis
from fastapi import HTTPException, Request

from hireagent.config import settings

WINDOW_S = 3600


def client_ip(request: Request) -> str:
    """The caller's address, seen through `TRUSTED_PROXIES` reverse proxies.

    Each proxy appends the address it saw to X-Forwarded-For, so only the last N entries are
    trustworthy: whatever is to the left was written by the caller.
    """
    hops = settings.trusted_proxies
    forwarded = [
        part.strip()
        for header in request.headers.getlist("x-forwarded-for")
        for part in header.split(",")
        if part.strip()
    ]
    if hops > 0 and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


async def limit_uploads(redis: ArqRedis, request: Request, files: int) -> None:
    """Count `files` against the caller's hourly allowance; 429 when it is used up."""
    limit = settings.upload_max_files_per_hour
    if limit <= 0:
        return
    now = int(time.time())
    key = f"upload-limit:{client_ip(request)}:{now // WINDOW_S}"
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incrby(key, files)
        pipe.expire(key, WINDOW_S)
        used = (await pipe.execute())[0]
    if used > limit:
        await redis.decrby(key, files)  # a refused batch does not use up the allowance
        wait = WINDOW_S - now % WINDOW_S
        raise HTTPException(
            429,
            f"Mỗi giờ chỉ tải lên được {limit} CV. Thử lại sau {wait // 60 + 1} phút.",
            headers={"Retry-After": str(wait)},
        )
