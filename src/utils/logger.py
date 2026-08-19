"""Structured logging setup with Rich console output."""

import logging
import sys

from rich.console import Console
from rich.logging import RichHandler

_configured = False
console = Console()


def setup_logger(name: str = "observability", level: str | None = None) -> logging.Logger:
    """Set up a structured logger with Rich formatting.
    
    Args:
        name: Logger name, typically __name__ of the calling module.
        level: Log level override. If None, reads from LOG_LEVEL env var.
    
    Returns:
        Configured logging.Logger instance.
    """
    global _configured
    
    logger = logging.getLogger(name)
    
    if not _configured:
        # Only configure the root handler once
        if level is None:
            import os
            level = os.getenv("LOG_LEVEL", "INFO")
        
        logging.basicConfig(
            level=getattr(logging, level.upper(), logging.INFO),
            format="%(message)s",
            datefmt="[%X]",
            handlers=[
                RichHandler(
                    console=console,
                    rich_tracebacks=True,
                    tracebacks_show_locals=True,
                    show_path=False,
                )
            ],
        )
        _configured = True
    
    return logger
