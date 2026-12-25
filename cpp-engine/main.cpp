#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>

struct Book {
    std::map<std::uint32_t, std::uint64_t> bids, asks;
    std::uint64_t checksum = 0;
    void apply(bool bid, std::uint32_t price, std::uint64_t quantity, bool remove) {
        auto& levels = bid ? bids : asks;
        auto it = levels.find(price);
        const auto old = it == levels.end() ? 0 : it->second;
        const auto next = remove ? old - std::min(old, quantity) : old + quantity;
        if (next == 0) levels.erase(price); else levels[price] = next;
        const auto best_bid = bids.empty() ? 0 : bids.rbegin()->first;
        const auto best_ask = asks.empty() ? 0 : asks.begin()->first;
        checksum += next + (static_cast<std::uint64_t>(best_bid) << 16) + best_ask;
    }
};

std::uint64_t replay(std::uint64_t count, std::uint64_t state) {
    Book book;
    for (std::uint64_t i = 0; i < count; ++i) {
        state = state * UINT64_C(6364136223846793005) + UINT64_C(1442695040888963407);
        const bool bid = (state >> 63) == 0;
        const auto offset = static_cast<std::uint32_t>((state >> 32) % 100);
        const auto price = bid ? 10000 - offset : 10001 + offset;
        const auto quantity = 1 + ((state >> 16) % 100);
        const bool remove = ((state >> 8) & 3) == 0;
        book.apply(bid, price, quantity, remove);
    }
    return book.checksum;
}

std::uint64_t parse(const char* raw) {
    const std::string s(raw);
    if (s.empty() || s.find_first_not_of("0123456789") != std::string::npos)
        throw std::invalid_argument("expected unsigned integer");
    return std::stoull(s);
}

int main(int argc, char** argv) {
    std::uint64_t count = 1000000, seed = 42;
    try {
        if (argc > 3) throw std::invalid_argument("too many arguments");
        if (argc > 1) count = parse(argv[1]);
        if (argc > 2) seed = parse(argv[2]);
        if (!count) throw std::invalid_argument("zero count");
    } catch (const std::exception&) {
        std::cerr << "usage: hft-engine [positive_count] [u64_seed]\n";
        return 2;
    }
    const auto start = std::chrono::steady_clock::now();
    const auto checksum = replay(count, seed);
    const auto elapsed = std::max<std::int64_t>(1, std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now() - start).count());
    std::cout << "{\"engine\":\"C++\",\"events\":" << count << ",\"seed\":" << seed
              << ",\"elapsed_ns\":" << elapsed << ",\"checksum\":\"" << checksum << "\"}\n";
}
