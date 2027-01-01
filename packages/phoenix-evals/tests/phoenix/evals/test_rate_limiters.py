import asyncio
import time
from contextlib import contextmanager
from math import exp, isclose
from typing import Optional
from unittest import mock

import pytest

from phoenix.evals.rate_limiters import (
    AdaptiveTokenBucket,
    RateLimiter,
    RateLimitError,
    UnavailableTokensError,
)


@contextmanager
def freeze_time(frozen_time: Optional[float] = None):
    frozen_time = time.time() if frozen_time is None else frozen_time

    with mock.patch("time.time") as mock_time:
        mock_time.return_value = frozen_time
        yield mock_time


@contextmanager
def warp_time(start: Optional[float]):
    sleeps = [0]
    current_time = start
    start = time.time() if start is None else start

    def instant_sleep(time):
        nonlocal sleeps
        sleeps.append(time)

    def time_warp():
        try:
            nonlocal current_time
            nonlocal sleeps
            current_time += sleeps.pop()
            return current_time
        except IndexError:
            return current_time

    with mock.patch("time.time") as mock_time:
        with mock.patch("time.sleep") as mock_sleep:
            mock_sleep.side_effect = instant_sleep
            mock_time.side_effect = time_warp
            yield


@contextmanager
def async_warp_time(start: Optional[float]):
    sleeps = [0]
    current_time = start
    start = time.time() if start is None else start

    def instant_sleep(time):
        nonlocal sleeps
        sleeps.append(time)

    def time_warp():
        try:
            nonlocal current_time
            nonlocal sleeps
            current_time += sleeps.pop()
            return current_time
        except IndexError:
            return current_time

    with mock.patch("time.time") as mock_time:
        with mock.patch("asyncio.sleep") as mock_sleep:
            mock_sleep.side_effect = instant_sleep
            mock_time.side_effect = time_warp
            yield


@pytest.mark.parametrize("rate", [0.0, -1.0, float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("limiter_class", [AdaptiveTokenBucket, RateLimiter])
def test_rate_limiter_rejects_invalid_initial_rate(
    limiter_class: type[AdaptiveTokenBucket] | type[RateLimiter], rate: float
) -> None:
    with pytest.raises(ValueError, match="initial_per_second_request_rate must be finite and > 0"):
        limiter_class(initial_per_second_request_rate=rate)


def test_token_bucket_gains_tokens_over_time():
    start = time.time()

    with freeze_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=1,
            maximum_per_second_request_rate=1,
            enforcement_window_minutes=1,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with freeze_time(start + 5):
        assert isclose(bucket.available_requests(), 6)

    with freeze_time(start + 10):
        assert isclose(bucket.available_requests(), 11)


def test_token_rate_limiter_can_max_out_on_requests():
    start = time.time()

    with freeze_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=1,
            maximum_per_second_request_rate=1,
            enforcement_window_minutes=2,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with freeze_time(start + 30):
        assert bucket.available_requests() == 31

    with freeze_time(start + 120):
        assert bucket.available_requests() == 120

    with freeze_time(start + 130):
        assert bucket.available_requests() == 120


def test_token_rate_limiter_spends_tokens():
    start = time.time()

    with freeze_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=1,
            maximum_per_second_request_rate=1,
            enforcement_window_minutes=1,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with freeze_time(start + 3):
        assert bucket.available_requests() == 4  # 1.0 + 3
        bucket.make_request_if_ready()
        assert bucket.available_requests() == 3  # 4 - 1


def test_token_rate_limiter_cannot_spend_unavailable_tokens():
    start = time.time()

    with freeze_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=1,
            maximum_per_second_request_rate=1,
            enforcement_window_minutes=2,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )
        assert bucket.available_requests() == 1.0
        bucket.make_request_if_ready()
        assert bucket.available_requests() == 0
        with pytest.raises(UnavailableTokensError):
            bucket.make_request_if_ready()


def test_token_rate_limiter_can_block_until_tokens_are_available():
    start = time.time()

    with freeze_time(start):
        rate = 0.5
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=2,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with warp_time(start):
        assert bucket.available_requests() == 1.0
        bucket.wait_until_ready()
        sleeps = [s.args[0] for s in time.sleep.call_args_list]
        assert sum(sleeps) == 0

        bucket.wait_until_ready()
        sleeps = [s.args[0] for s in time.sleep.call_args_list]
        time_cost = 1 / rate
        assert isclose(sum(sleeps), time_cost, rel_tol=0.2)


async def test_token_rate_limiter_async_waits_until_tokens_are_available():
    start = time.time()

    with freeze_time(start):
        rate = 0.5
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=2,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with async_warp_time(start):
        assert bucket.available_requests() == 1.0
        await bucket.async_wait_until_ready()
        sleeps = [s.args[0] for s in asyncio.sleep.call_args_list]
        assert sum(sleeps) == 0


def test_token_rate_limiter_can_accumulate_tokens_before_waiting():
    start = time.time()

    with freeze_time(start):
        rate = 0.1
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=2,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with warp_time(start + 5):
        assert bucket.available_requests() == 1.5, "should have accumulated to 1.5 requests"
        bucket.wait_until_ready()
        sleeps = [s.args[0] for s in time.sleep.call_args_list]
        assert sum(sleeps) == 0


async def test_token_rate_limiter_can_async_accumulate_tokens_before_waiting():
    start = time.time()

    with freeze_time(start):
        rate = 0.1
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=2,
            rate_reduction_factor=1,
            rate_increase_factor=0,
            cooldown_seconds=5,
        )

    with async_warp_time(start + 5):
        assert bucket.available_requests() == 1.5, "should have accumulated to 1.5 requests"
        await bucket.async_wait_until_ready()
        sleeps = [s.args[0] for s in asyncio.sleep.call_args_list]
        assert sum(sleeps) == 0


