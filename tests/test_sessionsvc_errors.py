import json
import os

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

os.environ.setdefault("SESSIONSVC_URL", "http://unused")

from sigsvc.biz.dto import ErrorResponseDTO  # noqa: E402
from sigsvc.biz.errors import SessionNotFoundException, SessionSvcException  # noqa: E402
from sigsvc.services import sessionsvc  # noqa: E402


async def _serve(monkeypatch, status: int, body: str, content_type: str = "application/json") -> TestServer:
    async def handle(_: web.Request) -> web.Response:
        return web.Response(status=status, text=body, content_type=content_type)

    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", handle)
    server = TestServer(app)
    await server.start_server()
    monkeypatch.setattr(sessionsvc, "SESSIONSVC_URL", str(server.make_url("")).rstrip("/"))
    return server


@pytest.mark.asyncio
async def test_upstream_json_error_message_is_extracted(monkeypatch):
    server = await _serve(monkeypatch, 409, json.dumps({"code": 1409, "message": "no capacity in the cluster"}))
    try:
        with pytest.raises(SessionSvcException) as exc:
            await sessionsvc.close_session("s1")
    finally:
        await server.close()
    assert exc.value.message == "no capacity in the cluster"
    res = json.loads(ErrorResponseDTO(code=exc.value.code, message=exc.value.message).model_dump_json())
    assert res["code"] == 1409
    assert res["message"] == "no capacity in the cluster"


@pytest.mark.asyncio
async def test_upstream_non_json_error_uses_body(monkeypatch):
    server = await _serve(monkeypatch, 502, "Bad Gateway", content_type="text/plain")
    try:
        with pytest.raises(SessionSvcException) as exc:
            await sessionsvc.pause_session("s1")
    finally:
        await server.close()
    assert exc.value.message == "Bad Gateway"


@pytest.mark.asyncio
async def test_get_session_not_found(monkeypatch):
    server = await _serve(monkeypatch, 409, json.dumps({"code": 1404, "message": "not found"}))
    try:
        with pytest.raises(SessionNotFoundException):
            await sessionsvc.get_session("s1")
    finally:
        await server.close()
