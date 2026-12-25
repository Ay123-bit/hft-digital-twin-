"""Build and compare identical synthetic replay workloads. Run from any directory."""
import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'


def run(command):
    return subprocess.run([str(x) for x in command], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout


def build_engines():
    cargo = shutil.which('cargo')
    candidates = [os.environ['CXX']] if os.environ.get('CXX') else (
        ['clang++', 'g++'] if sys.platform == 'win32' else ['g++', 'clang++'])
    compiler = None
    for name in candidates:
        if path := shutil.which(name):
            try:
                run([path, '--version'])
                compiler = path
                break
            except (OSError, subprocess.CalledProcessError):
                continue
    if not cargo or not compiler:
        raise RuntimeError('Install Rust/Cargo and g++ or clang++ to run both engines.')
    BUILD.mkdir(exist_ok=True)
    run([cargo, 'build', '--release', '--manifest-path', ROOT / 'rust-engine/Cargo.toml',
         '--target-dir', BUILD / 'rust'])
    suffix = '.exe' if sys.platform == 'win32' else ''
    cpp = BUILD / ('cpp-engine' + suffix)
    run([compiler, '-std=c++17', '-O3', '-Wall', '-Wextra', '-pedantic',
         ROOT / 'cpp-engine/main.cpp', '-o', cpp])
    return {'Rust': BUILD / 'rust' / 'release' / ('hft-twin-engine' + suffix), 'C++': cpp}, {
        'rust': run([cargo, '--version']).strip(), 'cpp': run([compiler, '--version']).splitlines()[0]}


def measure(executables, count, seed, repetitions):
    samples = {name: [] for name in executables}
    checksum = None
    for iteration in range(repetitions + 1):
        # Alternate order to reduce systematic ordering effects. First round is warm-up.
        names = list(executables)
        if iteration % 2:
            names.reverse()
        for name in names:
            row = json.loads(run([executables[name], count, seed]))
            if row['engine'] != name or row['events'] != count or row['seed'] != seed or row['elapsed_ns'] <= 0:
                raise ValueError(f'Invalid result from {name}: {row}')
            if checksum is None:
                checksum = row['checksum']
            if row['checksum'] != checksum:
                raise ValueError('Engine checksum mismatch; results are not comparable.')
            if iteration:
                samples[name].append(row['elapsed_ns'])
    return {'checksum': checksum, 'engines': {
        name: {'elapsed_ns_samples': values, 'median_elapsed_ns': statistics.median(values),
               'median_events_per_second': count * 1e9 / statistics.median(values)}
        for name, values in samples.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--events', type=int, default=1_000_000)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--runs', type=int, default=5)
    parser.add_argument('--output', type=Path, default=ROOT / 'benchmarks/results.json')
    args = parser.parse_args()
    if not 0 < args.events <= 2**64 - 1 or not 0 <= args.seed <= 2**64 - 1 or args.runs < 1:
        parser.error('events must be positive, seed must be u64, and runs must be positive')
    try:
        engines, versions = build_engines()
        result = measure(engines, args.events, args.seed, args.runs)
        result.update(events=args.events, seed=args.seed, runs=args.runs, warmup_runs=1,
                      platform=platform.platform(), machine=platform.machine(), compilers=versions,
                      workload='synthetic depth replay v1; generation and book updates timed')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'Benchmark failed: {exc}', file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            print(exc.stderr, file=sys.stderr)
        return 1
    for name, values in result['engines'].items():
        print(f"{name}: {values['median_events_per_second']:,.0f} events/s")
    print(f'Wrote {args.output}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
