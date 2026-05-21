class RoleNotFound(Exception):
    """Raised when a role is not found."""


class RoleIsSystemError(Exception):
    """Raised when trying to modify a system role."""
