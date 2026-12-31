#!/usr/bin/env python3
"""Bounded supervisor for one EPB loopback tunnel in the private lab.

No shell, external peers, privileged services, or unbounded restart loops.
The specified binary, keys and configuration are local trusted lab inputs.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time

MAX_RESTARTS = 3  # lifetime budget, not automatically reset
BACKOFF_SECONDS = 2.0
STOP_TIMEOUT_SECONDS = 5.0

def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tunnel", type=Path)
    p.add_argument("mode", choices=("accept-loop", "connect-loop"))
    p.add_argument("key", type=Path)
    p.add_argument("peer", type=Path)
    p.add_argument("genesis")
    p.add_argument("policy")
    p.add_argument("epoch", type=int)
    p.add_argument("listen", type=int)
    p.add_argument("backend", type=int)
    a = p.parse_args()
    if not (0 < a.listen < 65536 and 0 < a.backend < 65536 and a.listen != a.backend):
        p.error("distinct valid loopback ports required")
    if not (0 <= a.epoch < 2**64):
        p.error("invalid epoch")
    for digest in (a.genesis, a.policy):
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            p.error("require canonical lowercase hash")
    def event(kind, **fields):
        print(json.dumps({"event":kind, **fields}), flush=True)
    stopping = False
    def stop(_sig, _frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    argv = [str(a.tunnel.resolve()), a.mode, str(a.key.resolve()),
            str(a.peer.resolve()), a.genesis, a.policy, str(a.epoch),
            str(a.listen), str(a.backend)]
    child = None
    try:
        for attempt in range(MAX_RESTARTS+1):
            if stopping:
                break
            try:
                child = subprocess.Popen(argv, stdin=subprocess.DEVNULL)
                event("spawn", attempt=attempt, pid=child.pid)
                while not stopping and child.poll() is None:
                    time.sleep(.05)
                if stopping:
                    break
                event("exit", attempt=attempt, code=child.returncode)
                child = None
            except OSError as e:
                event("spawn_failed", attempt=attempt, errno=e.errno)
            if attempt == MAX_RESTARTS:
                event("restart_budget_exhausted", max_restarts=MAX_RESTARTS)
                return 75
            event("restart_wait", seconds=BACKOFF_SECONDS)
            until = time.monotonic()+BACKOFF_SECONDS
            while not stopping and time.monotonic()<until:
                time.sleep(.05)
        return 0
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=STOP_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        event("stopped")
if __name__ == "__main__":
    raise SystemExit(run())
