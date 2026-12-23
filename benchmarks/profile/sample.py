"""Sample PCIe traffic and process CPU on a dedicated Windows engine."""
import csv
import ctypes as c
import sys
import time
import psutil

engine, = [p for p in psutil.process_iter() if p.name() == 'strata.exe']
m = c.WinDLL('nvml.dll')
d = c.c_void_p()
v = c.c_uint()


def check(code):
    if code:
        raise RuntimeError(f'NVML status {code}')


def throughput(kind):
    check(m.nvmlDeviceGetPcieThroughput(d, kind, c.byref(v)))
    return v.value


check(m.nvmlInit_v2())
try:
    check(m.nvmlDeviceGetHandleByIndex_v2(0, c.byref(d)))
    with open(sys.argv[1], 'x', newline='', buffering=1) as f:
        out = csv.writer(f)
        out.writerow(['time', 'user', 'system', 'rss', 'faults', 'rx_kbs', 'tx_kbs'])
        until = time.monotonic() + float(sys.argv[2])
        while time.monotonic() < until and engine.is_running():
            cpu = engine.cpu_times()
            mem = engine.memory_info()
            out.writerow([time.time(), cpu.user, cpu.system, mem.rss, mem.num_page_faults,
                          throughput(1), throughput(0)])
            time.sleep(.05)
finally:
    check(m.nvmlShutdown())
