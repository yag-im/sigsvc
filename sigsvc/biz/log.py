import datetime
import json
import logging
import os
import typing as t


class JSONFormatter(logging.Formatter):
    """
    Render logs as JSON.

    To add details to a log record, store them in a ``event_data``
    custom attribute. This dict is merged into the event.
    """

    def __init__(self) -> None:  # pylint: disable=super-init-not-called
        pass  # override logging.Formatter constructor

    def format(self, record: logging.LogRecord) -> str:
        event = {
            "timestamp": self.get_timestamp(record.created),
            "message": record.getMessage(),
            "level": record.levelname,
            "logger": record.name,
        }
        event_data = getattr(record, "event_data", None)
        if event_data:
            event.update(event_data)
        if record.exc_info:
            event["exc_info"] = self.formatException(record.exc_info)
        if record.stack_info:
            event["stack_info"] = self.formatStack(record.stack_info)
        return json.dumps(event)

    def get_timestamp(self, created: float) -> str:
        return datetime.datetime.utcfromtimestamp(created).isoformat()


class TextFormatter(logging.Formatter):
    """
    Render logs as human-readable lines for local development, optionally colored with ANSI escapes.

    ``event_data`` (see ``JSONFormatter``) is appended as ``key=value`` pairs.
    """

    RESET = "\033[0m"
    DIM = "\033[2m"
    LEVEL_COLORS: t.ClassVar[dict[int, str]] = {
        logging.DEBUG: "\033[36m",  # cyan
        logging.INFO: "\033[32m",  # green
        logging.WARNING: "\033[33m",  # yellow
        logging.ERROR: "\033[31m",  # red
        logging.CRITICAL: "\033[1;41m",  # bold on red background
    }

    def __init__(self, colored: bool = True) -> None:
        super().__init__(datefmt="%H:%M:%S")
        self.colored = colored

    def _paint(self, text: str, color: str) -> str:
        return f"{color}{text}{self.RESET}" if self.colored else text

    def format(self, record: logging.LogRecord) -> str:
        timestamp = f"{self.formatTime(record, self.datefmt)}.{int(record.msecs):03d}"
        level_color = self.LEVEL_COLORS.get(record.levelno, "")
        line = " ".join(
            [
                self._paint(timestamp, self.DIM),
                self._paint(f"{record.levelname:<8}", level_color),
                self._paint(f"[{record.name}]", self.DIM),
                record.getMessage(),
            ]
        )
        event_data = getattr(record, "event_data", None)
        if event_data:
            line += " " + self._paint(" ".join(f"{k}={v}" for k, v in event_data.items()), self.DIM)
        if record.exc_info:
            line += "\n" + self._paint(self.formatException(record.exc_info), level_color)
        if record.stack_info:
            line += "\n" + self.formatStack(record.stack_info)
        return line


class LoggerAdapter(logging.LoggerAdapter):
    """Add connection ID and client IP address to websockets logs."""

    def process(self, msg: str, kwargs: t.MutableMapping[str, t.Any]) -> tuple:
        try:
            websocket = kwargs["extra"]["websocket"]
        except KeyError:
            return msg, kwargs
        # TODO: drop hasattr check once https://github.com/python-websockets/websockets/issues/1428 is fixed
        if hasattr(websocket, "request_headers"):
            kwargs["extra"]["event_data"] = {
                "connection_id": str(websocket.id),
                "remote_addr": websocket.request_headers.get("X-Forwarded-For"),
            }
        return msg, kwargs


def init(log_format: t.Literal["json", "text"] = "json") -> None:
    handler = logging.StreamHandler()
    formatter: logging.Formatter
    if log_format == "text":
        formatter = TextFormatter(colored=handler.stream.isatty() and "NO_COLOR" not in os.environ)
    else:
        formatter = JSONFormatter()
    handler.setFormatter(formatter)
    logger = logging.getLogger()
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)

    # talkative modules:
    logging.getLogger("httpcore2").setLevel(logging.INFO)
    logging.getLogger("httpx2").setLevel(logging.INFO)
