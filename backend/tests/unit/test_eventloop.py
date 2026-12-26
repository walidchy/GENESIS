"""A browser that leaves is not an error; anything else the event loop reports still is."""

from __future__ import annotations

import asyncio
import logging

import pytest

from app.core.eventloop import quiet_closed_connections


def _reset() -> dict:
    # What the Windows event loop reports when the browser closed the connection first.
    return {
        "message": "Exception in callback _ProactorBasePipeTransport._call_connection_lost()",
        "exception": ConnectionResetError(10054, "connection forcibly closed by the remote host"),
    }


def test_a_connection_closed_by_the_other_side_is_not_logged_as_an_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        quiet_closed_connections(loop)
        loop.call_exception_handler(_reset())

    with caplog.at_level(logging.DEBUG):
        asyncio.run(scenario())
    assert [record for record in caplog.records if record.levelno >= logging.WARNING] == []
    # It is still there for whoever asks for the details.
    assert any("closed by the other side" in record.getMessage() for record in caplog.records)


def test_every_other_failure_is_still_reported(caplog: pytest.LogCaptureFixture) -> None:
    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        quiet_closed_connections(loop)
        loop.call_exception_handler({"message": "a real defect", "exception": ValueError("no")})

    with caplog.at_level(logging.DEBUG):
        asyncio.run(scenario())
    errors = [record for record in caplog.records if record.levelno >= logging.ERROR]
    assert [record.getMessage() for record in errors] == ["a real defect"]
    assert errors[0].name == "asyncio"


def test_a_handler_installed_before_keeps_its_work_and_can_be_put_back() -> None:
    async def scenario() -> tuple[list[str], bool]:
        loop = asyncio.get_running_loop()
        seen: list[str] = []

        def earlier(loop: asyncio.AbstractEventLoop, context: dict) -> None:
            seen.append(context["message"])

        loop.set_exception_handler(earlier)
        restore = quiet_closed_connections(loop)
        loop.call_exception_handler(_reset())
        loop.call_exception_handler({"message": "passed on", "exception": ValueError("no")})
        restore()
        return seen, loop.get_exception_handler() is earlier

    seen, restored = asyncio.run(scenario())
    assert seen == ["passed on"]
    assert restored
