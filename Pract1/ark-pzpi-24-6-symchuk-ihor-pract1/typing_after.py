from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Reading:
    date: str
    kwh: float


def save(rows: list[Reading], path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(f"{row.date},{row.kwh}\n")
