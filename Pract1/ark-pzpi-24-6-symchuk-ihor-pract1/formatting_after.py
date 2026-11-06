DEFAULT_PRICE = 4.32
DISCOUNT_THRESHOLD = 100
DISCOUNT_RATE = 0.9


def tariff(kwh: float, price: float = DEFAULT_PRICE) -> float:
    if kwh > DISCOUNT_THRESHOLD:
        return kwh * price * DISCOUNT_RATE
    return kwh * price


if __name__ == "__main__":
    print(tariff(120))
