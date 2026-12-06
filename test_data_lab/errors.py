"""Typed errors for source → transform → view."""

from __future__ import annotations


class AppError(Exception):
    """Base error."""


class SourceError(AppError):
    """Cannot read source bytes/assets."""


# Backwards-compatible alias used in plan/docs.
ConnectionError = SourceError


class ParseError(AppError):
    """Cannot parse bytes into a model."""


class RenderError(AppError):
    """Cannot render a view; app may degrade."""


class RenderDegraded(RenderError):
    """Rendering partly failed but app can fall back."""
