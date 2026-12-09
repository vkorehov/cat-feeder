#!/usr/bin/env python3
"""Rigol DS2072 over LXI (raw SCPI, TCP 5555).

  scope.py shot [file.bmp]     save the screen (default scope_<time>.bmp)
  scope.py q ':CHAN1:SCAL?'    send one command, print the answer if it is a query

The scope has the static address 10.0.0.2 (gateway 10.0.0.1) and hangs on the USB Ethernet adapter
enx00e04c027729, which needs 10.0.0.1/24:  sudo ip addr add 10.0.0.1/24 dev enx00e04c027729
"""
import socket, sys, time

HOST, PORT = "10.0.0.2", 5555


def conn():
    s = socket.create_connection((HOST, PORT), timeout=5)
    s.settimeout(10)
    return s


def query(s, cmd):
    s.sendall(cmd.encode() + b"\n")
    if "?" not in cmd:
        return b""
    data = b""
    while not data.endswith(b"\n"):
        data += s.recv(65536)
    return data.strip()


def block(s, cmd):
    """A query answered with an IEEE 488.2 block: #<n><n digits of length><data>."""
    s.sendall(cmd.encode() + b"\n")
    buf = b""
    while len(buf) < 2:
        buf += s.recv(65536)
    if buf[:1] != b"#":
        raise SystemExit("no block header: %r" % buf[:40])
    n = int(buf[1:2])
    while len(buf) < 2 + n:
        buf += s.recv(65536)
    size = int(buf[2:2 + n])
    while len(buf) < 2 + n + size:
        buf += s.recv(65536)
    return buf[2 + n:2 + n + size]


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    s = conn()
    if sys.argv[1] == "shot":
        name = sys.argv[2] if len(sys.argv) > 2 else time.strftime("scope_%Y%m%d_%H%M%S.bmp")
        data = block(s, ":DISP:DATA?")
        open(name, "wb").write(data)
        print(name, len(data), "bytes")
    elif sys.argv[1] == "q":
        print(query(s, sys.argv[2]).decode(errors="replace"))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
