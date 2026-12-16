RETRY_LIMIT = 3


def next_attempt(current: int) -> int:
    """Повертає номер наступної спроби в межах ліміту."""
    if current >= RETRY_LIMIT:
        raise ValueError("Ліміт спроб вичерпано")
    return current + 1
