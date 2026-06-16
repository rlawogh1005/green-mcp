"""Checksum stream windows against a lookup table. (Planted waste: taxonomy #3 —
the table is loop-invariant but rebuilt on every iteration.)"""


def make_table():
    return [(i * i + i) % 251 for i in range(20_000)]


total = 0
for item in range(4_000):
    table = make_table()
    base = (item * 37) % 19_500
    total += sum(table[base:base + 500])
print(total)
