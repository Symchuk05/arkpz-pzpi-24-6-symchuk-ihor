"""Модуль розрахунку підсумкової оцінки за варіантом."""

from __future__ import annotations


def calculate_total(first: float, second: float) -> float:
    """Повертає подвоєну суму двох показників."""
    return (first + second) * 2


def describe_total(total: float, threshold: float = 10.0) -> str:
    """Повертає текстовий опис підсумкового показника."""
    return "big" if total > threshold else "small"


def main() -> None:
    total = calculate_total(4.0, 3.0)
    print(describe_total(total))


if __name__ == "__main__":
    main()
