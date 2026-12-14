# SPDX-License-Identifier: Apache-2.0

import csv
import re
import subprocess
import shutil
from pathlib import Path
from collections import Counter

RUNS = 30

modules = {
    "semaphore": ("SEM", ["5-7", "5-8", "5-10", "5-11", "5-14"]),
    "mutex": ("MTX", ["6-1", "6-6", "6-8", "6-11", "6-12"]),
    "scheduler": ("SCH", ["2-4", "2-8", "2-9", "2-12", "2-13"]),
}

trials = []
runs = []

def save_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

for module, (prefix, uids) in modules.items():
    directory = Path("results") / module
    binary = Path(f"build/{module}/zephyr/zephyr.exe").resolve()

    shutil.copy2(
        f"build/{module}/zephyr/.config",
        directory / "build_config.txt"
    )

    print(f"Running {module}: {RUNS} iterations", flush=True)

    expected = {
        f"TC-{prefix}-{i:02d}": f"ZEP-SRS-{uid}"
        for i, uid in enumerate(uids, 1)
    }

    for iteration in range(1, RUNS + 1):
        log = directory / f"run_{iteration:03d}.log"
        status = directory / f"run_{iteration:03d}_status.txt"

        if log.exists() and status.exists():
            output = log.read_text()
            exit_code = int(status.read_text().strip().split()[-1])
        else:
            try:
                proc = subprocess.run(
                    [str(binary)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=15
                )
                output = proc.stdout
                exit_code = proc.returncode

            except subprocess.TimeoutExpired as e:
                output = e.stdout or ""
                if isinstance(output, bytes):
                    output = output.decode(errors="replace")
                exit_code = 124

            log.write_text(output)
            status.write_text(
                f"Execution exit code: {exit_code}\n"
            )

        observations = {}
        results = {}

        for line in output.splitlines():
            line = line.strip()

            if line.startswith("OBS,"):
                _, test, detail = line.split(",", 2)
                observations.setdefault(test, []).append(detail)

            elif line.startswith("RESULT,"):
                _, test, uid, result = line.split(",", 3)
                results.setdefault(test, []).append((uid, result))

        valid = (
            set(results) == set(expected)
            and set(observations) == set(expected)
            and all(
                len(results[t]) == 1
                and len(observations[t]) == 1
                and results[t][0][0] == expected[t]
                and results[t][0][1] in ("PASS", "FAIL")
                for t in expected
            )
        )

        passed = sum(
            v[0][1] == "PASS"
            for v in results.values() if len(v) == 1
        )

        failed = sum(
            v[0][1] == "FAIL"
            for v in results.values() if len(v) == 1
        )

        summaries = re.findall(
            r"^SUMMARY,passed=(\d+),failed=(\d+),total=(\d+)",
            output, re.M
        )

        valid = (
            valid
            and summaries == [(str(passed), str(failed), "5")]
            and passed + failed == 5
            and exit_code == (0 if failed == 0 else 1)
        )

        runs.append({
            "Module": module,
            "Run": iteration,
            "Exit_Code": exit_code,
            "Valid_Run": "YES" if valid else "NO",
            "Passed": passed,
            "Failed": failed,
            "Log": str(log),
        })

        for test, uid in expected.items():
            observed = results.get(test, [])

            result = (
                observed[0][1]
                if valid and len(observed) == 1
                else "INVALID"
            )

            trials.append({
                "Module": module,
                "Run": iteration,
                "Test_ID": test,
                "Requirement_UID": uid,
                "Result": result,
                "Observation": " | ".join(
                    observations.get(test, [])
                ),
                "Log": str(log),
            })

summary = []

for test in dict.fromkeys(r["Test_ID"] for r in trials):
    rows = [r for r in trials if r["Test_ID"] == test]

    counts = Counter(r["Result"] for r in rows)

    variants = len(set(
        r["Observation"] for r in rows
        if r["Result"] == "PASS"
    ))

    summary.append({
        "Module": rows[0]["Module"],
        "Test_ID": test,
        "Requirement_UID": rows[0]["Requirement_UID"],
        "Trials": len(rows),
        "Pass": counts["PASS"],
        "Fail": counts["FAIL"],
        "Invalid": counts["INVALID"],
        "Pass_Rate_pct": round(
            100 * counts["PASS"] / len(rows), 2
        ),
        "Passing_Observation_Variants": variants,
    })

save_csv("results/verification_trials.csv", trials)
save_csv("results/verification_runs.csv", runs)
save_csv("results/verification_summary.csv", summary)

print("\n========== VERIFICATION SUMMARY ==========")

for r in summary:
    print(
        f"{r['Test_ID']} | {r['Requirement_UID']} | "
        f"PASS={r['Pass']}/{r['Trials']} | "
        f"FAIL={r['Fail']} | INVALID={r['Invalid']} | "
        f"OBS variants={r['Passing_Observation_Variants']}"
    )

counts = Counter(r["Result"] for r in trials)

print("\n========== OVERALL RESULTS ==========")
print(f"Program executions: {len(runs)}")
print(f"Valid executions: {sum(r['Valid_Run'] == 'YES' for r in runs)}")
print(f"Test case executions: {len(trials)}")
print(f"Passed: {counts['PASS']}")
print(f"Failed: {counts['FAIL']}")
print(f"Invalid: {counts['INVALID']}")
print(f"Overall pass rate: {100*counts['PASS']/len(trials):.2f}%")
print("Raw logs and CSV results saved.")
