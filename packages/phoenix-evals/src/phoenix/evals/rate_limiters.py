import asyncio
import time
from functools import wraps
from math import exp, isfinite
from typing import Any, Callable, Coroutine, Optional, Tuple, Type, TypeVar

from tqdm.auto import tqdm
from typing_extensions import ParamSpec

from phoenix.evals.exceptions import PhoenixException

__all__ = [
    "RateLimitError",
]

ParameterSpec = ParamSpec("ParameterSpec")
GenericType = TypeVar("GenericType")
AsyncCallable = Callable[ParameterSpec, Coroutine[Any, Any, GenericType]]


class UnavailableTokensError(PhoenixException):
    pass


def printif(condition: bool, *args: Any, **kwargs: Any) -> None:
    """Print arguments if the condition is True.

    Args:
        condition (bool): Whether to print or not.
        *args (Any): Positional arguments to pass to tqdm.write.
        **kwargs (Any): Keyword arguments to pass to tqdm.write.
    """
    if condition:
        tqdm.write(*args, **kwargs)


class AdaptiveTokenBucket:
    """
    An adaptive rate-limiter that adjusts the rate based on the number of rate limit errors.

    This rate limiter does not need to know the exact rate limit. Instead, it starts with a high
    rate and reduces it whenever a rate limit error occurs. The rate is increased slowly over time
    if no further errors occur.

    Args:
    initial_per_second_request_rate (float): The allowed request rate. Must be finite and positive.
    maximum_per_second_request_rate (float): The maximum allowed request rate.
    minimum_per_second_request_rate (Optional[float]): The minimum allowed request rate.
        When omitted, defaults to 0.1 RPS or 3 consecutive reductions from the initial rate,
        whichever is lower, so slow initial rates can still back off after an error.
    enforcement_window_minutes (float): The time window over which the rate limit is enforced.
    rate_reduction_factor (float): Multiplier used to reduce the rate limit after an error.
    rate_increase_factor (float): Exponential factor increasing the rate limit over time.
    cooldown_seconds (float): The minimum time before allowing the rate limit to decrease again.

    Raises:
        ValueError: If the initial request rate is non-positive or non-finite.
    """

    def __init__(
        self,
        initial_per_second_request_rate: float,
        maximum_per_second_request_rate: Optional[float] = None,
        minimum_per_second_request_rate: Optional[float] = None,
        enforcement_window_minutes: float = 1,
        rate_reduction_factor: float = 0.5,
        rate_increase_factor: float = 0.01,
        cooldown_seconds: float = 5,
    ):
        if not isfinite(initial_per_second_request_rate) or initial_per_second_request_rate <= 0:
            raise ValueError("initial_per_second_request_rate must be finite and > 0")
        self._initial_rate = initial_per_second_request_rate
        self.rate_reduction_factor = rate_reduction_factor
        self.enforcement_window = enforcement_window_minutes * 60
        self.rate_increase_factor = rate_increase_factor
        self.rate = initial_per_second_request_rate
        if minimum_per_second_request_rate is None:
            # Keep the 0.1 RPS floor for typical rates, but never let the floor sit
            # above a slow initial rate, or a rate limit error would raise the rate.
            minimum_per_second_request_rate = min(
                0.1, initial_per_second_request_rate * (rate_reduction_factor**3)
            )
        self.minimum_rate = minimum_per_second_request_rate

        if maximum_per_second_request_rate is None:
            # if unset, do not allow the maximum rate to exceed 3 consecutive rate reductions
            # assuming the initial rate is the advertised API rate limit

            maximum_rate_multiple = (1 / rate_reduction_factor) ** 3
            maximum_per_second_request_rate = (
                initial_per_second_request_rate * maximum_rate_multiple
            )

        maximum_per_second_request_rate = float(maximum_per_second_request_rate)
        assert isinstance(maximum_per_second_request_rate, float)
        self.maximum_rate = maximum_per_second_request_rate

        self.cooldown = cooldown_seconds

        now = time.time()
        self.last_rate_update = now
        self.last_checked = now
        self.last_error = now - self.cooldown
        self.tokens = 1.0

    def increase_rate(self) -> None:
        time_since_last_update = time.time() - self.last_rate_update
        if time_since_last_update > self.enforcement_window:
            self.rate = self._initial_rate
        else:
            self.rate *= exp(self.rate_increase_factor * time_since_last_update)
            self.rate = min(self.rate, self.maximum_rate)
        self.last_rate_update = time.time()

    def on_rate_limit_error(self, request_start_time: float, verbose: bool = False) -> None:
        now = time.time()
        if request_start_time < (self.last_error + self.cooldown):
            # do not reduce the rate for concurrent requests
            return

        original_rate = self.rate

        self.rate = max(original_rate * self.rate_reduction_factor, self.minimum_rate)
        printif(
            verbose,
            f"Throttling from {original_rate} RPS to {self.rate} RPS after rate limit error",
        )

        # reset request tokens on a rate limit error
        self.tokens = 0
        self.last_checked = now
        self.last_rate_update = now
        self.last_error = now
        time.sleep(self.cooldown)  # block for a bit to let the rate limit reset

    async def async_on_rate_limit_error(
        self, request_start_time: float, verbose: bool = False
    ) -> None:
        now = time.time()
        if request_start_time < (self.last_error + self.cooldown):
            # do not reduce the rate for concurrent requests
            return

        original_rate = self.rate

        self.rate = max(original_rate * self.rate_reduction_factor, self.minimum_rate)
        printif(
            verbose,
            f"Throttling from {original_rate} RPS to {self.rate} RPS after rate limit error",
        )

        # reset request tokens on a rate limit error
        self.tokens = 0
        self.last_checked = now
        self.last_rate_update = now
        self.last_error = now
        await asyncio.sleep(self.cooldown)  # non-blocking sleep for async path

    def max_tokens(self) -> float:
        # A bucket that cannot hold one whole token could never serve a request
        # again once drained, which happens at rates below 1 / enforcement_window.
        return max(1.0, self.rate * self.enforcement_window)

    def available_requests(self) -> float:
        now = time.time()
        time_since_last_checked = time.time() - self.last_checked
        self.tokens = min(self.max_tokens(), self.rate * time_since_last_checked + self.tokens)
        self.last_checked = now
        return self.tokens

    def make_request_if_ready(self) -> None:
        if self.available_requests() < 1:
            raise UnavailableTokensError
        self.tokens -= 1

    def _effective_max_wait_time(
        self,
        max_wait_time: Optional[float],
        default_max_wait_time: float,
    ) -> float:
        if max_wait_time is not None:
            return max_wait_time
        # Refilling one token from empty takes 1 / rate seconds, so a fixed
        # default shorter than that would expire before any token can arrive
        # at slow rates. Allow at least twice the refill interval.
        return max(default_max_wait_time, 2 / self.rate)

    def wait_until_ready(
        self,
        max_wait_time: Optional[float] = None,
    ) -> None:
        """Block until a token is available and consume it.

        Raises UnavailableTokensError if no token arrives within max_wait_time
        seconds, rather than returning as if a token had been consumed. When
        max_wait_time is omitted, waits at least 300 seconds and at least twice
        the time needed to refill one token at the current rate.
        """
        effective_max_wait_time = self._effective_max_wait_time(max_wait_time, 300)
        start = time.time()
        while True:
            try:
                self.increase_rate()
                self.make_request_if_ready()
                return
            except UnavailableTokensError:
                remaining_wait_time = effective_max_wait_time - (time.time() - start)
                if remaining_wait_time <= 0:
                    raise
                time.sleep(min(0.1 / self.rate, remaining_wait_time))

    async def async_wait_until_ready(
        self,
        max_wait_time: Optional[float] = None,
    ) -> None:
        """Wait until a token is available and consume it.

        Raises UnavailableTokensError if no token arrives within max_wait_time
        seconds, rather than returning as if a token had been consumed. When
        max_wait_time is omitted, waits at least 10 seconds and at least twice
        the time needed to refill one token at the current rate, so slow rates
        below 0.1 RPS still get their token instead of timing out early.
        """
        effective_max_wait_time = self._effective_max_wait_time(max_wait_time, 10)
        start = time.time()
        while True:
            try:
                self.increase_rate()
                self.make_request_if_ready()
                return
            except UnavailableTokensError:
                remaining_wait_time = effective_max_wait_time - (time.time() - start)
                if remaining_wait_time <= 0:
                    raise
                await asyncio.sleep(min(0.1 / self.rate, remaining_wait_time))


