# SPDX-License-Identifier: Apache-2.0

import csv
import textwrap
from pathlib import Path
from collections import Counter
from xml.sax.saxutils import escape

OUT = Path("figures")
OUT.mkdir(exist_ok=True)

BLUE = "#315B86"
GREEN = "#287D65"
LIGHT = "#EEF4F9"
GRAY = "#64748B"
DARK = "#172B40"
ORANGE = "#C17A36"

def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

functions = read("analysis/functional_decomposition.csv")
matrix = read("analysis/verified_traceability_matrix.csv")
baseline = read("results/verification_trials.csv")
variant = read("results/tick_sensitivity/tick1000_trials.csv")
timing = read("results/tick_sensitivity/timing_comparison.csv")

class Figure:
    def __init__(self, title, subtitle, height=500):
        self.width = 1200
        self.height = height
        self.items = []
        self.rect(0, 0, 1200, height, "#FFFFFF")
        self.text(35, 45, title, 27, bold=True)
        self.text(35, 75, subtitle, 15, GRAY)

    def rect(self, x, y, w, h, fill,
             stroke="none", radius=0):
        self.items.append(
            f'<rect x="{x}" y="{y}" width="{w}" '
            f'height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}"/>'
        )

    def text(self, x, y, value, size=16,
             color=DARK, bold=False, anchor="start"):
        weight = "700" if bold else "400"
        self.items.append(
            f'<text x="{x}" y="{y}" font-size="{size}" '
            f'fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}">'
            f'{escape(str(value))}</text>'
        )

    def line(self, x1, y1, x2, y2,
             color=GRAY, width=2, dash=""):
        self.items.append(
            f'<line x1="{x1}" y1="{y1}" '
            f'x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{width}" '
            f'stroke-dasharray="{dash}"/>'
        )

    def arrow(self, x1, y, x2):
        self.line(x1, y, x2, y, BLUE, 2)
        self.line(x2-8, y-5, x2, y, BLUE, 2)
        self.line(x2-8, y+5, x2, y, BLUE, 2)

    def wrapped(self, x, y, value, chars=32,
                size=15, spacing=19):
        for i, line in enumerate(
            textwrap.wrap(value, width=chars)
        ):
            self.text(x, y+i*spacing, line, size)

    def save(self, name):
        content = "\n".join(self.items)

        path = OUT / name

        path.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}" '
            f'font-family="Arial, Helvetica, sans-serif">'
            f'\n{content}\n</svg>',
            encoding="utf-8"
        )

        print(f"Generated: {path}")

def observation(test):
    row = next(
        r for r in baseline
        if r["Test_ID"] == test and r["Result"] == "PASS"
    )

    return dict(
        part.split("=", 1)
        for part in row["Observation"].split(",")
    )

# Figure 1: Functional decomposition
f = Figure(
    "Functional Architecture of the Selected Zephyr Subsystem",
    "Requirements-derived model | 19 functional nodes",
    730
)

f.rect(350, 105, 500, 65, BLUE, radius=8)
f.text(600, 131, "F0", 17, "#FFFFFF", True, "middle")
f.text(
    600, 153, "Thread Execution and Synchronization",
    19, "#FFFFFF", True, "middle"
)

f.line(600, 170, 600, 190)
f.line(210, 190, 990, 190)

for i, group in enumerate(["F1", "F2", "F3"]):
    x = 30 + i*390
    cx = x+180

    parent = next(
        r for r in functions if r["Function_ID"] == group
    )

    f.line(cx, 190, cx, 210)
    f.rect(x, 210, 360, 65, BLUE, radius=6)
    f.text(cx, 235, group, 16, "#FFFFFF", True, "middle")
    f.text(
        cx, 258, parent["Function"],
        16, "#FFFFFF", True, "middle"
    )

    children = [
        r for r in functions if r["Parent_ID"] == group
    ]

    for j, child in enumerate(children):
        y = 292+j*80

        f.rect(x, y, 360, 72, LIGHT, "#CFDCE8", 5)
        f.text(
            x+12, y+20,
            child["Function_ID"]+"  "+child["Requirement_UID"],
            13, BLUE, True
        )
        f.wrapped(x+12, y+42, child["Function"], 40, 15)

f.save("01_functional_architecture.svg")

# Figure 2: Traceability chain
f = Figure(
    "Requirements-to-Evidence Traceability",
    "Selected subsystem | Zephyr v4.2.0",
    355
)

stages = [
    ("Requirements", "15 software requirements"),
    ("Functions", "15 leaf mappings"),
    ("Implementation", "3 kernel components"),
    ("Verification", "15 requirement-based tests"),
    ("Evidence", f"{len(baseline)+len(variant)} test executions"),
]

for i, (title, detail) in enumerate(stages):
    x = 28+i*235

    f.rect(x, 125, 205, 120, LIGHT, "#CFDCE8", 8)
    f.text(x+102, 160, title, 18, BLUE, True, "middle")

    for j, line in enumerate(textwrap.wrap(detail, 24)):
        f.text(
            x+102, 192+j*20, line,
            15, DARK, False, "middle"
        )

    if i < len(stages)-1:
        f.arrow(x+208, 185, x+230)

f.text(
    35, 295,
    "Scope: selected requirements and tested configurations; "
    "not a certification claim.",
    15, GRAY
)

f.save("02_requirements_traceability.svg")

