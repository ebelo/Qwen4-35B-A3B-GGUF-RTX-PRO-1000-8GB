"""Check process hard faults and storage I/O around a standard matrix invocation (Windows x64)."""
import ctypes
import json
from pathlib import Path
import struct
import sys
import time

import psutil
import run


def hard_faults(pid):
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise RuntimeError("Requires 64-bit Windows Python")
    # SYSTEM_PROCESS_INFORMATION on Windows 11 x64. Check the returned image
    # name as well as PID before reading the process's HardFaultCount.
    query = ctypes.windll.ntdll.NtQuerySystemInformation
    size = 2**20
    needed = ctypes.c_ulong()
    for _ in range(6):
        buf = ctypes.create_string_buffer(size)
        code = query(5, buf, size, ctypes.byref(needed))
        if code == 0:
            break
        if code & 0xffffffff != 0xc0000004:
            raise OSError(f"NtQuerySystemInformation failed with {code}")
        size = needed.value + 2**20
    else:
        raise RuntimeError("Process list did not fit")
    pos = 0
    while pos + 88 <= needed.value:
        step, faults, length, pointer, current = struct.unpack_from("<I12xI36xH6xQ8xQ", buf, pos)
        if current == pid:
            if (ctypes.addressof(buf) <= pointer and pointer + length <= ctypes.addressof(buf) + needed.value
                    and ctypes.wstring_at(pointer, length // 2).lower() == "strata.exe"):
                return faults
            raise RuntimeError("Unexpected process name or record format")
        if not step:
            break
        pos += step
    raise ProcessLookupError(pid)


def read(proc):
    io = proc.io_counters()
    return dict(time=time.time(), hard_faults=hard_faults(proc.pid),
                all_faults=proc.memory_info().num_page_faults,
                read_bytes=io.read_bytes, write_bytes=io.write_bytes,
                free_mib=psutil.virtual_memory().available >> 20,
                page_file_mib=psutil.swap_memory().used >> 20)


def main():
    original = run.run_one

    def measured(cfg, engine, path, *args, **kwargs):
        before = read(engine)
        row = original(cfg, engine, path, *args, **kwargs)
        after = read(engine)
        evidence = {"before": before, "after": after}
        folder = path.parent.parent / "memory"
        folder.mkdir(exist_ok=True)
        (folder / path.name).write_text(json.dumps(evidence, indent=2))
        print("Process hard faults:", after["hard_faults"] - before["hard_faults"], flush=True)
        return row

    run.run_one = measured
    run.main()


if __name__ == "__main__":
    main()
