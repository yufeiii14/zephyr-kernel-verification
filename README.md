# Zephyr RTOS: Kernel Verification and Functional Safety Analysis

## Overview

This project investigates the behavior of selected Zephyr RTOS kernel components through requirements traceability, source code analysis, and automated experimental verification.

The study focuses on thread scheduling, mutexes, and semaphores in Zephyr v4.2.0. It connects draft software requirements to kernel implementation paths and observable runtime behavior, with an additional investigation of how system clock configuration affects synchronization timing.

Developed as a graduate Systems Engineering project at NYU Tandon School of Engineering.

## Key Results

- Mapped 15 software requirements to 19 functional architecture nodes, kernel implementation paths, and verification evidence.
- Developed three C test applications covering scheduling, mutex synchronization, and semaphore synchronization.
- Automated 150 program executions and 750 test case executions using Python. All recorded tests passed.
- Reduced measured timeout overrun from 10 ms to 1 ms by increasing the kernel tick frequency from 100 Hz to 1000 Hz.
- Identified 10 potential safety risks and corresponding verification needs.

## Functional Architecture

The selected kernel functions are organized into three subsystems, each containing five lower-level functions associated with individual software requirements.

![Functional architecture](figures/01_functional_architecture.svg)

The functional decomposition is available in [functional_decomposition.csv](analysis/functional_decomposition.csv).

## Requirements Traceability

The verification workflow connects software requirements to functional elements, source code locations, test cases, and experimental results.

![Requirements traceability](figures/02_requirements_traceability.svg)

The analysis covers the following kernel source files:

| Component | Primary source file | Requirements |
|---|---|---:|
| Scheduler | kernel/sched.c | 5 |
| Mutex | kernel/mutex.c | 5 |
| Semaphore | kernel/sem.c | 5 |

Supporting implementation paths include priority queues, thread management, and kernel timeout services.

Analysis files:

- [Requirements baseline](requirements/requirements_baseline.csv)
- [Requirements traceability matrix](analysis/integrated_traceability_matrix.csv)
- [Verified traceability matrix](analysis/verified_traceability_matrix.csv)
- [Safety risk register](analysis/safety_risk_register.csv)

## Experimental Verification

Three independent C applications execute the actual Zephyr kernel on the native_sim platform.

### Scheduler

- Thread readiness
- Numerical priority ordering
- Thread preemption
- Highest-priority thread selection
- Equal-priority execution order

![Scheduler preemption](figures/06_scheduler_preemption.svg)

### Mutex

- Mutual exclusion
- Blocking and resource acquisition
- Acquisition timeout
- Ownership protection
- Priority inheritance

![Mutex priority inheritance](figures/05_priority_inheritance.svg)

### Semaphore

- Semaphore acquisition and count update
- Blocking and wakeup
- Acquisition timeout
- Nonblocking error handling
- Priority-based waiter selection

### Verification Results

| Configuration | Distinct test cases | Runs per case | Test executions | Passed |
|---|---:|---:|---:|---:|
| Baseline (100 Hz) | 15 | 30 | 450 | 450 |
| Tick sensitivity (1000 Hz) | 10 | 30 | 300 | 300 |
| Total | | | 750 | 750 |

![Verification results](figures/03_verification_results.svg)

The Python automation checks requirement identifiers, observation records, test outcomes, execution summaries, and process exit codes.

Raw execution logs and processed datasets are preserved in [results/](results/).

## Clock Tick Sensitivity

The mutex and semaphore applications were evaluated at two kernel tick frequencies while retaining the original application source code.

| Measurement | 100 Hz | 1000 Hz |
|---|---:|---:|
| Kernel tick period | 10 ms | 1 ms |
| Semaphore timeout | 110 ms | 101 ms |
| Mutex timeout | 110 ms | 101 ms |
| Timeout overrun | 10 ms | 1 ms |
| Mutex blocking time | 40 ms | 31 ms |

Both timeout tests requested a duration of 100 ms.

![Clock tick sensitivity](figures/04_tick_sensitivity.svg)

The measured timeout overrun decreased by 90%. Source code inspection identified an additional tick in Zephyr's relative-timeout calculation, consistent with the observed timing results.

All ten synchronization test cases passed under both configurations. Processor overhead and energy consumption were not measured.

Full timing data: [timing_comparison.csv](results/tick_sensitivity/timing_comparison.csv).

## Experimental Environment

| Parameter | Value |
|---|---|
| Zephyr version | v4.2.0 |
| Target | native_sim/native/64 |
| Host | Ubuntu 26.04.1 LTS, WSL2 |
| GCC | 15.2.0 |
| CMake | 4.2.3 |
| Ninja | 1.13.2 |
| West | 1.5.0 |
| Python | 3.14.4 |
| Maximum CPUs | 1 |
| Ready and wait queues | Simple |
| Preemptible priority levels | 8 |
| Main thread priority | 5 |
| Priority inheritance ceiling | -127 |
| Clock tick frequency | 100 Hz / 1000 Hz |

Zephyr source revision:

`413b789deb391d3a37d06b463288a5fe765ee57e`

Requirements repository revision:

`713e8438dd5270534e08e19818376c46f250cf34`

## Repository Structure

    requirements/    Requirements baseline and version information
    analysis/        Functional decomposition, traceability and risk analysis
    experiments/     C test applications and kernel configurations
    results/         Raw execution logs and processed experimental data
    scripts/         Python automation and analysis
    figures/         Generated SVG visualizations
    docs/            Reproduction and technical documentation

## Reproducing the Data Analysis

Run the following commands from the repository root:

    python3 scripts/build_traceability_matrix.py
    python3 scripts/analyze_verification.py
    python3 scripts/generate_figures.py

These scripts use the archived datasets to regenerate the traceability matrices, verification metrics, and six SVG figures.

All Python scripts use the standard library. No additional Python packages are required for the data analysis.

Running the kernel experiments separately requires a configured Zephyr v4.2.0 development environment and compiled native_sim applications.

See the [Reproduction Guide](docs/reproduction.md) for environment setup, build commands, and experimental execution details.

## Scope and Limitations

The experimental results apply to the selected single-core simulation configurations and draft software requirements.

Requirement traceability coverage is not equivalent to structural code coverage. Repeated successful tests do not establish system-wide reliability or compliance with IEC 61508 SIL 3.

Physical hardware validation, multicore scheduling, structural coverage analysis, and formal safety certification are outside the scope of this project.

## References

- [Zephyr RTOS v4.2.0 source code](https://github.com/zephyrproject-rtos/zephyr/tree/v4.2.0)
- [Zephyr Safety Overview](https://docs.zephyrproject.org/4.2.0/safety/safety_overview.html)
- [Zephyr Requirements Management Repository](https://github.com/zephyrproject-rtos/reqmgmt)
- [Zephyr Scheduling Documentation](https://docs.zephyrproject.org/4.2.0/kernel/services/scheduling/index.html)
- [Zephyr Native Simulator](https://docs.zephyrproject.org/4.2.0/boards/native/native_sim/doc/index.html)
- [Zephyr Kernel Timing](https://docs.zephyrproject.org/4.2.0/kernel/services/timing/clocks.html)
- [Priority Inheritance Protocols: An Approach to Real-Time Synchronization](https://doi.org/10.1109/12.57058)
- [NASA Systems Engineering Handbook, Rev. 2](https://ntrs.nasa.gov/citations/20170001761)
- IEC 61508-1:2010, Functional Safety, Part 1: General Requirements.

## License

The original project code is licensed under [Apache 2.0](LICENSE).
See [NOTICE](NOTICE) for attribution and upstream requirements
documentation.
