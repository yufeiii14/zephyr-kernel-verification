# Reproduction Guide

## 1. Experimental Environment

The original experiments were conducted using:

- Ubuntu 26.04.1 LTS under WSL2
- Zephyr RTOS v4.2.0
- GCC 15.2.0
- CMake 4.2.3
- Ninja 1.13.2
- West 1.5.0
- Python 3.14.4
- Target: native_sim/native/64
- Toolchain: host

Zephyr source revision:

    413b789deb391d3a37d06b463288a5fe765ee57e

Requirements repository revision:

    713e8438dd5270534e08e19818376c46f250cf34

The original Zephyr source tree remained unmodified.

## 2. Reproduce the Data Analysis

From the repository root, run:

    python3 scripts/build_traceability_matrix.py
    python3 scripts/analyze_verification.py
    python3 scripts/generate_figures.py

These scripts regenerate the traceability matrices,
verification metrics, and six SVG figures from the
archived datasets.

This workflow has been tested in the standalone
repository without the original Zephyr workspace.

No third-party Python packages are required.

## 3. Prepare the Zephyr Environment

Follow the official Zephyr setup instructions:

https://docs.zephyrproject.org/4.2.0/develop/getting_started/index.html

Use Zephyr v4.2.0 at the recorded source revision,
with the dependencies required for native_sim.

Activate the configured Zephyr development environment
before building the applications.

## 4. Build the Baseline Applications

From the repository root, the intended build commands
are:

    export ZEPHYR_TOOLCHAIN_VARIANT=host

    west build -b native_sim/native/64 \
        experiments/scheduler -d build/scheduler

    west build -b native_sim/native/64 \
        experiments/mutex -d build/mutex

    west build -b native_sim/native/64 \
        experiments/semaphore -d build/semaphore

The baseline experiments use a kernel tick frequency
of 100 Hz. Compare the generated kernel configurations
against the archived build_config.txt files.

## 5. Build the 1000 Hz Applications

The alternative configuration is provided in:

    experiments/config/tick_1000.conf

Build the mutex and semaphore applications using
the additional configuration file:

    west build -b native_sim/native/64 \
        experiments/mutex -d build/mutex_tick1000 \
        -- -DEXTRA_CONF_FILE="$(pwd)/experiments/config/tick_1000.conf"

    west build -b native_sim/native/64 \
        experiments/semaphore -d build/semaphore_tick1000 \
        -- -DEXTRA_CONF_FILE="$(pwd)/experiments/config/tick_1000.conf"

The archived mutex configurations differ only in
CONFIG_SYS_CLOCK_TICKS_PER_SEC.

## 6. Execute the Experiments

The expected executable locations are:

    build/scheduler/zephyr/zephyr.exe
    build/mutex/zephyr/zephyr.exe
    build/semaphore/zephyr/zephyr.exe
    build/mutex_tick1000/zephyr/zephyr.exe
    build/semaphore_tick1000/zephyr/zephyr.exe

The original automation scripts are:

    scripts/run_verification_batch.py
    scripts/analyze_tick_sensitivity.py

Each script reuses existing run logs and status files
when available.

To perform fresh experiments, use a separate working
copy, preserve the archived results, and remove the
existing run logs and status records from that copy.

Before running the tick sensitivity script, copy
the newly generated .config files into the
corresponding tick_sensitivity result directories
as build_config.txt.

Run the baseline script before the tick sensitivity
script, since the latter uses the baseline trial dataset.

## 7. Requirements Extraction

The requirements extraction script expects the
upstream requirements repository at:

    requirements/reqmgmt/

Clone the upstream repository and check out the
recorded requirements revision before running:

    python3 scripts/extract_requirements.py

Upstream source:

https://github.com/zephyrproject-rtos/reqmgmt

The extracted requirements baseline is already included
in this repository.

## 8. Verification Scope

The original experiments produced:

- 90 baseline program executions
- 60 additional program executions at 1000 Hz
- 750 successful test case executions

The archived results represent the original experimental
environment. Newly compiled executables may differ
depending on the host environment and toolchain.

The standalone data analysis workflow has been verified.
The complete build and fresh execution workflow has
not been independently retested in the standalone
repository.

These experiments provide evidence for selected kernel
behaviors, not formal functional safety certification.
