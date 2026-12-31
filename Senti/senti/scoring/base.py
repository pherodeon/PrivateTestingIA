from collections.abc import Sequence
from typing import Protocol

from senti.domain import ScoreRequest, ScoreResult


class Scorer(Protocol):
    scorer_id: str
    tasks: tuple[str, ...]
    langs: tuple[str, ...]
    info: dict

    def score(self, items: Sequence[ScoreRequest]) -> list[ScoreResult]: ...
