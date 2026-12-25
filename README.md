# HFT Digital Twin

![Language distribution: Python 76.7%, C++ 11.6%, Rust 11.6%](docs/languages.svg)

Language distribution is a snapshot of the [GitHub language statistics](https://api.github.com/repos/Ay123-bit/hft-digital-twin-/languages), measured by code bytes.

A reproducible, offline market-depth simulation and performance comparison for engineering teams. The twin replays synthetic price-level updates through equivalent Rust and C++ books. Python orchestrates benchmarks and trains a small latency regression model on synthetic telemetry.

**Scope** — This is an engineering prototype. It has no exchange connectivity, order routing, execution, risk controls or production guarantees. The latency model is trained on generated data and has no demonstrated predictive validity for a real trading system.

## Languages and components

| Language | Location | Purpose |
|---|---|---|
| Rust | `rust-engine/` | Ordered market-depth book and timed replay |
| C++17 | `cpp-engine/` | Equivalent ordered book and timed replay |
| Python 3.10+ | `tools/` | Build orchestration, measurement and telemetry model |
| YAML | `.github/workflows/` | Automated validation |

## Quick start

Install Python 3.10+, stable Rust with Cargo, and either g++ or clang++ with C++17 support. On Windows, Rust also needs the linker for its selected target. The default MSVC target requires Microsoft C++ Build Tools. A GNU Rust target can be used with a compatible MinGW toolchain.

From the repository root run

```sh
python tools/benchmark.py --events 1000000 --runs 5 --seed 42
python -m unittest discover -s tests -v
cargo test --manifest-path rust-engine/Cargo.toml
```

The benchmark builds optimized binaries under `build/`, performs one warm-up and alternates engine order for the measured runs. It checks the checksum on every run and writes samples, medians, compiler versions and platform details to `benchmarks/results.json`. Use `--output PATH` to change the destination. Compare results on the same machine under similar load. The timed region includes synthetic event generation, book updates and checksum calculation. It measures whole-run throughput, **not** per-order latency or exchange performance. Results depend on compiler, hardware and system load.

Run either engine directly after building

```sh
build/rust/release/hft-twin-engine 10000 42
build/cpp-engine 10000 42
```

On Windows append `.exe` to the binary names. Arguments are event count and unsigned 64-bit seed. Each engine prints one JSON object. The checksum is emitted as a string to preserve 64-bit precision in JSON consumers.

## Telemetry workflow

```sh
python tools/telemetry.py generate --output data/telemetry.csv --rows 10000 --seed 42
python tools/telemetry.py train --input data/telemetry.csv --model models/latency.json
python tools/telemetry.py predict --model models/latency.json --cpu-load 70 --queue-size 3000 --network-load 35000 --threads 8
```

The CSV contains `sample_id`, `cpu_load`, `queue_size`, `network_load`, `threads` and `latency_ns`. Training uses the first 80% of rows and reports mean absolute error on the remainder. The model is multivariate linear regression implemented with the Python standard library. The generated target follows a synthetic linear formula with noise, so its error is an example only. For real telemetry, validate units, feature availability and chronological splits against the intended deployment before using predictions.

An optional XGBoost pipeline is also available. Install its dependencies in a virtual environment, then train and load the native JSON model

```sh
python -m pip install -r requirements-xgboost.txt
python tools/xgboost_model.py train --input data/telemetry.csv --model models/xgboost.json
python tools/xgboost_model.py predict --model models/xgboost.json --cpu-load 70 --queue-size 3000 --network-load 35000 --threads 8
```

## Simulation semantics

### Recorded scenario analysis

```sh
python tools/replay.py --input examples/depth.csv
python tools/replay.py --input examples/depth.csv --output build/scenario.json
```

Supply a CSV with `timestamp_ns,side,price_ticks,quantity,action`. Sides are `bid` or `ask`, and actions are `add` or `remove`. Timestamps must be nondecreasing and quantities and prices must be positive integers. The report includes spread range, crossed-book events and removals clipped to available depth. This Python reference replay is separate from the synthetic Rust/C++ throughput benchmark. It does not simulate execution or wall-clock timing.

The deterministic 64-bit generator selects a side, integer price level, quantity and whether to add or remove quantity. Removal clamps at zero and empty levels are deleted. Prices are integer ticks. The best bid and ask plus updated level quantity contribute to a wrapping checksum. This is an aggregated depth model, with no order IDs, queue priority, matching or fills. The checksum is a regression check, not proof of full equivalence.

## Adoption and limitations

For internal evaluation, run the CI checks and collect benchmarks on the target hardware. Before any production integration, define the feed schema and units, add deterministic recorded-feed replay and exchange-specific validation, establish operational monitoring and access controls, and obtain security and model-risk review. This repository does not connect to a trading venue.

The original combined source listing is preserved in `docs/legacy-source.txt` for reference. Its historical benchmark numbers were not reproducible from the repository and are not used as current results.
