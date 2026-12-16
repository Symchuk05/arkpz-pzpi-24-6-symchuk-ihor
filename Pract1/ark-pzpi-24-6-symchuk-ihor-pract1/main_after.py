from service import average_kwh, total_kwh
from storage import load_readings


def main() -> None:
    rows = load_readings("readings.json")
    print("Total:", total_kwh(rows))
    print("Average:", round(average_kwh(rows), 2))


if __name__ == "__main__":
    main()
