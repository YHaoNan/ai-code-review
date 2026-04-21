from __future__ import annotations


class ReviewTaskStatus:
    WAITING = "WAITING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class ReviewDisplayStatus:
    WAITING = ReviewTaskStatus.WAITING
    RUNNING = ReviewTaskStatus.RUNNING
    SUCCESS = ReviewTaskStatus.SUCCESS
    FAILED = ReviewTaskStatus.FAILED
