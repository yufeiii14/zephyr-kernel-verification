# SPDX-License-Identifier: Apache-2.0

import csv
from pathlib import Path

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

baseline = read_csv("requirements/requirements_baseline.csv")
functions = read_csv("analysis/functional_decomposition.csv")

requirements = {
    r["UID"]: r for r in baseline if r["Level"] == "Software"
}

functional_map = {
    r["Requirement_UID"]: r for r in functions
    if r["Requirement_UID"]
}

trace = {}

for component in ["scheduler", "mutex", "semaphore"]:
    path = Path(f"analysis/{component}_traceability.csv")

    for row in read_csv(path):
        matches = [
            uid for uid in requirements
            if uid in [str(v).strip() for v in row.values()]
        ]

        assert len(matches) == 1, (path, row)
        uid = matches[0]
        assert uid not in trace, f"Duplicate: {uid}"
        trace[uid] = (component, row)

assert len(requirements) == 15
assert len(functional_map) == 15
assert set(requirements) == set(functional_map) == set(trace)

rows = []

for uid, req in requirements.items():
    func = functional_map[uid]
    component, evidence = trace[uid]

    row = {
        "Requirement_UID": uid,
        "Parent_System_Requirements": req["Parent_UIDs"],
        "Requirement_Status": req["Status"],
        "Requirement_Title": req["Title"],
        "Requirement_Statement": req["Statement"],
        "Function_ID": func["Function_ID"],
        "Parent_Function_ID": func["Parent_ID"],
        "Function": func["Function"],
        "Component": component,
    }

    row.update({
        f"Trace_{k}": v for k, v in evidence.items()
    })

    row["Experimental_Verification"] = "Pending"
    rows.append(row)

fields = list(dict.fromkeys(
    key for row in rows for key in row
))

output = Path("analysis/integrated_traceability_matrix.csv")

with output.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"Saved: {output}")
print(f"Software requirements: {len(requirements)}")
print(f"Functional nodes: {len(functions)}")
print(f"Requirement-to-function mappings: {len(functional_map)}")
print(f"Static traceability entries: {len(trace)}")
print(f"Traceability linkage coverage: {len(rows)/len(requirements):.1%}")
print("Experimental verification: Pending")
print("Consistency checks: PASSED")

for component in ["scheduler", "mutex", "semaphore"]:
    count = sum(r["Component"] == component for r in rows)
    print(f"{component}: {count} requirements")
