"""What the event loop says when a browser simply leaves."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Restore = Callable[[], None]


def quiet_closed_connections(loop: asyncio.AbstractEventLoop) -> Restore:
    """Keep a connection closed by the other side out of the error log.

    On Windows the event loop shuts a socket down when its transport is closed. If the browser
    has already gone (a tab was closed, a page reloaded) the shutdown fails with
    ``ConnectionResetError`` (WinError 10054), and because it happens inside a callback of the
    loop, the loop logs it as an error with a traceback. Nothing is wrong and nothing can be
    done about it, so the server's log filled with tracebacks during ordinary use.

    Only that one exception is kept quiet (it is still logged at debug level). Everything else
    goes to the handler that was installed before, or to the loop's default one.

    Returns a function that puts the previous handler back.
    """
    previous = loop.get_exception_handler()

    def handle(loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
        if isinstance(context.get("exception"), ConnectionResetError):
            logger.debug("connection closed by the other side: %s", context.get("message"))
            return
        if previous is not None:
            previous(loop, context)
        else:
            loop.default_exception_handler(context)

    loop.set_exception_handler(handle)
    return lambda: loop.set_exception_handler(previous)
