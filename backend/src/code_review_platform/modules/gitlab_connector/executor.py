"""Backward-compatible polling exports.

Review polling now lives in review_system.executor.
"""

from ..review_system.executor import ReviewPollingRunner, start_polling_if_enabled

__all__ = ["ReviewPollingRunner", "start_polling_if_enabled"]

