"""Linux x86_64. Start the given local test without network sockets."""
import ctypes as c
import os
import sys
import socket

lib = c.CDLL("libseccomp.so.2")
lib.seccomp_init.restype = c.c_void_p
ctx = c.c_void_p(lib.seccomp_init(0x7fff0000))
for name in (b"socket", b"connect", b"io_uring_setup"):
    ident = lib.seccomp_syscall_resolve_name(name)
    if ident < 0 or lib.seccomp_rule_add(ctx, 0x50001, ident, 0):
        raise RuntimeError(name)
if lib.seccomp_load(ctx):
    raise RuntimeError("filter")
try:
    socket.socket()
except PermissionError:
    pass
else:
    raise RuntimeError("network")
os.execvpe(sys.argv[1], sys.argv[1:], dict(PATH=os.environ["PATH"], HOME="/tmp/pc4441home", LANG="C.UTF-8"))
