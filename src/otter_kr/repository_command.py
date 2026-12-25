"""Prepared repository operations with explicit argument and execution policies."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import NoReturn, Self


def reject_repository_error(error: ValueError) -> ValueError:
    """Preserve the legacy repository-rejection policy for unclassified ValueError."""
    return error


def propagate_value_error(error: ValueError) -> NoReturn:
    raise error


def _invoke(
    repository_factory: Callable[[Path], object],
    repository_root: str,
    analyzer: Callable[..., object],
    *args: object,
    **kwargs: object,
) -> object:
    return analyzer(repository_factory(Path(repository_root)), *args, **kwargs)


@dataclass(frozen=True, slots=True)
class RepositoryCommand:
    """One bound analyzer invocation, resolved lazily in its declared repository context."""

    repository_root: str
    action: Callable[[], object]
    value_error_policy: Callable[[ValueError], ValueError] = reject_repository_error

    @classmethod
    def prepare(
        cls,
        repository_root: str,
        analyzer: Callable[..., object],
        *args: object,
        repository_factory: Callable[[Path], object] = Path,
        value_error_policy: Callable[[ValueError], ValueError] = reject_repository_error,
        **kwargs: object,
    ) -> Self:
        """Prepare execution without discovering a repository or invoking the analyzer."""
        return cls(
            repository_root,
            partial(_invoke, repository_factory, repository_root, analyzer, *args, **kwargs),
            value_error_policy,
        )

    def execute(self) -> object:
        return self.action()
