"""Same-origin browser mutations, bounded bodies, no-store responses and fixed-window request limits."""

import hashlib
import time
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as lite_insert
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from .database import engine
from .schema_v1 import limits
from .accounts import origin


def allow(client, group, maximum):
    bucket = int(time.time()) // 60
    key = hashlib.sha256((group + "|" + client).encode()).hexdigest()
    with engine().begin() as db:
        make = pg_insert if db.dialect.name == "postgresql" else lite_insert
        stmt = make(limits).values(key=key, bucket=bucket, count=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=["key"],
            set_={
                "bucket": bucket,
                "count": case((limits.c.bucket == bucket, limits.c.count + 1), else_=1),
            },
        ).returning(limits.c.count)
        count = db.scalar(stmt)
        if count == 1:
            db.execute(delete(limits).where(limits.c.bucket < bucket - 1440))
        return count <= maximum


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        path = scope["path"]
        headers = dict(scope["headers"])
        normal = path.startswith("/api/v1/")

        async def reject(code, message):
            await JSONResponse({"detail": message}, status_code=code)(
                scope, receive, send
            )

        write = scope["method"] not in ("GET", "HEAD", "OPTIONS")
        webhook = path == "/api/v1/integrations/flywire/webhook"
        if (
            normal
            and write
            and not webhook
            and (
                headers.get(b"x-feeroute") != b"workspace"
                or headers.get(b"origin", origin().encode()).decode() != origin()
            )
        ):
            return await reject(403, "Use the same-origin FeeRoute application.")
        if normal:
            group = "auth" if "/auth/" in path else "workspace"
            if not await run_in_threadpool(
                allow,
                (scope.get("client") or ("local",))[0],
                group,
                40 if group == "auth" else 300,
            ):
                return await reject(429, "Too many requests. Wait one minute.")
        bound = (
            5 * 1024 * 1024
            if "/documents" in path
            else 2 * 1024 * 1024
            if path == "/api/pdf"
            else 160000
        )
        if write:
            data = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(data) + len(chunk) > bound:
                    return await reject(413, "Request exceeds the upload limit.")
                data.extend(chunk)
                if not message.get("more_body"):
                    break
            original_receive = receive
            delivered = False

            async def buffered():
                nonlocal delivered
                if delivered:
                    return await original_receive()
                delivered = True
                return {"type": "http.request", "body": bytes(data), "more_body": False}

            receive = buffered

        async def secure(message):
            if message["type"] == "http.response.start":
                message["headers"] += [
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                ]
            await send(message)

        await self.app(scope, receive, secure)
