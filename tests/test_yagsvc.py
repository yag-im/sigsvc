import json

import httpx2
import pytest

from sigsvc.biz.dto import ErrorResponseDTO, Session, SessionStatus
from sigsvc.biz.errors import (
    SessionNotFoundException,
    SessionsQuotaLimitExceededException,
    YagSvcException,
)
from sigsvc.services import yagsvc
from sigsvc.services.clients.yagsvc.yagsvc_client.models import (
    CreateSessionRequestDTO,
    CreateSessionWsConn,
)

SESSION = {
    "id": "s1",
    "app_release_uuid": "a1",
    "container": {"id": "c1", "node_id": "n1", "region": "US_EAST_1", "cpuset_cpus": [2, 3]},
    "updated": "2026-11-08T01:00:00",
    "user_id": 7,
    "ws_conn": {"id": "w1", "consumer_id": "cons", "producer_id": None},
    "status": "paused",
}


def _mock_transport(monkeypatch, handler) -> None:
    transport = httpx2.MockTransport(handler)
    client = yagsvc._client
    monkeypatch.setattr(yagsvc, "_client", lambda timeout=yagsvc._TIMEOUT: client(timeout, transport=transport))


def _mock(monkeypatch, status: int, body: str | dict, requests: list | None = None) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if requests is not None:
            requests.append(request)
        if isinstance(body, dict):
            content_type = "application/json" if status < 400 else "application/problem+json"
            return httpx2.Response(status, content=json.dumps(body), headers={"content-type": content_type})
        return httpx2.Response(status, text=body)

    _mock_transport(monkeypatch, handler)


@pytest.mark.asyncio
async def test_get_session_parses_into_ws_session(monkeypatch):
    requests: list[httpx2.Request] = []
    _mock(monkeypatch, 200, {"session": SESSION}, requests)
    res = await yagsvc.get_session("s1")
    assert requests[0].method == "GET"
    assert requests[0].url.path == "/sessions/s1"
    session = Session.from_sessiondc(res.session)
    assert session.status == SessionStatus.PAUSED
    assert session.container is not None
    assert session.container.region == "US_EAST_1"
    assert session.container.cpuset_cpus == {2, 3}
    assert session.ws_conn.producer_id is None
    assert json.loads(session.model_dump_json())["container"]["region"] == "US_EAST_1"


@pytest.mark.asyncio
async def test_get_session_not_found(monkeypatch):
    _mock(
        monkeypatch,
        404,
        {
            "type": "session-not-found",
            "title": "Session not found",
            "status": 404,
            "detail": "Session not found: s1",
            "instance": "/sessions/s1",
            "session_id": "s1",
        },
    )
    with pytest.raises(SessionNotFoundException) as exc:
        await yagsvc.get_session("s1")
    assert exc.value.code == 1404
    assert exc.value.message == "Session not found: s1"


@pytest.mark.asyncio
async def test_create_session_quota_exceeded(monkeypatch):
    _mock(
        monkeypatch,
        429,
        {"type": "sessions-quota-exceeded", "title": "Sessions quota limit exceeded", "status": 429, "user_id": 7},
    )
    req = CreateSessionRequestDTO(
        app_release_uuid="a1", user_id=7, ws_conn=CreateSessionWsConn(id="w1", consumer_id="c")
    )
    with pytest.raises(SessionsQuotaLimitExceededException) as exc:
        await yagsvc.create_session(req)
    assert exc.value.code == 1429
    assert exc.value.message == "Sessions quota limit exceeded"


@pytest.mark.asyncio
async def test_unmapped_problem_detail_is_reported(monkeypatch):
    # 404 with a `oneOf` schema: the problem type, not the generated parser, decides what was not found
    _mock(
        monkeypatch,
        404,
        {"type": "node-not-found", "title": "Node not found", "status": 404, "detail": "no node n1", "node_id": "n1"},
    )
    with pytest.raises(YagSvcException) as exc:
        await yagsvc.pause_session("s1")
    assert type(exc.value) is YagSvcException
    assert (exc.value.problem_type, exc.value.status) == ("node-not-found", 404)
    res = json.loads(ErrorResponseDTO(code=exc.value.code, message=exc.value.message).model_dump_json())
    assert res == {"type": "error", "code": 1409, "message": "no node n1"}


@pytest.mark.asyncio
async def test_non_json_error_uses_body(monkeypatch):
    _mock(monkeypatch, 502, "Bad Gateway")
    with pytest.raises(YagSvcException) as exc:
        await yagsvc.pause_session("s1")
    assert exc.value.message == "Bad Gateway"
    assert exc.value.status == 502


@pytest.mark.asyncio
async def test_transport_error_becomes_yagsvc_exception(monkeypatch):
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    _mock_transport(monkeypatch, handler)
    with pytest.raises(YagSvcException) as exc:
        await yagsvc.get_user_sessions(7)
    assert exc.value.message == "yagsvc error"
