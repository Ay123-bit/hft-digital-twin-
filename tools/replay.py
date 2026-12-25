"""Replay a recorded aggregate-depth CSV for offline scenario analysis."""
import argparse
import csv
import json
from pathlib import Path

FIELDS = ('timestamp_ns', 'side', 'price_ticks', 'quantity', 'action')


def replay(rows):
    book = {'bid': {}, 'ask': {}}
    last_time = -1
    count = clipped = crossed = 0
    min_spread = max_spread = None
    for line, row in enumerate(rows, start=2):
        try:
            timestamp = int(row['timestamp_ns'])
            price, quantity = int(row['price_ticks']), int(row['quantity'])
            side, action = row['side'], row['action']
            if timestamp < 0 or timestamp < last_time or price <= 0 or quantity <= 0:
                raise ValueError('timestamps must be ordered and values must be positive')
            if side not in book or action not in ('add', 'remove'):
                raise ValueError('side must be bid/ask and action must be add/remove')
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f'Invalid row {line}: {exc}') from exc
        last_time = timestamp
        levels = book[side]
        old = levels.get(price, 0)
        if action == 'remove' and quantity > old:
            clipped += 1
        new = old + quantity if action == 'add' else max(0, old - quantity)
        if new:
            levels[price] = new
        else:
            levels.pop(price, None)
        count += 1
        if book['bid'] and book['ask']:
            spread = min(book['ask']) - max(book['bid'])
            crossed += spread < 0
            min_spread = spread if min_spread is None else min(min_spread, spread)
            max_spread = spread if max_spread is None else max(max_spread, spread)
    return {'events': count, 'clipped_removals': clipped, 'crossed_book_events': crossed,
            'min_spread_ticks': min_spread, 'max_spread_ticks': max_spread,
            'best_bid_ticks': max(book['bid'], default=None),
            'best_ask_ticks': min(book['ask'], default=None),
            'bid_levels': len(book['bid']), 'ask_levels': len(book['ask'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        with args.input.open(newline='', encoding='utf-8-sig') as stream:
            reader = csv.DictReader(stream)
            if not set(FIELDS).issubset(reader.fieldnames or []):
                raise ValueError(f'Required columns: {", ".join(FIELDS)}')
            result = replay(reader)
        output = json.dumps(result, indent=2) + '\n'
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output, encoding='utf-8')
        else:
            print(output, end='')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