def test_token_bucket_adaptively_increases_rate_over_time():
    start = time.time()

    with freeze_time(start):
        rate = 0.1
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=1,
            rate_reduction_factor=1,
            rate_increase_factor=0.01,
            cooldown_seconds=5,
        )

    with warp_time(start + 5):
        assert bucket.available_requests() == 1.5, (
            "should have accumulated to 1.5 requests (1.0 + 0.5)"
        )
        bucket.wait_until_ready()
        sleeps = [s.args[0] for s in time.sleep.call_args_list]
        elapsed_time = sum(sleeps) + 5
        assert isclose(bucket.rate, 0.1 * exp(0.01 * elapsed_time))


def test_token_bucket_does_not_increase_rate_past_maximum():
    start = time.time()

    with freeze_time(start):
        rate = 0.1
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=1,
            rate_reduction_factor=1,
            rate_increase_factor=100,
            cooldown_seconds=5,
        )

    with warp_time(start + 5):
        assert bucket.available_requests() == 1.5, (
            "should have accumulated to 1.5 requests (1.0 + 0.5)"
        )
        bucket.wait_until_ready()
        assert isclose(bucket.rate, rate * 2)


def test_token_bucket_resets_rate_after_inactivity():
    start = time.time()

    with freeze_time(start):
        rate = 0.1
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=1,
            rate_reduction_factor=1,
            rate_increase_factor=100,
            cooldown_seconds=5,
        )

    with warp_time(start + 5):
        assert bucket.available_requests() == 1.5, (
            "should have accumulated to 1.5 requests (1.0 + 0.5)"
        )
        bucket.wait_until_ready()
        assert isclose(bucket.rate, rate * 2)

    with warp_time(start + 100):
        bucket.wait_until_ready()
        assert isclose(bucket.rate, rate)


def test_token_bucket_decreases_rate():
    start = time.time()

    with warp_time(start):
        rate = 100
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=1,
            rate_reduction_factor=0.25,
            rate_increase_factor=0.01,
            cooldown_seconds=5,
        )
        bucket.on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 25)
        assert bucket.tokens == 0
        assert time.time() == start + 5


def test_token_bucket_decreases_rate_once_per_cooldown_period():
    start = time.time()

    with warp_time(start):
        rate = 100
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=1,
            rate_reduction_factor=0.25,
            rate_increase_factor=0.01,
            cooldown_seconds=5,
        )
        bucket.on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 25)

    with warp_time(start + 3):
        bucket.on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 25), "3 seconds is still within the cooldown period"

    with warp_time(start - 6):
        bucket.on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 25), "requests before the rate limited request are ignored"

    with warp_time(start + 6):
        bucket.on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 6.25)


async def test_token_bucket_async_decreases_rate_once_per_cooldown_period():
    start = time.time()
    rate = 100

    with freeze_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=rate,
            maximum_per_second_request_rate=rate * 2,
            enforcement_window_minutes=1,
            rate_reduction_factor=0.25,
            rate_increase_factor=0.01,
            cooldown_seconds=5,
        )

    with async_warp_time(start):
        request_start_time = time.time()
        await bucket.async_on_rate_limit_error(request_start_time=request_start_time)
        await bucket.async_on_rate_limit_error(request_start_time=request_start_time)

    assert isclose(bucket.rate, 25)


