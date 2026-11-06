import json


def main():
    with open("readings.json", encoding="utf-8") as f:
        rows = json.load(f)
    total = 0
    for row in rows:
        total += row["kwh"]
    average = total / len(rows)
    print("Total:", total)
    print("Average:", round(average, 2))
    with open("report.txt", "w", encoding="utf-8") as f:
        f.write(f"Total: {total}\nAverage: {average:.2f}\n")


if __name__ == "__main__":
    main()
