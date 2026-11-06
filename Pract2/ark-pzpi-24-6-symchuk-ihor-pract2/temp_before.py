def invoice_total(items):
    total = sum(item["price"] * item["qty"] for item in items)
    discount = total * 0.1 if total > 1000 else 0
    return total - discount


if __name__ == "__main__":
    print(invoice_total([{"price": 250.0, "qty": 2}, {"price": 400.0, "qty": 3}]))
