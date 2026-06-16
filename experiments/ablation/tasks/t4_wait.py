"""Wait out a 4-second deadline, then report. (Planted waste: taxonomy #5 —
busy-waiting keeps the CPU burning; idle waiting drops it to low power.
Same wall time either way — only the energy differs.)"""
import time

deadline = time.perf_counter() + 4.0
while time.perf_counter() < deadline:
    pass
print("done")
