"""Sample the launched browser process tree until stdin closes.

RSS sums include shared pages more than once. This is a bounded sampled
measurement, not unique physical memory or an exact allocation high-water mark.
"""
import argparse
import json
import sys
import threading
import time

import psutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pid', type=int, required=True)
    args = parser.parse_args()
    root = psutil.Process(args.pid)
    stop = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.buffer.read(), stop.set()), daemon=True).start()
    start = time.monotonic()
    count = peak = 0
    while not stop.is_set() and time.monotonic() - start < 180:
        try:
            children = root.children(recursive=True)
            total = 0
            for process in [root, *children]:
                try:
                    total += process.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            peak = max(peak, total)
            count += 1
        except psutil.NoSuchProcess:
            break
        stop.wait(0.05)
    if count == 0 or not stop.is_set():
        raise SystemExit('Browser RSS sampling did not complete')
    print(json.dumps({'sample_interval_ms': 50, 'samples': count,
                      'peak_summed_rss_bytes': peak, 'elapsed_s': time.monotonic() - start}))


if __name__ == '__main__':
    main()