# Figure 3: Experimental verification results
f = Figure(
    "Requirement-Based Experimental Verification",
    "Test case executions by component and configuration",
    460
)

f.text(340, 118, "100 Hz baseline", 18, BLUE, True)
f.text(785, 118, "1000 Hz variant", 18, GREEN, True)

for i, module in enumerate(
    ["scheduler", "mutex", "semaphore"]
):
    y = 150+i*82
    f.text(35, y+27, module.title(), 20, bold=True)

    for x, data, color in [
        (340, baseline, BLUE),
        (785, variant, GREEN)
    ]:
        rows = [r for r in data if r["Module"] == module]
        counts = Counter(r["Result"] for r in rows)

        if not rows:
            f.rect(x, y, 350, 48, "#F1F5F9", radius=5)
            f.text(x+175, y+30, "Not evaluated",
                   16, GRAY, False, "middle")
        else:
            f.rect(x, y, 350, 48, "#E2E8F0", radius=5)
            f.rect(
                x, y, 350*counts["PASS"]/len(rows),
                48, color, radius=5
            )

            f.text(
                x+175, y+30,
                f'{counts["PASS"]}/{len(rows)} PASS',
                17, "#FFFFFF", True, "middle"
            )

total = baseline+variant
passed = sum(r["Result"] == "PASS" for r in total)

f.text(
    35, 425,
    f"Total: {passed}/{len(total)} passing test executions.",
    20, GREEN, True
)

f.save("03_verification_results.svg")

# Figure 4: Tick sensitivity
f = Figure(
    "Clock Tick Frequency and Timeout Overrun",
    "Requested timeout: 100 ms | 30 samples per test and configuration",
    475
)

rows = [
    r for r in timing
    if r["Test_ID"] in ["TC-SEM-03", "TC-MTX-03"]
]

maximum = max(float(r["Timeout_Overrun_ms"]) for r in rows)
scale = 700/maximum

for i, row in enumerate(rows):
    y = 120+i*72
    hz = int(row["Tick_Hz"])
    value = float(row["Timeout_Overrun_ms"])

    name = (
        "Semaphore" if row["Test_ID"] == "TC-SEM-03"
        else "Mutex"
    )

    color = BLUE if hz == 100 else GREEN

    f.text(35, y+25, f"{name} ({hz} Hz)", 17, bold=True)
    f.rect(310, y, value*scale, 40, color, radius=5)

    f.text(
        322+value*scale, y+25,
        f"{value:g} ms",
        17, color, True
    )

f.text(
    35, 440,
    "Observed overrun fell from 10 ms to 1 ms "
    "when the configured tick frequency increased tenfold.",
    17, DARK, True
)

f.save("04_tick_sensitivity.svg")

# Figure 5: Priority inheritance
obs = observation("TC-MTX-05")

keys = [
    "original", "first_inherited",
    "second_inherited", "held", "restored"
]

values = [int(obs[k]) for k in keys]

labels = [
    "Initial", "Waiter A",
    "Waiter B", "While held", "After release"
]

f = Figure(
    "Observed Mutex Priority Inheritance",
    "TC-MTX-05 | Lower numerical priority means higher scheduling priority",
    485
)

for priority in range(1, 6):
    y = 125+(priority-1)*58
    f.text(80, y+5, priority, 16, GRAY, False, "middle")
    f.line(105, y, 1135, y, "#DCE3EB", 1)

points = [
    (150+i*235, 125+(value-1)*58)
    for i, value in enumerate(values)
]

for i in range(len(points)-1):
    f.line(*points[i], *points[i+1], BLUE, 3, "8 4")

for i, (x, y) in enumerate(points):
    f.rect(x-9, y-9, 18, 18, GREEN, radius=9)
    f.text(
        x, y-17, values[i], 20, GREEN,
        True, "middle"
    )
    f.text(x, 397, labels[i], 17, DARK, True, "middle")

f.text(
    35, 450,
    "Discrete priority observations; connecting segments "
    "do not represent measured transition durations.",
    15, GRAY
)

f.save("05_priority_inheritance.svg")

# Figure 6: Scheduler preemption
obs = observation("TC-SCH-03")

f = Figure(
    "Observed Higher-Priority Thread Preemption",
    "TC-SCH-03 | Execution order rather than physical timing",
    375
)

f.text(35, 155, "Main thread", 18, bold=True)
f.text(35, 178, "Priority 5", 15, GRAY)
f.text(35, 250, "High-priority thread", 18, bold=True)
f.text(35, 273, "Priority 1", 15, GRAY)

events = [
    (275, 130, BLUE, "Main before event", obs["main_before"]),
    (575, 225, GREEN, "High-priority execution", obs["high_thread"]),
    (875, 130, BLUE, "Main resumes", obs["main_after"])
]

for x, y, color, label, order in events:
    f.rect(x, y, 270, 65, color, radius=6)
    f.text(
        x+135, y+25, f"Sequence {order}",
        18, "#FFFFFF", True, "middle"
    )
    f.text(
        x+135, y+48, label,
        14, "#FFFFFF", False, "middle"
    )

f.line(545, 163, 575, 258, BLUE, 2, "5 4")
f.line(845, 258, 875, 163, BLUE, 2, "5 4")

f.text(
    35, 340,
    "The higher-priority thread executed before "
    "the main thread continued after semaphore release.",
    16, DARK, True
)

f.save("06_scheduler_preemption.svg")

print("\nAll six report figures generated.")
