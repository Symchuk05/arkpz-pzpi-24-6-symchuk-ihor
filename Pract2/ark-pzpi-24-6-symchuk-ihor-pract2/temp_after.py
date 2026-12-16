def subtotal(items: list[dict]) -> float:
    return sum(item["price"] * item["qty"] for item in items)


def discount(items: list[dict], threshold: float = 1000.0) -> float:
    return subtotal(items) * 0.1 if subtotal(items) > threshold else 0.0


def invoice_total(items: list[dict]) -> float:
    return subtotal(items) - discount(items)


if __name__ == "__main__":
    print(invoice_total([{"price": 250.0, "qty": 2}, {"price": 400.0, "qty": 3}]))
