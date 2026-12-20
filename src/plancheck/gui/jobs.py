"""Hintergrundarbeit mit Ergebnisübergabe an den Qt-Hauptthread."""

import atexit
from weakref import WeakSet

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot


_pools = WeakSet()


def _finish_workers():
    # Embedded callers can leave Qt before the deferred close event.
    # Native PDF handles must be idle before PDFium tears down.
    for pool in list(_pools):
        try:
            pool.waitForDone()
        except RuntimeError:
            pass  # Qt already destroyed the pool and joined its threads.


class _Task(QRunnable):
    def __init__(self, broker, identifier, function):
        super().__init__()
        self.broker = broker
        self.identifier = identifier
        self.function = function

    def run(self):
        try:
            value = self.function()
        except Exception as error:
            self.broker.finished.emit(self.identifier, None, error)
        else:
            self.broker.finished.emit(self.identifier, value, None)


class Jobs(QObject):
    finished = Signal(int, object, object)
    drained = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        if not _pools:
            atexit.unregister(_finish_workers)
            atexit.register(_finish_workers)
        _pools.add(self.pool)
        self.pool.setMaxThreadCount(3)
        self._next = 0
        self._callbacks = {}
        self.closed = False
        self.finished.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def start(self, function, callback, priority=0):
        if self.closed:
            return
        self._next += 1
        identifier = self._next
        self._callbacks[identifier] = callback
        self.pool.start(_Task(self, identifier, function), priority)

    @Slot(int, object, object)
    def _deliver(self, identifier, value, error):
        callback = self._callbacks.pop(identifier)
        if not self.closed:
            callback(value, error)
        if not self._callbacks:
            self.drained.emit()

    @property
    def busy(self):
        return bool(self._callbacks)

    def close(self):
        self.closed = True
