"""Diecutter errors."""

from __future__ import annotations


class DiecutterError(Exception):
    """Base error for diecutter."""


class InvalidDieSpec(DiecutterError):
    """die.yml is missing, malformed, or inconsistent."""


class ValidationError(DiecutterError):
    """An input failed type, regex, range, or hook validation."""


class FailedHookError(DiecutterError):
    """A hook script exited non-zero."""


class UndefinedVariableError(DiecutterError):
    """Jinja rendering referenced an undefined name."""


class RepositoryNotFound(DiecutterError):
    """Template URI could not be resolved to a die."""


class RepositoryCloneFailed(DiecutterError):
    """Git clone or checkout failed."""


class OutputDirError(DiecutterError):
    """Output directory cannot be used."""


class MergeConflictError(DiecutterError):
    """Update merge stopped on unresolved conflicts."""


class InvalidModeError(DiecutterError):
    """Incompatible CLI flags or run modes."""


class ConfigError(DiecutterError):
    """User configuration could not be loaded."""


class CycleError(DiecutterError):
    """Input depends_on graph contains a cycle."""
