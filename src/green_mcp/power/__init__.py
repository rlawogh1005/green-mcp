"""Power measurement backends (DEC-024).

One interface, many hardware-specific implementations, chosen at runtime by detect.py.
The methodology layer (idle baseline, repeats, net energy) lives above this in engine.py
and is written once, independent of which backend samples the watts.
"""
