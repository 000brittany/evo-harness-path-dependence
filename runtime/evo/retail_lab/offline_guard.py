"""Socket prohibition for offline qualification processes."""
import sys


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
        raise RuntimeError("offline check")


def enable():
    sys.addaudithook(offline)
