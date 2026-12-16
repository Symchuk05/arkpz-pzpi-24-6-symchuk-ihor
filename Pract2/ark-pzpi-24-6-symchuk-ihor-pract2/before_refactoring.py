def print_invoice(items):
    total = 0
    for item in items:
        total += item["price"] * item["qty"]
    discount = total * 0.1 if total > 1000 else 0
    final = total - discount
    print("Разом:", total)
    print("Знижка:", discount)
    print("До сплати:", final)
