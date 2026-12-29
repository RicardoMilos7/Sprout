"""Independent integer oracle for the public fixed-tick trade-ledger example.

Python's unbounded integers and Fraction avoid machine-width overflow and use
explicit signed truncation. No Carrot dependency or captured runtime result is
used. Change this only when intentionally versioning the example's contract.
"""
from fractions import Fraction
import struct

MASK = (1 << 64) - 1
OFFSET = 0xCBF29CE484222325
PRIME = 0x100000001B3
SCALE = 1_000_000


def checksum(data, state=OFFSET):
    for byte in data:
        state = ((state ^ byte) * PRIME) & MASK
    return state


def word(value):
    return struct.pack("<Q", value & MASK)


def text(value):
    data = value.encode("utf-8")
    return word(len(data)) + data


def stream(seed, name):
    """SplitMix64 with the documented stable UTF-8 name seed."""
    state = checksum(text("sprout.stream.v1") + word(seed) + text(name))
    while True:
        state = (state + 0x9E3779B97F4A7C15) & MASK
        z = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        yield z ^ (z >> 31), state


def below(sequence, bound):
    threshold = (1 << 64) % bound
    for value, state in sequence:
        if value >= threshold:
            return value % bound, state


def digest(ticks=100_000):
    exchange, weather = stream(139, "trade"), stream(139, "weather")
    # int(Fraction) is truncation toward zero for either sign. Keep amounts
    # in exact millionths, independently from the language Fixed64 type.
    rate = int(Fraction(3 * SCALE, 7))
    treasury = 120 * SCALE
    history = checksum(text("sprout.market.v1"))
    for tick in range(1, ticks + 1):
        order, trade_state = below(exchange, 1_000_001)
        harvest, weather_state = below(weather, 200_001)
        treasury += int(Fraction((order - 500_000) * rate, SCALE)) + harvest - 100_000
        record = word(tick) + word(treasury) + word(trade_state) + word(weather_state)
        history = checksum(word(checksum(record)), history)
    return history


if __name__ == "__main__":
    print(digest())
