"""Open only the fixed package counter, then relinquish root before sampling."""
import os
import time
import signal

import pwd

account = pwd.getpwnam("nobody")
if account.pw_uid == 0 or account.pw_gid == 0:
    raise SystemExit(1)
fd = os.open("/sys/class/powercap/intel-rapl:0/energy_uj", os.O_RDONLY)
os.setgroups([])
os.setgid(account.pw_gid)
os.setuid(account.pw_uid)

signal.signal(signal.SIGPIPE, signal.SIG_DFL)
def sample():
    return int(os.pread(fd, 64, 0)), time.monotonic()

previous, start = sample()
while True:
    time.sleep(1)
    value, end = sample()
    if value >= previous and end > start:
        print((value - previous) / (end - start) / 1e6, flush=True)
    previous, start = value, end
