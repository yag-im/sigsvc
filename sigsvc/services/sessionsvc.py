import json
import logging
import os
import typing as t

from aiohttp import ClientResponse

from sigsvc.biz.errors import (
    SessionNotFoundException,
    SessionSvcException,
)
from sigsvc.services.dto.sessionsvc import (
    CreateSessionRequestDTO,
    CreateSessionResponseDTO,
    GetSessionResponseDTO,
    GetSessionsResponseDTO,
    StartSessionRequestDTO,
    SubmitWebRtcStatsRequestDTO,
)
from sigsvc.services.misc import AsyncHttpClient

SESSIONSVC_URL = os.environ["SESSIONSVC_URL"]

log = logging.getLogger("sigsvc.sessionsvc")


async def _parse_error(res: ClientResponse) -> tuple[t.Optional[int], t.Optional[str]]:
    """Extract `(code, message)` from a sessionsvc error response; body may be non-JSON."""
    body = await res.text()
    try:
        data = json.loads(body)
    except ValueError:
        return None, body or None
    if not isinstance(data, dict):
        return None, body
    code = data.get("code")
    message = data.get("message")
    return (
        code if isinstance(code, int) else None,
        message if isinstance(message, str) else body,
    )


async def _raise_for_status(res: ClientResponse) -> None:
    if res.status != 200:
        _, message = await _parse_error(res)
        raise SessionSvcException(message)


async def create_session(req: CreateSessionRequestDTO) -> CreateSessionResponseDTO:
    async with AsyncHttpClient(read_timeout=55) as client:
        try:
            async with client.post(
                url=f"{SESSIONSVC_URL}/sessions/create",
                json=req.model_dump(mode="json"),
            ) as res:
                await _raise_for_status(res)
                return CreateSessionResponseDTO.model_validate(await res.json())
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def start_session(session_id: str, req: StartSessionRequestDTO) -> None:
    async with AsyncHttpClient() as client:
        try:
            async with client.post(
                url=f"{SESSIONSVC_URL}/sessions/{session_id}/start",
                json=req.model_dump(mode="json"),
            ) as res:
                await _raise_for_status(res)
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def pause_session(session_id: str) -> None:
    async with AsyncHttpClient() as client:
        try:
            async with client.post(
                url=f"{SESSIONSVC_URL}/sessions/{session_id}/pause",
            ) as res:
                await _raise_for_status(res)
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def close_session(session_id: str) -> None:
    async with AsyncHttpClient() as client:
        try:
            async with client.post(
                url=f"{SESSIONSVC_URL}/sessions/{session_id}/close",
            ) as res:
                await _raise_for_status(res)
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def get_session(session_id: str) -> GetSessionResponseDTO:
    async with AsyncHttpClient() as client:
        try:
            async with client.get(
                url=f"{SESSIONSVC_URL}/sessions/{session_id}",
            ) as res:
                if res.status != 200:
                    code, message = await _parse_error(res)
                    if res.status == 409 and code == 1404:
                        raise SessionNotFoundException()
                    raise SessionSvcException(message)
                return GetSessionResponseDTO.model_validate(await res.json())
        except SessionSvcException as e:
            raise e
        except SessionNotFoundException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def get_user_sessions(user_id: int) -> GetSessionsResponseDTO:
    async with AsyncHttpClient() as client:
        try:
            async with client.get(
                url=f"{SESSIONSVC_URL}/users/{user_id}/sessions",
            ) as res:
                await _raise_for_status(res)
                return GetSessionsResponseDTO.model_validate(await res.json())
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def get_consumer_sessions(consumer_id: str) -> GetSessionsResponseDTO:
    async with AsyncHttpClient() as client:
        try:
            async with client.get(
                url=f"{SESSIONSVC_URL}/consumers/{consumer_id}/sessions",
            ) as res:
                await _raise_for_status(res)
                return GetSessionsResponseDTO.model_validate(await res.json())
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def get_producer_sessions(producer_id: str) -> GetSessionsResponseDTO:
    async with AsyncHttpClient() as client:
        try:
            async with client.get(
                url=f"{SESSIONSVC_URL}/producers/{producer_id}/sessions",
            ) as res:
                await _raise_for_status(res)
                return GetSessionsResponseDTO.model_validate(await res.json())
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e


async def submit_webrtc_stats(session_id: str, req: SubmitWebRtcStatsRequestDTO) -> None:
    async with AsyncHttpClient() as client:
        try:
            async with client.post(
                url=f"{SESSIONSVC_URL}/sessions/{session_id}/stats",
                json=req.model_dump(mode="json"),
            ) as res:
                await _raise_for_status(res)
        except SessionSvcException as e:
            raise e
        except Exception as e:
            log.exception(e)
            raise SessionSvcException from e
