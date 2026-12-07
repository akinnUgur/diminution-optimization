"""Timing helpers for the experiments whose times go into the paper (E2, E3).

Protocol: one case at a time, nothing else running on the machine, every method
run `repeats` times; median wall time (time.perf_counter) and mean CPU time of this
process (time.process_time). On Windows the CPU clock ticks every ~15.6 ms, so one
reading of a short method is coarse; the mean over the repeats smooths that out.

steady_process() asks Windows not to slow this process down while it runs: it opts
out of power throttling (EcoQoS, which can move a background process to the
efficiency cores or lower its clock) and keeps the system from sleeping. It changes
nothing outside this process and ends with it.
"""

from __future__ import annotations

import statistics
import sys
import time


def timed(fn, repeats: int):
    """Run fn() `repeats` times; return the first result and (median wall time, mean CPU time)."""
    wall, cpu, result = [], [], None
    for i in range(repeats):
        c0, w0 = time.process_time(), time.perf_counter()
        r = fn()
        wall.append(time.perf_counter() - w0)
        cpu.append(time.process_time() - c0)
        if i == 0:
            result = r
    return result, (statistics.median(wall), statistics.fmean(cpu))


def steady_process() -> str:
    """Opt this process out of Windows power throttling and keep the system awake. Returns a status line."""
    if sys.platform != "win32":
        return "not Windows: nothing to do"
    import ctypes
    from ctypes import wintypes

    class PowerThrottlingState(ctypes.Structure):
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

    PROCESS_POWER_THROTTLING = 4                     # PROCESS_INFORMATION_CLASS.ProcessPowerThrottling
    EXECUTION_SPEED = 0x1                            # PROCESS_POWER_THROTTLING_EXECUTION_SPEED
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.SetProcessInformation.restype = wintypes.BOOL
    k32.SetThreadExecutionState.argtypes = [wintypes.DWORD]
    k32.SetThreadExecutionState.restype = wintypes.DWORD

    state = PowerThrottlingState(1, EXECUTION_SPEED, 0)      # control execution speed, state 0 = never throttle
    ok = k32.SetProcessInformation(k32.GetCurrentProcess(), PROCESS_POWER_THROTTLING,
                                   ctypes.byref(state), ctypes.sizeof(state))
    awake = k32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    return (f"power throttling {'off' if ok else 'unchanged (error %d)' % ctypes.get_last_error()}, "
            f"sleep {'blocked' if awake else 'not blocked'}")
