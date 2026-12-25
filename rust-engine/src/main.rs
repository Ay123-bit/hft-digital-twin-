use std::collections::BTreeMap;
use std::time::Instant;

#[derive(Default)]
struct Book {
    bids: BTreeMap<u32, u64>,
    asks: BTreeMap<u32, u64>,
    checksum: u64,
}

impl Book {
    fn apply(&mut self, bid: bool, price: u32, quantity: u64, remove: bool) {
        let levels = if bid { &mut self.bids } else { &mut self.asks };
        let old = levels.get(&price).copied().unwrap_or(0);
        let new = if remove { old.saturating_sub(quantity) } else { old + quantity };
        if new == 0 { levels.remove(&price); } else { levels.insert(price, new); }
        let best_bid = self.bids.last_key_value().map_or(0, |(&p, _)| p);
        let best_ask = self.asks.first_key_value().map_or(0, |(&p, _)| p);
        self.checksum = self.checksum.wrapping_add(new)
            .wrapping_add((best_bid as u64) << 16).wrapping_add(best_ask as u64);
    }
}

fn replay(count: u64, seed: u64) -> u64 {
    let mut book = Book::default();
    let mut state = seed;
    for _ in 0..count {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let bid = (state >> 63) == 0;
        let offset = ((state >> 32) % 100) as u32;
        let price = if bid { 10000 - offset } else { 10001 + offset };
        let quantity = 1 + ((state >> 16) % 100);
        let remove = ((state >> 8) & 3) == 0;
        book.apply(bid, price, quantity, remove);
    }
    book.checksum
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let parse = |i: usize, default: u64| -> Result<u64, String> {
        match args.get(i) { Some(s) => s.parse().map_err(|_| format!("invalid integer: {s}")), None => Ok(default) }
    };
    let (count, seed) = match (parse(1, 1_000_000), parse(2, 42)) {
        (Ok(c), Ok(s)) if c > 0 && args.len() <= 3 => (c, s),
        _ => { eprintln!("usage: hft-twin-engine [positive_count] [u64_seed]"); std::process::exit(2); }
    };
    let start = Instant::now();
    let checksum = replay(count, seed);
    let elapsed = start.elapsed().as_nanos().max(1);
    println!("{{\"engine\":\"Rust\",\"events\":{count},\"seed\":{seed},\"elapsed_ns\":{elapsed},\"checksum\":\"{checksum}\"}}");
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn removes_levels_and_clamps() {
        let mut b = Book::default();
        b.apply(true, 100, 5, false);
        b.apply(true, 100, 9, true);
        assert!(b.bids.is_empty());
    }
    #[test]
    fn replay_is_deterministic() {
        assert_eq!(replay(1000, 42), replay(1000, 42));
        assert_ne!(replay(1000, 42), replay(1000, 43));
    }
}
