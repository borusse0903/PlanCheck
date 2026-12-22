"""Restrict a dedicated local Xvfb test to Unix-domain sockets, Linux x86_64."""

import ctypes as c, os, sys, socket


class Match(c.Structure):
    _fields_ = [
        ("index", c.c_uint),
        ("op", c.c_int),
        ("value", c.c_uint64),
        ("other", c.c_uint64),
    ]


lib = c.CDLL("libseccomp.so.2")
lib.seccomp_init.restype = c.c_void_p
ctx = c.c_void_p(lib.seccomp_init(0x7FFF0000))
if not ctx:
    raise RuntimeError()
for name, count in [(b"socket", 1), (b"io_uring_setup", 0)]:
    if lib.seccomp_rule_add_array(
        ctx,
        0x50001,
        lib.seccomp_syscall_resolve_name(name),
        count,
        c.byref(Match(0, 1, socket.AF_UNIX, 0)),
    ):
        raise RuntimeError(name)
if lib.seccomp_load(ctx):
    raise RuntimeError()
for af in [socket.AF_INET, socket.AF_INET6]:
    try:
        socket.socket(af)
    except PermissionError:
        continue
    raise RuntimeError()
os.execvp(sys.argv[1], sys.argv[1:])
