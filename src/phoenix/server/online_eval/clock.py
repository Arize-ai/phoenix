"""The time windows several online-eval modules share."""

from __future__ import annotations

VISIBILITY_LAG_SECONDS = 60.0
"""How long a span id or activity time is given to become visible before a producer relies
on it: the span producer scans up to a high water once it is this old, and the sweeping
producers re-read this far behind their sweep positions."""

TERMINAL_METRICS_WINDOW_SECONDS = 86_400.0
"""Metrics over finished work read only rows that finished within this window; trace and
session work is never deleted, so all-time totals would grow without bound."""