async def test_alimit_cooldown_never_blocks_the_event_loop():
    class _RateLimitError(Exception):
        pass

    limiter = RateLimiter(
        rate_limit_error=_RateLimitError,
        max_rate_limit_retries=1,
        initial_per_second_request_rate=1000,
        cooldown_seconds=5,
    )

    @limiter.alimit
    async def always_rate_limited():
        raise _RateLimitError

    with async_warp_time(time.time()):
        with mock.patch("time.sleep") as mock_sync_sleep:
            with pytest.raises(RateLimitError):
                await always_rate_limited()
            assert not mock_sync_sleep.called, "async path must not block with time.sleep"


async def test_alimit_cancellation_during_cooldown_unblocks_waiters():
    class _RateLimitError(Exception):
        pass

    limiter = RateLimiter(
        rate_limit_error=_RateLimitError,
        max_rate_limit_retries=0,
        initial_per_second_request_rate=1000,
        cooldown_seconds=5,
    )

    @limiter.alimit
    async def always_rate_limited():
        raise _RateLimitError

    with mock.patch("asyncio.sleep", side_effect=asyncio.CancelledError):
        with pytest.raises(asyncio.CancelledError):
            await always_rate_limited()

    assert limiter._rate_limit_handling is not None
    assert limiter._rate_limit_handling.is_set()


def test_token_bucket_reduces_slow_initial_rate_and_logs_clamped_rate():
    start = time.time()

    with warp_time(start), mock.patch("phoenix.evals.rate_limiters.tqdm.write") as mock_write:
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.05,
            rate_reduction_factor=0.5,
            cooldown_seconds=0,
        )
        assert isclose(bucket.minimum_rate, 0.00625)
        bucket.on_rate_limit_error(request_start_time=time.time(), verbose=True)

    assert isclose(bucket.rate, 0.025)
    mock_write.assert_called_once_with(
        "Throttling from 0.05 RPS to 0.025 RPS after rate limit error"
    )

    with warp_time(start), mock.patch("phoenix.evals.rate_limiters.tqdm.write") as mock_write:
        clamped_bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.05,
            minimum_per_second_request_rate=0.04,
            rate_reduction_factor=0.5,
            cooldown_seconds=0,
        )
        clamped_bucket.on_rate_limit_error(request_start_time=time.time(), verbose=True)

    assert isclose(clamped_bucket.rate, 0.04)
    mock_write.assert_called_once_with(
        "Throttling from 0.05 RPS to 0.04 RPS after rate limit error"
    )


async def test_token_bucket_async_reduces_slow_initial_rate_and_logs_clamped_rate():
    start = time.time()

    with async_warp_time(start), mock.patch("phoenix.evals.rate_limiters.tqdm.write") as mock_write:
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.05,
            rate_reduction_factor=0.5,
            cooldown_seconds=0,
        )
        assert isclose(bucket.minimum_rate, 0.00625)
        await bucket.async_on_rate_limit_error(request_start_time=time.time(), verbose=True)

    assert isclose(bucket.rate, 0.025)
    mock_write.assert_called_once_with(
        "Throttling from 0.05 RPS to 0.025 RPS after rate limit error"
    )


def test_token_bucket_preserves_default_floor_for_typical_rates():
    bucket = AdaptiveTokenBucket(initial_per_second_request_rate=5.0)
    assert bucket.minimum_rate == 0.1


def test_token_bucket_default_floor_scales_for_initial_rates_below_point_eight_rps():
    # The default floor is min(0.1, initial * rate_reduction_factor**3), so it
    # also changes for initial rates between 0.1 and 0.8 RPS at the default
    # factor: 0.5 RPS settles at 0.0625 RPS after repeated errors instead of
    # stopping at the old 0.1 RPS floor, while 0.8 RPS keeps the 0.1 RPS floor.
    boundary_bucket = AdaptiveTokenBucket(initial_per_second_request_rate=0.8)
    assert isclose(boundary_bucket.minimum_rate, 0.1)

    with warp_time(time.time()):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.5,
            rate_reduction_factor=0.5,
            cooldown_seconds=0,
        )
        assert isclose(bucket.minimum_rate, 0.0625)
        for _ in range(6):
            bucket.on_rate_limit_error(request_start_time=time.time())

    assert isclose(bucket.rate, 0.0625)


