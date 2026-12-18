import pytest
from pydantic import ValidationError

from phoenix.db.types.db_helper_types import UNDEFINED, DBBaseModel


class _Inner(DBBaseModel):
    value: float = UNDEFINED
    count: int = 0


class _Outer(DBBaseModel):
    inner: _Inner = _Inner()
    items: list[_Inner] = []


def test_undefined_values_are_dropped_at_every_level() -> None:
    assert _Inner(value=UNDEFINED, count=1) == _Inner(count=1)
    assert _Outer(inner={"value": UNDEFINED, "count": 1}).inner == _Inner(count=1)
    outer = _Outer.model_validate(
        {"inner": {"value": UNDEFINED, "count": 1}, "items": [{"value": UNDEFINED}]}
    )
    assert outer.inner == _Inner(count=1)
    assert outer.items == [_Inner()]
    outer.inner = {"value": UNDEFINED, "count": 2}  # type: ignore[assignment]
    assert outer.inner == _Inner(count=2)


def test_assignment_keeps_undefined_defaults() -> None:
    inner = _Inner(count=1)
    inner.count = 2
    assert inner == _Inner(count=2)
    assert inner.model_dump() == {"count": 2}


def test_extra_ignore_reaches_nested_models() -> None:
    payload = {"inner": {"count": 1, "unknown": True}, "items": [{"unknown": True}]}
    with pytest.raises(ValidationError):
        _Outer.model_validate(payload)
    outer = _Outer.model_validate(payload, extra="ignore")
    assert outer.inner == _Inner(count=1)
    assert outer.items == [_Inner()]
