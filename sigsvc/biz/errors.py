import typing as t

ERROR_REQUEST_VALIDATION = (1400, "request validation error")
ERROR_SESSIONS_QUOTA_LIMIT_EXCEEDED = (1429, "sessions quota limit exceeded for user")
ERROR_SESSION_NOT_FOUND = (1404, "session not found")
ERROR_SIGSVC_OP = (1409, "sigsvc operational error")
ERROR_UNKNOWN_PEER = (1404, "unknown peer")
ERROR_YAGSVC = (1409, "yagsvc error")


class BizException(Exception):
    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class SigsvcOpException(BizException):
    def __init__(self, message: t.Optional[str]) -> None:
        code = ERROR_SIGSVC_OP[0]
        message = message or ERROR_SIGSVC_OP[1]
        super().__init__(code, message)


class UnknownPeerException(BizException):
    def __init__(self, message: t.Optional[str] = None) -> None:
        code = ERROR_UNKNOWN_PEER[0]
        message = message or ERROR_UNKNOWN_PEER[1]
        super().__init__(code, message)


class RequestValidationException(BizException):
    def __init__(self, message: t.Optional[str] = None) -> None:
        code = ERROR_REQUEST_VALIDATION[0]
        message = message or ERROR_REQUEST_VALIDATION[1]
        super().__init__(code, message)


class YagSvcException(BizException):
    """A yagsvc call failed; `problem_type` and `status` come from its RFC 9457 problem document, if any."""

    error: t.ClassVar[tuple[int, str]] = ERROR_YAGSVC

    def __init__(
        self,
        message: t.Optional[str] = None,
        *,
        problem_type: t.Optional[str] = None,
        status: t.Optional[int] = None,
    ) -> None:
        code, default_message = self.error
        super().__init__(code, message or default_message)
        self.problem_type = problem_type
        self.status = status


class SessionNotFoundException(YagSvcException):
    error = ERROR_SESSION_NOT_FOUND


class SessionsQuotaLimitExceededException(YagSvcException):
    error = ERROR_SESSIONS_QUOTA_LIMIT_EXCEEDED
