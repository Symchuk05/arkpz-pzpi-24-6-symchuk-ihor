DISCOUNT_THRESHOLD = 1000.0
DISCOUNT_RATE = 0.9


def calculate_cost(price: float, quantity: int) -> float:
    cost = price * quantity
    if cost > DISCOUNT_THRESHOLD:
        return cost * DISCOUNT_RATE
    return cost
