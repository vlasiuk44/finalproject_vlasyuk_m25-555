from __future__ import annotations

import functools
import logging
from datetime import datetime
from typing import Any, Callable


def log_action(action: str, verbose: bool = False) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            logger = logging.getLogger(__name__)
            timestamp = datetime.utcnow().isoformat(timespec="seconds")
            context = kwargs.copy()

            try:
                result = func(*args, **kwargs)
                context = _enrich_context(context, result)
                message = _format_log(timestamp, action, context, "OK", verbose=verbose)
                logger.info(message)
                return result
            except Exception as exc:  # noqa: BLE001
                message = _format_log(timestamp, action, context, "ERROR", error=exc, verbose=verbose)
                logger.info(message)
                raise

        return wrapper

    return decorator


def _format_log(
    timestamp: str,
    action: str,
    context: dict[str, Any],
    result: str,
    error: Exception | None = None,
    verbose: bool = False,
) -> str:
    username = context.get("username") or context.get("user_id") or "unknown"
    currency_code = context.get("currency_code")
    amount = context.get("amount")
    rate = context.get("rate")
    base = context.get("base")
    details = []

    if verbose and "details" in context:
        details.append(f"details={context['details']}")

    if error is not None:
        details.append(f"error_type={type(error).__name__}")
        details.append(f"error_message={error}")

    return (
        f"{timestamp} {action} user='{username}' currency='{currency_code}' amount={amount} "
        f"rate={rate} base='{base}' result={result} " + " ".join(details)
    )


def _enrich_context(context: dict[str, Any], result: Any) -> dict[str, Any]:
    if isinstance(result, dict):
        enriched = context.copy()
        for key in ("currency", "currency_code", "amount", "rate", "base"):
            if key in result and key not in enriched:
                enriched[key if key != "currency" else "currency_code"] = result[key]
        return enriched
    return context
