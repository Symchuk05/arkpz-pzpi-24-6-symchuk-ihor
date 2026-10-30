def calculate_subtotal(items: list[dict]) -> float:
    return sum(item["price"] * item["qty"] for item in items)


def calculate_discount(subtotal: float, threshold: float = 1000.0) -> float:
    return subtotal * 0.1 if subtotal > threshold else 0.0


def print_invoice(items: list[dict]) -> None:
    subtotal = calculate_subtotal(items)
    discount = calculate_discount(subtotal)
    print("Разом:", subtotal)
    print("Знижка:", discount)
    print("До сплати:", subtotal - discount)
