# SPDX-License-Identifier: Apache-2.0

import csv
import re
import statistics
import subprocess
from pathlib import Path
from collections import Counter

root = Path("results/tick_sensitivity")
trials = []

with open("results/verification_trials.csv") as f:
    baseline = list(csv.DictReader(f))

for module in ["semaphore", "mutex"]:
    directory = root / module
    binary = Path(
        f"build/{module}_tick1000/zephyr/zephyr.exe"
    ).resolve()

    config = (directory / "build_config.txt").read_text()

    assert "CONFIG_SYS_CLOCK_TICKS_PER_SEC=1000\n" in config
    assert binary.exists()

    expected = {
        r["Test_ID"]: r["Requirement_UID"]
        for r in baseline if r["Module"] == module
    }

    assert len(expected) == 5

    for run in range(1, 31):
        log = directory / f"run_{run:03d}.log"
        status = directory / f"run_{run:03d}_status.txt"

        if log.exists() and status.exists():
            output = log.read_text()
            code = int(status.read_text().strip().split()[-1])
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
                code = proc.returncode

            except subprocess.TimeoutExpired as e:
                output = e.stdout or ""
                if isinstance(output, bytes):
                    output = output.decode(errors="replace")
                code = 124

            log.write_text(output)
            status.write_text(
                f"Execution exit code: {code}\n"
            )

        observed = re.findall(
            r"^OBS,([^,]+),(.+)$", output, re.M
        )

        results = re.findall(
            r"^RESULT,([^,]+),([^,]+),(PASS|FAIL)$",
            output, re.M
        )

        observations = dict(observed)

        outcomes = {
            test: (uid, result)
            for test, uid, result in results
        }

        passes = sum(r[2] == "PASS" for r in results)
        failures = sum(r[2] == "FAIL" for r in results)

        summaries = re.findall(
            r"^SUMMARY,passed=(\d+),failed=(\d+),total=(\d+)$",
            output, re.M
        )

        valid = (
            len(observed) == 5
            and len(results) == 5
            and set(observations) == set(expected)
            and set(outcomes) == set(expected)
            and all(
                outcomes[t][0] == expected[t]
                for t in expected
            )
            and summaries == [
                (str(passes), str(failures), "5")
            ]
            and code == (0 if failures == 0 else 1)
        )

        for test, uid in expected.items():
            trials.append({
                "Module": module,
                "Tick_Hz": 1000,
                "Run": run,
                "Test_ID": test,
                "Requirement_UID": uid,
                "Result": (
                    outcomes[test][1]
                    if valid else "INVALID"
                ),
                "Observation": observations.get(test, ""),
                "Log": str(log),
            })

    counts = Counter(
        r["Result"] for r in trials
        if r["Module"] == module
    )

    print(f"{module}: {dict(counts)}")

def save_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

save_csv(root / "tick1000_trials.csv", trials)

comparison = []

for test, field, requested in [
    ("TC-SEM-03", "elapsed_ms", 100),
    ("TC-MTX-03", "elapsed_ms", 100),
    ("TC-MTX-02", "wait_ms", None),
]:
    for frequency, dataset in [
        (100, baseline),
        (1000, trials),
    ]:
        selected = [
            r for r in dataset
            if r["Test_ID"] == test
            and r["Result"] == "PASS"
        ]

        values = []

        for row in selected:
            obs = dict(
                part.split("=", 1)
                for part in row["Observation"].split(",")
            )
            values.append(float(obs[field]))

        mean = statistics.mean(values) if values else None

        comparison.append({
            "Test_ID": test,
            "Tick_Hz": frequency,
            "Tick_Period_ms": 1000 / frequency,
            "Valid_Passing_Samples": len(values),
            "Requested_ms": requested,
            "Mean_ms": mean,
            "Min_ms": min(values) if values else None,
            "Max_ms": max(values) if values else None,
            "StdDev_ms": (
                statistics.stdev(values)
                if len(values) > 1 else None
            ),
            "Timeout_Overrun_ms": (
                mean - requested
                if mean is not None and requested is not None
                else None
            ),
        })

save_csv(root / "timing_comparison.csv", comparison)

print("\n========== TICK COMPARISON ==========")

for row in comparison:
    print(
        f"{row['Test_ID']} | "
        f"{row['Tick_Hz']} Hz | "
        f"n={row['Valid_Passing_Samples']} | "
        f"mean={row['Mean_ms']} ms | "
        f"std={row['StdDev_ms']} ms | "
        f"overrun={row['Timeout_Overrun_ms']}"
    )

print("\nAdditional test executions:", len(trials))
print("Results:", dict(Counter(r["Result"] for r in trials)))
print("Saved:", root / "timing_comparison.csv")
