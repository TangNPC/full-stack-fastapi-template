class WinrobotError(Exception):
    """Base exception for Winrobot domain errors."""


class WinrobotBadRequest(WinrobotError):
    """Raised when a Winrobot request is invalid."""


class WinrobotAuthError(WinrobotError):
    """Raised when a Winrobot or YD account token is invalid/expired."""


class WinrobotExternalError(WinrobotError):
    """Raised when Winrobot/Yingdao upstream APIs fail."""
