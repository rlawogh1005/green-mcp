"""Sum a quadratic transform over a fixed range. (Planted waste: taxonomy #2 —
hot pure-Python loop; builtins/comprehension machinery cuts bytecode dispatch.)"""
N = 20_000_000
total = 0
for i in range(N):
    total += (i * i + 3 * i + 7) % 1009
print(total)