class RateLimitError(PhoenixException):
    def __init__(
        self,
        message: str = "Exceeded rate limit retries",
        *,
        current_rate_tokens_per_sec: Optional[float] = None,
        initial_rate_tokens_per_sec: Optional[float] = None,
        enforcement_window_seconds: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.current_rate_tokens_per_sec = current_rate_tokens_per_sec
        self.initial_rate_tokens_per_sec = initial_rate_tokens_per_sec
        self.enforcement_window_seconds = enforcement_window_seconds


class RateLimiter:
    def __init__(
        self,
        rate_limit_error: Optional[Type[BaseException]] = None,
        max_rate_limit_retries: int = 0,
        initial_per_second_request_rate: float = 5.0,
        maximum_per_second_request_rate: Optional[float] = None,
        enforcement_window_minutes: float = 1,
        rate_reduction_factor: float = 0.5,
        rate_increase_factor: float = 0.01,
        cooldown_seconds: float = 5,
        verbose: bool = False,
    ) -> None:
        self._rate_limit_error: Tuple[Type[BaseException], ...]
        self._rate_limit_error = (rate_limit_error,) if rate_limit_error is not None else tuple()

        self._max_rate_limit_retries = max_rate_limit_retries
        self._throttler = AdaptiveTokenBucket(
            initial_per_second_request_rate=initial_per_second_request_rate,
            maximum_per_second_request_rate=maximum_per_second_request_rate,
            enforcement_window_minutes=enforcement_window_minutes,
            rate_reduction_factor=rate_reduction_factor,
            rate_increase_factor=rate_increase_factor,
            cooldown_seconds=cooldown_seconds,
        )
        self._rate_limit_handling: Optional[asyncio.Event] = None
        self._rate_limit_handling_lock: Optional[asyncio.Lock] = None
        self._current_loop: Optional[asyncio.AbstractEventLoop] = None
        self._verbose = verbose

    def limit(
        self, fn: Callable[ParameterSpec, GenericType]
    ) -> Callable[ParameterSpec, GenericType]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> GenericType:
            request_start_time = time.time()  # fallback in case of early exception
            try:
                self._throttler.wait_until_ready()
                request_start_time = time.time()
                return fn(*args, **kwargs)
            except self._rate_limit_error:
                self._throttler.on_rate_limit_error(request_start_time, verbose=self._verbose)
                for _attempt in range(self._max_rate_limit_retries):
                    try:
                        request_start_time = time.time()
                        self._throttler.wait_until_ready()
                        return fn(*args, **kwargs)
                    except self._rate_limit_error:
                        self._throttler.on_rate_limit_error(
                            request_start_time, verbose=self._verbose
                        )
                        continue
            raise RateLimitError(
                f"Rate limited: throttling requests to {self._throttler.rate} RPS",
                current_rate_tokens_per_sec=self._throttler.rate,
                initial_rate_tokens_per_sec=self._throttler._initial_rate,
                enforcement_window_seconds=self._throttler.enforcement_window,
            )

        return wrapper

    def _initialize_async_primitives(self) -> None:
        """
        Lazily initialize async primitives to ensure they are created in the correct event loop.
        """

        loop = asyncio.get_running_loop()
        if loop is not self._current_loop:
            self._current_loop = loop
            self._rate_limit_handling = asyncio.Event()
            self._rate_limit_handling.set()
            self._rate_limit_handling_lock = asyncio.Lock()

    def alimit(
        self, fn: AsyncCallable[ParameterSpec, GenericType]
    ) -> AsyncCallable[ParameterSpec, GenericType]:
        @wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> GenericType:
            self._initialize_async_primitives()
            assert self._rate_limit_handling_lock is not None and isinstance(
                self._rate_limit_handling_lock, asyncio.Lock
            )
            assert self._rate_limit_handling is not None and isinstance(
                self._rate_limit_handling, asyncio.Event
            )
            request_start_time = time.time()  # fallback in case of early exception
            try:
                try:
                    await asyncio.wait_for(self._rate_limit_handling.wait(), 120)
                except asyncio.TimeoutError:
                    self._rate_limit_handling.set()  # Set the event as a failsafe
                await self._throttler.async_wait_until_ready()
                request_start_time = time.time()
                return await fn(*args, **kwargs)
            except self._rate_limit_error:
                async with self._rate_limit_handling_lock:
                    self._rate_limit_handling.clear()  # prevent new requests from starting
                    try:
                        await self._throttler.async_on_rate_limit_error(
                            request_start_time, verbose=self._verbose
                        )
                        for _attempt in range(self._max_rate_limit_retries):
                            try:
                                request_start_time = time.time()
                                await self._throttler.async_wait_until_ready()
                                return await fn(*args, **kwargs)
                            except self._rate_limit_error:
                                await self._throttler.async_on_rate_limit_error(
                                    request_start_time, verbose=self._verbose
                                )
                                continue
                    finally:
                        self._rate_limit_handling.set()  # allow new requests to start
            raise RateLimitError(
                f"Rate limited: throttling requests to {self._throttler.rate} RPS",
                current_rate_tokens_per_sec=self._throttler.rate,
                initial_rate_tokens_per_sec=self._throttler._initial_rate,
                enforcement_window_seconds=self._throttler.enforcement_window,
            )

        return wrapper
