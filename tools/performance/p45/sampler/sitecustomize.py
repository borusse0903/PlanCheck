import os, signal, sys

if "plancheck.gui.worker" in sys.orig_argv:
    f = open(os.environ["TRACE"] + "." + str(os.getpid()), "a", buffering=1)

    def emit(line):
        os.write(f.fileno(), line.encode())

    def sample(n, s):
        a = []
        while s:
            if "/plancheck/" in s.f_code.co_filename:
                a.append(s.f_code.co_name + ":" + str(s.f_lineno))
            s = s.f_back
        emit(" ".join(a) + "\n")

    signal.signal(signal.SIGPROF, sample)
    signal.setitimer(signal.ITIMER_PROF, 0.05, 0.05)
    import gc, time

    def stats(phase, info):
        global start
        if phase == "start":
            start = time.process_time()
        elif "start" in globals() and time.process_time() - start > 0.002:
            emit("GC %d %.5f\n" % (info["generation"], time.process_time() - start))

    gc.callbacks.append(stats)
