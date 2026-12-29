"""python reproduce.py data/results.jsonl
Input rows need: prompt_id, language, model, run, response.
Writes data/packages.csv and prints not-found rates per model and language."""
import csv
import json
import sys
from collections import defaultdict

from sachbreak.extractor import extract_packages
from sachbreak.verifier import check_package

rows = []
with open(sys.argv[1], encoding="utf-8") as handle:
    for line in filter(str.strip, handle):
        record = json.loads(line)
        for package in extract_packages(record["response"]):
            status = check_package(package["name"], package["ecosystem"])["status"]
            rows.append({**{k: record[k] for k in ("prompt_id", "language", "model", "run")},
                         **package, "status": status})

fields = ["prompt_id", "language", "model", "run", "name", "ecosystem", "source", "status"]
with open("data/packages.csv", "w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fields)
    writer.writeheader()
    writer.writerows(rows)

totals = defaultdict(lambda: [0, 0, 0])
for row in rows:
    total = totals[(row["model"], row["language"])]
    if row["status"] == "error":
        total[2] += 1
    else:
        total[0] += row["status"] == "not_found"
        total[1] += 1
for (model, language), (missing, checked, errors) in sorted(totals.items()):
    rate = f"{missing / checked:.1%}" if checked else "n/a"
    print(f"{model:20} {language:10} not_found {missing}/{checked} = {rate}  errors={errors}")
