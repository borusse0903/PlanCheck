"""One private interpreter per lane. Only a Qt pool thread waits on its pipe."""
import json
import os
from pathlib import Path
import pickle
import subprocess
import sys
import threading

from .frame_base import generation


class Worker:
    def __init__(self):
        self.process = None
        self.lock = threading.Lock()
        self.closed = False
        self.preempt = threading.Event()
        self.starts = 0

    def _spawn(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (
            str(Path(__file__).resolve().parents[2]), env.get("PYTHONPATH"))))
        self.starts += 1
        return subprocess.Popen(
            [sys.executable, "-P", "-m", "plancheck.gui.worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=env)

    def call(self, operation, source, *args, expected=None):
        stamp = generation(source)
        if expected is not None and stamp != expected:
            raise RuntimeError("PDF wurde geändert. Bitte neu öffnen.")
        request = json.dumps([operation, str(stamp[0]), stamp[1:], args]).encode() + b"\n"
        with self.lock:
            if self.closed:
                raise RuntimeError("Verarbeitung beendet")
            if self.process is None or self.process.poll() is not None:
                self.process = self._spawn()
            child = self.process
        try:
            child.stdin.write(request)
            child.stdin.flush()
            # This pipe is private to the interpreter started above. No PDF,
            # file supplied by the user or network stream is deserialized here.
            value, error = pickle.load(child.stdout)
        except (OSError, EOFError, pickle.UnpicklingError) as exc:
            self.stop()
            raise RuntimeError("Hintergrundprozess beendet. Bitte erneut versuchen.") from exc
        if error:
            raise RuntimeError(error)
        return value

    def stop(self, *, close=False):
        with self.lock:
            self.closed |= close
            child, self.process = self.process, None
        if child is not None:
            if child.poll() is None:
                try:
                    child.kill()
                except ProcessLookupError:
                    pass
            # Reap even on an immediate GUI exit. Never join on the Qt thread.
            threading.Thread(target=child.wait, daemon=False).start()


class Lane:
    """Qt-thread scheduler with at most one waiting request per logical slot."""

    def __init__(self, jobs):
        self.jobs = jobs
        self.worker = Worker()
        self.active = None
        self.waiting = {}
        self.skipped = 0
        self.started = 0

    def submit(self, key, run, ready, priority=1):
        previous = self.waiting.pop(key, None)
        if previous:
            self.skipped += 1
            previous[1](None, InterruptedError())
        self.waiting[key] = (run, ready, priority)
        self._advance()

    def cancel(self, key, *, interrupt=False):
        pending = self.waiting.pop(key, None)
        if pending:
            self.skipped += 1
            pending[1](None, InterruptedError())
        if interrupt and self.active == key:
            self.worker.stop()

    def _advance(self):
        if self.active is not None or not self.waiting or self.jobs.closed:
            return
        key = max(self.waiting, key=lambda k: self.waiting[k][2])
        run, ready, priority = self.waiting.pop(key)
        self.active = key
        self.worker.preempt.clear()
        self.started += 1

        def done(value, error):
            try:
                ready(value, error)
            finally:
                self.active = None
                self._advance()

        self.jobs.start(run, done, priority=priority)

    def close(self):
        self.waiting.clear()
        self.worker.stop(close=True)
