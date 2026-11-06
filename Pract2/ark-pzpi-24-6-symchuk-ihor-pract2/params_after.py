from dataclasses import dataclass


@dataclass(frozen=True)
class ReportPeriod:
    date_from: str
    date_to: str
    period: str

    def validate(self) -> None:
        if not self.date_from or not self.date_to:
            raise ValueError("Не вказано межі періоду")
        if self.period not in ("day", "week", "month"):
            raise ValueError("Невідомий період")


def create_report(period: ReportPeriod, rows: list[dict]) -> dict:
    period.validate()
    return {"from": period.date_from, "to": period.date_to,
            "period": period.period, "rows": rows}
