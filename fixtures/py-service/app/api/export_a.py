def export_customers(rows, writer, clock):
    started = clock.now()
    writer.header(["id", "name", "email"])
    count = 0
    for row in rows:
        if row.deleted:
            continue
        values = [row.id, row.name.strip(), row.email.lower()]
        writer.write(values)
        count += 1
    writer.footer({"count": count, "seconds": clock.now() - started})
    return count
