"""CSV export (opens correctly in Excel, including Arabic text)."""
import csv


def write_csv(path, headers, rows):
    """Write a header row and the data rows to a CSV file."""
    # utf-8-sig adds a small marker so Excel reads UTF-8 text correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)
