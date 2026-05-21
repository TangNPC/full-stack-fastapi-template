class QueueNotFound(Exception):
    """Raised when a work queue is not found."""


class QueueItemNotFound(Exception):
    """Raised when a queue item is not found."""


class QueueItemAlreadyClaimed(Exception):
    """Raised when a queue item is already claimed by another worker."""
