"""Generate synthetic telemetry and train or use a latency regression model."""
import argparse
import csv
import json
import random
from pathlib import Path

FEATURES = ('cpu_load', 'queue_size', 'network_load', 'threads')


def generate(path, rows, seed):
    rng = random.Random(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['sample_id', *FEATURES, 'latency_ns'])
        for i in range(rows):
            cpu, queue, network, threads = rng.randint(20, 95), rng.randint(50, 5000), rng.randint(1000, 50000), rng.choice((4, 8, 16))
            latency = 50000 + cpu * 2000 + queue * 50 + network * 2 + threads * 1000 + rng.randint(-10000, 10000)
            writer.writerow([i, cpu, queue, network, threads, latency])


def solve(matrix, vector):
    """Gaussian elimination with pivoting for the small normal equation system."""
    a = [list(row) + [value] for row, value in zip(matrix, vector)]
    n = len(a)
    for col in range(n):
        pivot = max(range(col, n), key=lambda i: abs(a[i][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise ValueError('Singular training data; use varied feature values.')
        a[col], a[pivot] = a[pivot], a[col]
        divisor = a[col][col]
        a[col] = [v / divisor for v in a[col]]
        for i in range(n):
            if i != col:
                factor = a[i][col]
                a[i] = [x - factor * y for x, y in zip(a[i], a[col])]
    return [row[-1] for row in a]


def fit(rows):
    if len(rows) < 10:
        raise ValueError('At least 10 rows are required.')
    train, test = rows[:int(len(rows) * .8)], rows[int(len(rows) * .8):]
    x = [[1.0, *(float(row[f]) for f in FEATURES)] for row in train]
    y = [float(row['latency_ns']) for row in train]
    size = len(FEATURES) + 1
    gram = [[sum(v[i] * v[j] for v in x) for j in range(size)] for i in range(size)]
    rhs = [sum(v[i] * target for v, target in zip(x, y)) for i in range(size)]
    coefficients = solve(gram, rhs)
    mae = sum(abs(predict(coefficients, [float(row[f]) for f in FEATURES]) - float(row['latency_ns'])) for row in test) / len(test)
    return {'format': 'linear-v1', 'features': list(FEATURES), 'coefficients': coefficients, 'test_mae_ns': mae}


def predict(coefficients, values):
    return coefficients[0] + sum(c * v for c, v in zip(coefficients[1:], values))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    gen = sub.add_parser('generate')
    gen.add_argument('--output', type=Path, required=True)
    gen.add_argument('--rows', type=int, default=10000)
    gen.add_argument('--seed', type=int, default=42)
    train = sub.add_parser('train')
    train.add_argument('--input', type=Path, required=True)
    train.add_argument('--model', type=Path, required=True)
    infer = sub.add_parser('predict')
    infer.add_argument('--model', type=Path, required=True)
    for feature in FEATURES:
        infer.add_argument('--' + feature.replace('_', '-'), type=float, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'generate':
            if args.rows < 1:
                raise ValueError('rows must be positive')
            generate(args.output, args.rows, args.seed)
        elif args.command == 'train':
            with args.input.open(newline='', encoding='utf-8') as stream:
                model = fit(list(csv.DictReader(stream)))
            args.model.parent.mkdir(parents=True, exist_ok=True)
            args.model.write_text(json.dumps(model, indent=2) + '\n', encoding='utf-8')
            print(f"Holdout MAE: {model['test_mae_ns']:.2f} ns")
        else:
            model = json.loads(args.model.read_text(encoding='utf-8'))
            if model['format'] != 'linear-v1' or model['features'] != list(FEATURES) or len(model['coefficients']) != 5:
                raise ValueError('Unsupported model format')
            values = [getattr(args, f) for f in FEATURES]
            if not all(__import__('math').isfinite(v) for v in values):
                raise ValueError('Features must be finite')
            print(json.dumps({'predicted_latency_ns': predict(model['coefficients'], values)}))
    except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
