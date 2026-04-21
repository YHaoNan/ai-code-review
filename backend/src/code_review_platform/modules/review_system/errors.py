from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ConnectorError(Exception):
    status_code: int
    code: str
    message: str

    def __post_init__(self) -> None:
        super().__init__(self.message)


class UnauthorizedError(ConnectorError):
    def __init__(self, message: str = "Unauthorized webhook token") -> None:
        super().__init__(401, "UNAUTHORIZED", message)


class BadRequestError(ConnectorError):
    def __init__(self, message: str) -> None:
        super().__init__(400, "BAD_REQUEST", message)


class FetchDiffError(ConnectorError):
    def __init__(self, message: str) -> None:
        super().__init__(500, "FETCH_DIFF_FAILED", message)


class CloneError(ConnectorError):
    def __init__(self, message: str) -> None:
        super().__init__(500, "CLONE_FAILED", message)

