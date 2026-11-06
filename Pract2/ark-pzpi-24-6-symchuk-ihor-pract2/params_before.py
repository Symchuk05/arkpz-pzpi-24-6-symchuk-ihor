def create_report(date_from, date_to, period, rows):
    if not date_from or not date_to:
        raise ValueError("Не вказано межі періоду")
    if period not in ("day", "week", "month"):
        raise ValueError("Невідомий період")
    return {"from": date_from, "to": date_to, "period": period, "rows": rows}