def test_rate_limiter_reduces_slow_initial_rate():
    class _RateLimitError(Exception):
        pass

    with warp_time(time.time()):
        limiter = RateLimiter(
            rate_limit_error=_RateLimitError,
            max_rate_limit_retries=0,
            initial_per_second_request_rate=0.05,
            cooldown_seconds=0,
        )

        @limiter.limit
        def always_rate_limited():
            raise _RateLimitError

        with pytest.raises(RateLimitError, match="throttling requests to 0.025 RPS"):
            always_rate_limited()

    assert isclose(limiter._throttler.rate, 0.025)


async def test_async_wait_until_ready_gets_token_after_slow_rate_reduction():
    start = time.time()

    with async_warp_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.05,
            rate_reduction_factor=0.5,
            cooldown_seconds=0,
        )
        await bucket.async_on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 0.025)
        assert bucket.tokens == 0

        await bucket.async_wait_until_ready()

        sleeps = [s.args[0] for s in asyncio.sleep.call_args_list]
        # One token at 0.025 RPS needs roughly 40 seconds of refill, far past
        # the old fixed 10 second wait, which exited without a token.
        assert sum(sleeps) > 10
        # The token was consumed, so less than one full token remains.
        assert bucket.tokens < 1


async def test_async_wait_until_ready_gets_token_at_very_slow_rate():
    start = time.time()

    with async_warp_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.01,
            rate_reduction_factor=0.5,
            cooldown_seconds=0,
        )
        await bucket.async_on_rate_limit_error(request_start_time=time.time())
        assert isclose(bucket.rate, 0.005)
        # Capacity is floored at one token even though 0.005 * 60 < 1.
        assert bucket.max_tokens() == 1.0

        await bucket.async_wait_until_ready()

        assert bucket.tokens < 1


def test_wait_until_ready_raises_when_no_token_arrives_in_time():
    start = time.time()

    with warp_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.05,
            cooldown_seconds=0,
        )
        bucket.on_rate_limit_error(request_start_time=time.time())
        with pytest.raises(UnavailableTokensError):
            bucket.wait_until_ready(max_wait_time=1)
        sleeps = [s.args[0] for s in time.sleep.call_args_list]
        assert sum(sleeps) <= 1


async def test_async_wait_until_ready_raises_when_no_token_arrives_in_time():
    start = time.time()

    with async_warp_time(start):
        bucket = AdaptiveTokenBucket(
            initial_per_second_request_rate=0.05,
            cooldown_seconds=0,
        )
        await bucket.async_on_rate_limit_error(request_start_time=time.time())
        with pytest.raises(UnavailableTokensError):
            await bucket.async_wait_until_ready(max_wait_time=1)
        sleeps = [s.args[0] for s in asyncio.sleep.call_args_list]
        assert sum(sleeps) <= 1


async def test_alimit_retries_after_slow_rate_reduction():
    class _RateLimitError(Exception):
        pass

    limiter = RateLimiter(
        rate_limit_error=_RateLimitError,
        max_rate_limit_retries=1,
        initial_per_second_request_rate=0.05,
        cooldown_seconds=0,
    )
    num_calls = 0

    @limiter.alimit
    async def rate_limited_once():
        nonlocal num_calls
        num_calls += 1
        if num_calls == 1:
            raise _RateLimitError
        return "ok"

    with async_warp_time(time.time()):
        assert await rate_limited_once() == "ok"

    assert num_calls == 2
    assert limiter._throttler.rate < 0.05


async def test_alimit_concurrent_waiters_all_complete_at_slow_rate():
    limiter = RateLimiter(
        initial_per_second_request_rate=0.3,
        rate_increase_factor=0,
        cooldown_seconds=0,
    )

    @limiter.alimit
    async def work(index: int) -> int:
        return index

    # The bucket starts with one token, so the fifth concurrent caller waits
    # for four refills at 0.3 RPS, roughly 13 seconds. A default wait budget
    # sized for a single refill (max(10, 2 / 0.3) seconds) expired first and
    # raised UnavailableTokensError, failing a task that completed before.
    # With no explicit deadline, queued waiters wait for their token instead.
    # A fake clock keeps the test fast: sleeping advances the clock the
    # bucket reads and yields to the other waiters.
    clock = [time.time()]
    real_sleep = asyncio.sleep

    async def fake_sleep(duration: float) -> None:
        clock[0] += duration
        await real_sleep(0)

    with (
        mock.patch("time.time", side_effect=lambda: clock[0]),
        mock.patch("asyncio.sleep", side_effect=fake_sleep),
    ):
        results = await asyncio.gather(*(work(index) for index in range(5)))

    assert sorted(results) == [0, 1, 2, 3, 4]
