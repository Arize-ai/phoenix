"""Guards the Strawberry upgrade that replaced Phoenix's own Batch.

Phoenix used to subclass Strawberry's `Batch` to keep a cancelled batch from scanning
every future it holds (strawberry-graphql/strawberry#4803). Strawberry 0.347.0 ships
that fix, so the subclass is gone and the pin is what keeps the server responsive when a
request is dropped or a failing field cancels its siblings. These tests fail if a later
Strawberry reintroduces the scan, which no longer has a patch in front of it.
"""

import asyncio
import time
from collections.abc import Awaitable
from typing import Any, cast

import pytest
import strawberry.dataloader
from fastapi import FastAPI
from strawberry.dataloader import Batch, DataLoader

# Cancelling a batch costs the loop time proportional to the futures it holds when the
# batch scans them all, so this is large enough that the scan takes seconds.
_STALL_BATCH_SIZE = 20_000
# Small enough that the scan a regressed batch would do on every future here still
# finishes, and the reads it makes are what the assertion sees.
_READS_BATCH_SIZE = 2_000
_FUTURE_READS_PER_TASK = 2


async def _longest_stall(work: Awaitable[Any]) -> float:
    """Runs `work` beside a task that wakes every 5 ms, and returns the longest it went
    without waking: how long the event loop was blocked."""
    longest = 0.0
    done = False

    async def tick() -> None:
        nonlocal longest
        last = time.perf_counter()
        while not done:
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            longest = max(longest, now - last)
            last = now

    ticker = asyncio.create_task(tick())
    try:
        await work
    finally:
        done = True
        await ticker
    return longest


async def test_cancelling_every_future_of_a_large_batch_keeps_the_loop_responsive() -> None:
    """Every future of a pending batch is cancelled in one turn, as when a request is
    dropped. A batch that scans its futures per cancellation blocks the loop for about
    10 s here; Strawberry reads each one once and wakes within milliseconds."""
    load_cancelled = asyncio.Event()

    async def load(keys: list[int]) -> list[int]:
        try:
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            load_cancelled.set()
            raise
        return keys

    loader = DataLoader(load_fn=load)
    futures = [loader.load(key) for key in range(_STALL_BATCH_SIZE)]
    await asyncio.sleep(0.01)

    async def cancel_all() -> None:
        for future in futures:
            future.cancel()  # type: ignore[attr-defined]
        await asyncio.wait_for(load_cancelled.wait(), 120)

    assert await _longest_stall(cancel_all()) < 1.0


class _CountingTask:
    """Stands in for one of a batch's tasks and counts every read of its future."""

    def __init__(self, task: Any, reads: list[int]) -> None:
        self.key = task.key
        self._future = task.future
        self._reads = reads

    @property
    def future(self) -> Any:
        self._reads[0] += 1
        return self._future


async def test_cancelling_a_batch_reads_each_future_about_once() -> None:
    """The whole batch is cancelled in one turn, so no future has to be passed over twice:
    each is read about once, rather than once per cancelled future."""

    async def load(keys: list[int]) -> list[int]:
        await asyncio.Event().wait()
        return keys

    loader = DataLoader(load_fn=load)
    futures = [loader.load(key) for key in range(_READS_BATCH_SIZE)]
    for _ in range(3):
        await asyncio.sleep(0)
    batch = loader.batch
    assert batch is not None and batch.dispatched
    reads = [0]
    batch.tasks = cast(Any, [_CountingTask(task, reads) for task in batch.tasks])
    for future in futures:
        future.cancel()  # type: ignore[attr-defined]
    for _ in range(5):
        await asyncio.sleep(0)

    assert reads[0] <= _FUTURE_READS_PER_TASK * _READS_BATCH_SIZE


async def test_create_app_leaves_the_loaders_on_strawberrys_batch(app: FastAPI) -> None:
    """The tests above only mean something if the loaders start Strawberry's batch. The
    deleted `install_cancellation_tracking_batch` replaced `strawberry.dataloader.Batch`
    from `create_app`, so a re-added install would shadow them without this.

    Checked by module rather than by identity: `test_strawberry_batch_is_the_one_the_pin-
    installs` compared against the imported `Batch`, which the install never rebinds, so it
    passed on the tree that still installed the subclass.
    """
    assert app is not None
    assert strawberry.dataloader.Batch is Batch
    assert strawberry.dataloader.Batch.__module__ == "strawberry.dataloader"


@pytest.mark.parametrize("batch_size", [1, 2])
async def test_a_fully_cancelled_batch_does_not_capture_later_loads(batch_size: int) -> None:
    """Loads that arrive after every future of a batch was cancelled wait on the batch
    dispatched for them, rather than on the abandoned one: the request still answers."""
    loads: list[list[int]] = []

    async def load(keys: list[int]) -> list[int]:
        loads.append(keys)
        await asyncio.sleep(0)
        return [key * 2 for key in keys]

    loader = DataLoader(load_fn=load)
    cancelled = [loader.load(key) for key in range(batch_size)]
    for future in cancelled:
        future.cancel()  # type: ignore[attr-defined]
    surviving = [loader.load(key) for key in range(batch_size)]

    assert await asyncio.gather(*surviving) == [key * 2 for key in range(batch_size)]
