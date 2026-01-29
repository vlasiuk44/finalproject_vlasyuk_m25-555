from __future__ import annotations

import time
from typing import Callable


def run_periodic(interval_seconds: int, task: Callable[[], None]) -> None:
    while True:
        task()
        time.sleep(interval_seconds)
