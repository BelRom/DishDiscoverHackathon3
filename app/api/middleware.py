import logging
import time
from fastapi import Request

latency_log = logging.getLogger("latency")

async def process_time_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-ms"] = f"{ms:.2f}"
    latency_log.info("latency %.2f ms %s", ms, request.url.path)
    return response
