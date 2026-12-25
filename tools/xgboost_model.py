"""Optional XGBoost training and inference for telemetry CSV files."""
import argparse
import csv
import json
import math
from pathlib import Path

from telemetry import FEATURES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    train = sub.add_parser('train')
    train.add_argument('--input', required=True, type=Path)
    train.add_argument('--model', required=True, type=Path)
    infer = sub.add_parser('predict')
    infer.add_argument('--model', required=True, type=Path)
    for feature in FEATURES:
        infer.add_argument('--' + feature.replace('_', '-'), required=True, type=float)
    args = parser.parse_args()
    try:
        import numpy as np
        import xgboost as xgb
    except ImportError:
        parser.error('Install optional dependencies with pip install -r requirements-xgboost.txt')
    try:
        if args.command == 'train':
            with args.input.open(newline='', encoding='utf-8') as stream:
                rows = list(csv.DictReader(stream))
            if len(rows) < 10 or args.model.suffix.lower() != '.json':
                raise ValueError('Need at least 10 rows and a .json model path')
            x = np.array([[float(row[f]) for f in FEATURES] for row in rows])
            y = np.array([float(row['latency_ns']) for row in rows])
            if not np.isfinite(x).all() or not np.isfinite(y).all():
                raise ValueError('Training values must be finite')
            split = int(len(rows) * .8)
            training = xgb.DMatrix(x[:split], label=y[:split], feature_names=list(FEATURES))
            validation = xgb.DMatrix(x[split:], feature_names=list(FEATURES))
            model = xgb.train({'objective': 'reg:squarederror', 'max_depth': 6,
                               'eta': .05, 'seed': 42, 'nthread': 2}, training, num_boost_round=200)
            mae = float(np.mean(np.abs(model.predict(validation) - y[split:])))
            args.model.parent.mkdir(parents=True, exist_ok=True)
            model.save_model(args.model)
            print(json.dumps({'test_mae_ns': mae}))
        else:
            values = [getattr(args, f) for f in FEATURES]
            if not all(math.isfinite(v) for v in values):
                raise ValueError('Features must be finite')
            model = xgb.Booster()
            model.load_model(args.model)
            if model.feature_names != list(FEATURES):
                raise ValueError('Model feature names do not match telemetry schema')
            prediction = model.predict(xgb.DMatrix(np.array([values]), feature_names=list(FEATURES)))
            print(json.dumps({'predicted_latency_ns': float(prediction[0])}))
    except (OSError, KeyError, ValueError, xgb.core.XGBoostError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
