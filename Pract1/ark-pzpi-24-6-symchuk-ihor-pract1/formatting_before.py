def tariff(kwh,price=4.32):
 if kwh>100: return kwh*price*0.9
 else: return kwh*price
print(tariff(120))
