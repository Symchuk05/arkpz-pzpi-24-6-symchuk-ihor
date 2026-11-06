def total_kwh(rows: list[dict]) -> float:
    return sum(row["kwh"] for row in rows)


def average_kwh(rows: list[dict]) -> float:
    return total_kwh(rows) / len(rows)
