"""Optional CPython audit hook for the offline demo, inherited by batch workers."""

import sys


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("network disabled for demo")


sys.addaudithook(offline)
