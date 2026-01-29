from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from valutatrade_hub.infra.settings import SettingsLoader


def configure_logging() -> None:
    settings = SettingsLoader()
    log_dir = Path(settings.get("LOG_DIR"))
    log_dir.mkdir(parents=True, exist_ok=True)

    actions_file = log_dir / "actions.log"
    parser_file = log_dir / "parser.log"
    formatter = logging.Formatter(
        fmt="%(levelname)s %(asctime)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    actions_handler = RotatingFileHandler(
        actions_file,
        maxBytes=settings.get("LOG_MAX_BYTES"),
        backupCount=settings.get("LOG_BACKUP_COUNT"),
        encoding="utf-8",
    )
    actions_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(settings.get("LOG_LEVEL"))
    root.handlers.clear()
    root.addHandler(actions_handler)

    parser_handler = RotatingFileHandler(
        parser_file,
        maxBytes=settings.get("LOG_MAX_BYTES"),
        backupCount=settings.get("LOG_BACKUP_COUNT"),
        encoding="utf-8",
    )
    parser_handler.setFormatter(formatter)

    parser_logger = logging.getLogger("valutatrade_hub.parser_service")
    parser_logger.setLevel(settings.get("LOG_LEVEL"))
    parser_logger.handlers.clear()
    parser_logger.addHandler(parser_handler)
    parser_logger.propagate = False
