"""A cycle that runs past its time limit keeps what already finished.

Reply reading runs beside slower agents (profiling, prospecting). When one of
those overruns the cycle's bound, the reply check that finished long before
must still count, or every slow cycle holds sending for "replies couldn't all
be read" while the inbox was read fine.
"""

import asyncio

import pytest

import sellbird.main as main_mod


@pytest.mark.asyncio
async def test_finished_agents_keep_their_outcome_when_another_overruns(monkeypatch):
    monkeypatch.setattr(main_mod, "CYCLE_TIMEOUT_SECONDS", 0.3)
    cancelled = asyncio.Event()

    async def replies():
        return True

    async def slow_profile():
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.set()
            raise

    outcomes = await main_mod._run_agents(
        [("handle_replies", replies()), ("profile", slow_profile())])

    assert outcomes == {"handle_replies": True}  # the overrunning agent has none
    assert cancelled.is_set()  # and was stopped, not left running


@pytest.mark.asyncio
async def test_an_unfinished_reply_check_still_has_no_outcome(monkeypatch):
    """The safety rule is unchanged: replies that weren't read hold sending."""
    monkeypatch.setattr(main_mod, "CYCLE_TIMEOUT_SECONDS", 0.3)

    async def hung_replies():
        await asyncio.sleep(30)

    async def profile():
        return 3

    outcomes = await main_mod._run_agents(
        [("handle_replies", hung_replies()), ("profile", profile())])

    assert "handle_replies" not in outcomes
    assert outcomes["profile"] == 3


@pytest.mark.asyncio
async def test_an_agent_error_is_still_its_outcome(monkeypatch):
    monkeypatch.setattr(main_mod, "CYCLE_TIMEOUT_SECONDS", 5)

    async def boom():
        raise RuntimeError("synthetic")

    async def fine():
        return True

    outcomes = await main_mod._run_agents([("a", boom()), ("b", fine())])
    assert isinstance(outcomes["a"], RuntimeError) and outcomes["b"] is True
