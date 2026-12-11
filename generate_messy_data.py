"""Creates a deliberately messy orders file: input/raw_orders.csv"""
import numpy as np, pandas as pd
rng = np.random.default_rng(5)
n = 3000
cities = ["Chennai", "chennai ", "CHENNAI", "Madras", "Bengaluru", "bangalore", "Bangalore ", "Mumbai", "mumbai", "Delhi", "New Delhi", "delhi ", "Hyderabad", "hyd", "Pune", "Kolkata"]
cats = {"Electronics": ["Electronics", "electronics", "Electronic", "ELECTRONICS"], "Clothing": ["Clothing", "clothing", "Clothes", "Apparel"],
        "Groceries": ["Groceries", "grocery", "Groceries ", "GROCERIES"], "Furniture": ["Furniture", "furniture", "Furnitures"], "Sports": ["Sports", "sport", "Sports "]}
base = {"Electronics": 15000, "Clothing": 1800, "Groceries": 700, "Furniture": 9000, "Sports": 2500}
first = ["aarav", "Priya", "KAVYA", "rohan", "Sneha", "arjun", "Divya", "Karthik", "meera", "Vikram", "Anita", "SURESH"]
last = ["Sharma", "iyer", "Reddy", "KUMAR", "Nair", "patel", "Singh", "Menon"]
rows = []
for i in range(n):
    c = rng.choice(list(cats)); d = pd.Timestamp("2025-01-01") + pd.Timedelta(days=int(rng.integers(0, 365)))
    fmt = rng.choice(["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%m-%d-%Y", "%d.%m.%Y"], p=[.4, .3, .15, .05, .1])
    nm = f"{rng.choice(first)} {rng.choice(last)}"; price = base[c] * rng.uniform(.8, 1.3)
    pr = rng.choice([f"{price:.2f}", f"₹{price:,.0f}", f"Rs. {price:,.0f}", f"{price:,.2f}"], p=[.5, .2, .15, .15])
    rows.append(dict(order_id=f"ORD{5000+i}", order_date=d.strftime(fmt), customer_name=("  " + nm + " ") if rng.random() < .2 else nm,
                     email=f"{nm.lower().replace(' ', '.')}@{rng.choice(['gmail.com', 'yahoo.com', 'outlook.com'])}" if rng.random() > .08 else rng.choice(["not_an_email", "abc@", "N/A", ""]),
                     phone=rng.choice([f"9{rng.integers(10**8, 10**9)}", f"+91-9{rng.integers(10**8, 10**9)}", f"98{rng.integers(10**3, 10**4)} {rng.integers(10**5, 10**6)}"]),
                     city=rng.choice(cities), category=rng.choice(cats[c]), quantity=int(rng.choice([1, 1, 1, 2, 2, 3, 4, 5])), unit_price=pr,
                     status=rng.choice(["Delivered", "delivered", "DELIVERED", "Shipped", "shipped", "Cancelled", "cancelled", "Returned", "Pending"], p=[.3, .15, .05, .12, .05, .1, .03, .08, .12])))
df = pd.DataFrame(rows)
df = df.astype(object)
blanks = [None, "N/A", "", "null"]
for k, (col, frac) in enumerate([("quantity", .04), ("unit_price", .03), ("city", .04), ("customer_name", .02), ("order_date", .01), ("category", .02)]):
    idx = df.sample(frac=frac, random_state=100 + k).index
    df.loc[idx, col] = [blanks[j] for j in rng.integers(0, len(blanks), len(idx))]
df.loc[df.sample(30, random_state=1).index, "quantity"] = -1                       # sign errors
df.loc[df.sample(8, random_state=2).index, "unit_price"] = "999999"                # extreme outliers
df = pd.concat([df, df.sample(120, random_state=9)]).sample(frac=1, random_state=4)  # duplicates
df.to_csv("input/raw_orders.csv", index=False); print(df.shape)
