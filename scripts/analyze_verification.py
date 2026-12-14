# SPDX-License-Identifier: Apache-2.0

import csv
import statistics
from pathlib import Path
from collections import Counter

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def save_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

matrix = read_csv("analysis/integrated_traceability_matrix.csv")
summary = read_csv("results/verification_summary.csv")
trials = read_csv("results/verification_trials.csv")

assert len(matrix) == 15
assert len(summary) == 15
assert len(trials) == 450

by_uid = {r["Requirement_UID"]: r for r in summary}

assert set(by_uid) == {
    r["Requirement_UID"] for r in matrix
}

for row in matrix:
    uid = row["Requirement_UID"]
    result = by_uid[uid]

    selected = [
        r for r in trials
        if r["Requirement_UID"] == uid
    ]

    assert len(selected) == 30
    assert len({r["Run"] for r in selected}) == 30

    passed = sum(r["Result"] == "PASS" for r in selected)
    failed = sum(r["Result"] == "FAIL" for r in selected)
    invalid = sum(r["Result"] == "INVALID" for r in selected)

    assert passed == int(result["Pass"])
    assert failed == int(result["Fail"])
    assert invalid == int(result["Invalid"])

    row["Experimental_Verification"] = (
        "PASS_IN_TESTED_CONFIG"
        if passed == 30 else "REVIEW_REQUIRED"
    )

    row["Verification_Test_ID"] = result["Test_ID"]
    row["Verification_Trials"] = 30
    row["Verification_Passed"] = passed
    row["Verification_Failed"] = failed
    row["Verification_Invalid"] = invalid
    row["Verification_Pass_Rate_pct"] = result["Pass_Rate_pct"]
    row["Observation_Variants"] = result["Passing_Observation_Variants"]
    row["Observed_Behavior"] = selected[0]["Observation"]
    row["Evidence_Log"] = selected[0]["Log"]
    row["Evidence_Dataset"] = "results/verification_trials.csv"
    row["Verification_Platform"] = "native_sim/native/64"
    row["Zephyr_Version"] = "v4.2.0"

save_csv("analysis/verified_traceability_matrix.csv", matrix)

metrics = []

for test, field, requested in [
    ("TC-SEM-03", "elapsed_ms", 100),
    ("TC-MTX-03", "elapsed_ms", 100),
    ("TC-MTX-02", "wait_ms", None),
]:
    values = []

    for row in trials:
        if row["Test_ID"] != test:
            continue

        if row["Result"] != "PASS":
            continue

        observation = dict(
            part.split("=", 1)
            for part in row["Observation"].split(",")
        )

        values.append(float(observation[field]))

    assert len(values) == 30

    mean = statistics.mean(values)

    metrics.append({
        "Test_ID": test,
        "Metric": field,
        "Samples": len(values),
        "Requested_Timeout_ms": (
            requested if requested is not None else ""
        ),
        "Mean_ms": mean,
        "Min_ms": min(values),
        "Max_ms": max(values),
        "Sample_StdDev_ms": statistics.stdev(values),
        "Timeout_Overrun_ms": (
            mean - requested if requested is not None else ""
        ),
    })

save_csv("analysis/verification_metrics.csv", metrics)

print("========== FINAL TRACEABILITY ==========")
print(f"Requirements analyzed: {len(matrix)}")
print("Traceability status:", dict(Counter(
    r["Experimental_Verification"] for r in matrix
)))

print("\n========== TIMING METRICS ==========")

for r in metrics:
    print(
        f"{r['Test_ID']} | n={r['Samples']} | "
        f"mean={r['Mean_ms']} ms | "
        f"min={r['Min_ms']} ms | "
        f"max={r['Max_ms']} ms | "
        f"std={r['Sample_StdDev_ms']} ms"
    )

print("\nSaved: analysis/verified_traceability_matrix.csv")
print("Saved: analysis/verification_metrics.csv")
print("Consistency checks: PASSED")
