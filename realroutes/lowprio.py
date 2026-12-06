"""Keeps a speech worker from stealing the game's CPU: a couple of cores, lowest priority.

Neural voices run on all cores by default and a line then takes every core for a moment, which shows as a hitch in
the game. Call limit() before the model loads so the runtime sizes its thread pool to what is allowed.
"""
import os


def limit(cores=2):
    try:
        if hasattr(os, "sched_setaffinity"):
            allowed = sorted(os.sched_getaffinity(0))
            os.sched_setaffinity(0, set(allowed[-cores:]))      # the last cores: the game and the desktop favour the first
        if hasattr(os, "nice"):
            os.nice(15)
        else:                                                   # Windows: below normal
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
