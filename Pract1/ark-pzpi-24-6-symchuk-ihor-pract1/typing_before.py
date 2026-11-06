def save(rows, path):
    with open(path, "w") as f:
        for row in rows:
            f.write(row["date"] + "," + str(row["kwh"]) + "\n")
