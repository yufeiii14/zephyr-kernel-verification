# SPDX-License-Identifier: Apache-2.0

import csv
import re
from pathlib import Path

root = Path("requirements/reqmgmt/docs")

selected = {
    "system_requirements/index.sdoc": [
        "ZEP-SYRS-12",
        "ZEP-SYRS-13",
        "ZEP-SYRS-14",
        "ZEP-SYRS-15",
        "ZEP-SYRS-16",
        "ZEP-SYRS-17",
    ],
    "software_requirements/thread_scheduling.sdoc": [
        "ZEP-SRS-2-4",
        "ZEP-SRS-2-8",
        "ZEP-SRS-2-9",
        "ZEP-SRS-2-12",
        "ZEP-SRS-2-13",
    ],
    "software_requirements/mutex.sdoc": [
        "ZEP-SRS-6-1",
        "ZEP-SRS-6-6",
        "ZEP-SRS-6-8",
        "ZEP-SRS-6-11",
        "ZEP-SRS-6-12",
    ],
    "software_requirements/semaphore.sdoc": [
        "ZEP-SRS-5-7",
        "ZEP-SRS-5-8",
        "ZEP-SRS-5-10",
        "ZEP-SRS-5-11",
        "ZEP-SRS-5-14",
    ],
}

def field(block, name):
    match = re.search(
        rf"^{name}:\s*(.+)$", block, re.M
    )
    return match.group(1).strip() if match else ""

rows = []

for filename, ids in selected.items():
    text = (root / filename).read_text()
    blocks = text.split("[REQUIREMENT]")[1:]
    records = {}

    for block in blocks:
        uid = field(block, "UID")
        if uid not in ids:
            continue

        statement = re.search(
            r"^STATEMENT: >>>\s*\n(.*?)\n<<<",
            block, re.M | re.S
        )

        if not statement:
            raise ValueError(f"Missing statement: {uid}")

        parents = re.findall(
            r"- TYPE: Parent\s*\n\s*VALUE: (\S+)",
            block
        )

        records[uid] = {
            "UID": uid,
            "Level": "System" if "SYRS" in uid else "Software",
            "Status": field(block, "STATUS"),
            "Type": field(block, "TYPE"),
            "Component": field(block, "COMPONENT"),
            "Title": field(block, "TITLE"),
            "Statement": " ".join(statement.group(1).split()),
            "Parent_UIDs": "; ".join(parents),
            "Scope": "Reference" if uid == "ZEP-SYRS-12" else "Core",
            "Source": filename,
        }

    for uid in ids:
        if uid not in records:
            raise ValueError(f"Requirement not found: {uid}")
        rows.append(records[uid])

output = Path("requirements/requirements_baseline.csv")

with output.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print(f"Saved: {output}")
print(f"Total requirements: {len(rows)}")
print("Core system requirements: 5")
print("Reference system requirements: 1")
print("Core software requirements: 15")

for row in rows:
    print(row["UID"], "|", row["Status"], "|", row["Title"])
