import json
import logging
import typing as t

import httpx2

from sigsvc.biz.errors import (
    SessionNotFoundException,
    SessionsQuotaLimitExceededException,
    YagSvcException,
)
from sigsvc.services.clients.yagsvc.yagsvc_client import Client
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import close_session as _close_session
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import create_session as _create_session
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import (
    get_consumer_sessions as _get_consumer_sessions,
)
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import (
    get_producer_sessions as _get_producer_sessions,
)
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import get_session as _get_session
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import get_user_sessions as _get_user_sessions
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import pause_session as _pause_session
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import start_session as _start_session
from sigsvc.services.clients.yagsvc.yagsvc_client.api.session import submit_stats as _submit_stats
from sigsvc.services.clients.yagsvc.yagsvc_client.models import (
    CreateSessionRequestDTO,
    CreateSessionResponseDTO,
    GetSessionResponseDTO,
    GetSessionsResponseDTO,
    StartSessionRequestDTO,
    SubmitWebRtcStatsRequestDTO,
)
from sigsvc.services.clients.yagsvc.yagsvc_client.types import Response
from sigsvc.settings import settings

_TIMEOUT = httpx2.Timeout(10, connect=3)
# creating a session may involve spinning up a container
_CREATE_SESSION_TIMEOUT = httpx2.Timeout(55, connect=3)

# RFC 9457 problem `type`s that sigsvc maps onto dedicated exceptions; any other problem becomes YagSvcException
_PROBLEM_EXCEPTIONS: dict[str, type[YagSvcException]] = {
    "session-not-found": SessionNotFoundException,
    "sessions-quota-exceeded": SessionsQuotaLimitExceededException,
}

log = logging.getLogger("sigsvc.yagsvc")


def _problem_exception(status: int, content: bytes) -> YagSvcException:
    """Build an exception from a yagsvc error response: an RFC 9457 problem document, or any body from a proxy."""
    body = content.decode(errors="replace").strip()
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return YagSvcException(body or None, status=status)
    problem_type = data.get("type") if isinstance(data.get("type"), str) else None
    message = next((v for v in (data.get("detail"), data.get("title")) if isinstance(v, str) and v), body)
    exc_cls = _PROBLEM_EXCEPTIONS.get(problem_type or "", YagSvcException)
    return exc_cls(message, problem_type=problem_type, status=status)


async def _raise_for_problem(response: httpx2.Response) -> None:
    """httpx response hook: turns non-2xx responses into exceptions before the generated client parses them.

    The generated parsers assume every documented error body is JSON and resolve `oneOf` problems by trial and
    error, so errors are classified here from the raw body instead.
    """
    if response.is_success:
        return
    await response.aread()
    exc = _problem_exception(response.status_code, response.content)
    log.log(
        logging.ERROR if response.is_server_error else logging.WARNING,
        "yagsvc %s %s failed: status=%s, type=%s, request_id=%s, body=%s",
        response.request.method,
        response.request.url.path,
        response.status_code,
        exc.problem_type,
        response.headers.get("x-request-id"),
        response.content.decode(errors="replace"),
    )
    raise exc


def _client(timeout: httpx2.Timeout = _TIMEOUT, transport: t.Optional[httpx2.AsyncBaseTransport] = None) -> Client:
    httpx_args: dict[str, t.Any] = {"event_hooks": {"response": [_raise_for_problem]}}
    if transport is not None:
        httpx_args["transport"] = transport
    return Client(base_url=settings.yagsvc_url, timeout=timeout, httpx_args=httpx_args)


async def _call[T](
    call: t.Callable[[Client], t.Awaitable[Response[T]]], timeout: httpx2.Timeout = _TIMEOUT
) -> Response[T]:
    """Run a generated-client call; transport/parsing failures become YagSvcException."""
    try:
        async with _client(timeout) as client:
            return await call(client)
    except YagSvcException:
        raise
    except Exception as e:
        log.exception(e)
        raise YagSvcException from e


def _parsed[T](resp: Response[t.Any], cls: type[T]) -> T:
    if not isinstance(resp.parsed, cls):
        raise YagSvcException(
            f"unexpected yagsvc response ({resp.status_code}): {resp.content.decode(errors='replace')}",
            status=resp.status_code,
        )
    return resp.parsed


async def create_session(req: CreateSessionRequestDTO) -> CreateSessionResponseDTO:
    resp = await _call(lambda c: _create_session.asyncio_detailed(client=c, body=req), _CREATE_SESSION_TIMEOUT)
    return _parsed(resp, CreateSessionResponseDTO)


async def start_session(session_id: str, req: StartSessionRequestDTO) -> None:
    await _call(lambda c: _start_session.asyncio_detailed(session_id, client=c, body=req))


async def pause_session(session_id: str) -> None:
    await _call(lambda c: _pause_session.asyncio_detailed(session_id, client=c))


async def close_session(session_id: str) -> None:
    await _call(lambda c: _close_session.asyncio_detailed(session_id, client=c))


async def get_session(session_id: str) -> GetSessionResponseDTO:
    resp = await _call(lambda c: _get_session.asyncio_detailed(session_id, client=c))
    return _parsed(resp, GetSessionResponseDTO)


async def get_user_sessions(user_id: int) -> GetSessionsResponseDTO:
    resp = await _call(lambda c: _get_user_sessions.asyncio_detailed(user_id, client=c))
    return _parsed(resp, GetSessionsResponseDTO)


async def get_consumer_sessions(consumer_id: str) -> GetSessionsResponseDTO:
    resp = await _call(lambda c: _get_consumer_sessions.asyncio_detailed(consumer_id, client=c))
    return _parsed(resp, GetSessionsResponseDTO)


async def get_producer_sessions(producer_id: str) -> GetSessionsResponseDTO:
    resp = await _call(lambda c: _get_producer_sessions.asyncio_detailed(producer_id, client=c))
    return _parsed(resp, GetSessionsResponseDTO)


async def submit_webrtc_stats(session_id: str, req: SubmitWebRtcStatsRequestDTO) -> None:
    await _call(lambda c: _submit_stats.asyncio_detailed(session_id, client=c, body=req))
