class QueueNotFound(Exception):
    """Raised when a work queue is not found."""


class QueueItemNotFound(Exception):
    """Raised when a queue item is not found."""


class QueueItemAlreadyClaimed(Exception):
    """Raised when a queue item is already claimed by another worker."""


class QueueItemInvalidState(Exception):
    """Raised when a queue item is not in a valid state for the action."""


class QueuePaused(Exception):
    """Raised when a queue is paused and cannot accept work."""


class QueueConcurrencyLimitReached(Exception):
    """Raised when a queue reached its max concurrency."""


class QueueItemRetryLimitExceeded(Exception):
    """Raised when a queue item exceeded its retry limit."""
