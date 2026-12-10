"""Compute modified z-scores over a bounded input snapshot."""

import csv
from statistics import median

NULL = "__WAS_NULL__"

with open("input.csv", newline="", encoding="utf-8") as source:
    values = [float(row["value"]) for row in csv.DictReader(source) if row["value"] != NULL]
with open("parameters.csv", newline="", encoding="utf-8") as settings:
    threshold = float(next(csv.DictReader(settings))["threshold"])

if not values:
    raise ValueError("No numeric values")
center = median(values)
deviation = median(abs(value - center) for value in values)

with open("output.csv", "x", newline="", encoding="utf-8") as target:
    writer = csv.writer(target)
    writer.writerow(["value", "score", "outlier"])
    for value in values:
        if deviation == 0:
            writer.writerow([value, NULL, NULL])
        else:
            score = 0.6744897501960817 * (value - center) / deviation
            writer.writerow([value, score, abs(score) > threshold])
