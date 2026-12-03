"""Background analysis worker (Qt)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThread, QThreadPool, Signal, Slot

from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import AnalysisResult, SweepConfig
from filterdesk.components_std.microstrip import Substrate
from filterdesk.domain.circuit import Circuit
from filterdesk.domain.overlays import LimitRegion
from filterdesk.domain.specs import FilterSpec
from filterdesk.io.touchstone import TouchstoneData, read_touchstone
from filterdesk.montecarlo import (
    MonteCarloCancelled,
    MonteCarloConfig,
    run_monte_carlo,
)
from filterdesk.optimization import (
    OptimizationCancelled,
    OptimizationConfig,
    optimize_circuit,
)
from filterdesk.services.nanovna import read_nanovna_sweep
from filterdesk.synthesis.distributed import (
    DistributedDesign,
    design_distributed_highpass,
    design_distributed_highpass_shunt,
    design_distributed_lowpass,
)


class AnalyzeWorker(QObject):
    finished = Signal(object)  # AnalysisResult
    failed = Signal(str)

    def __init__(
        self,
        circuit: Circuit,
        sweep: SweepConfig,
        backend: str,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._circuit = circuit
        self._sweep = sweep
        self._backend = backend

    def run(self) -> None:
        try:
            result = analyze_circuit(
                self._circuit, self._sweep, backend=self._backend
            )
            self.finished.emit(result)
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.failed.emit(str(exc))


def start_analyze_thread(
    circuit: Circuit,
    sweep: SweepConfig,
    backend: str,
    on_finished: Callable[[object], None],
    on_failed: Callable[[str], None],
) -> tuple[QThread, AnalyzeWorker]:
    thread = QThread()
    worker = AnalyzeWorker(circuit, sweep, backend)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(
        on_finished, Qt.ConnectionType.QueuedConnection
    )
    worker.failed.connect(on_failed, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    # Keep a reference on the thread so the worker is not GC'd early.
    thread._filterdesk_worker = worker  # type: ignore[attr-defined]
    return thread, worker


class MonteCarloWorker(QObject):
    finished = Signal(object)  # MonteCarloResult
    failed = Signal(str)
    cancelled = Signal()
    progress = Signal(int, int)

    def __init__(
        self,
        circuit: Circuit,
        sweep: SweepConfig,
        config: MonteCarloConfig,
        limits: list[LimitRegion],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._circuit = circuit
        self._sweep = sweep
        self._config = config
        self._limits = limits

    def run(self) -> None:
        try:
            result = run_monte_carlo(
                self._circuit,
                self._sweep,
                self._config,
                limits=self._limits,
                progress=self.progress.emit,
                cancel=lambda: QThread.currentThread().isInterruptionRequested(),
            )
            self.finished.emit(result)
        except MonteCarloCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.failed.emit(str(exc))


def start_monte_carlo_thread(
    circuit: Circuit,
    sweep: SweepConfig,
    config: MonteCarloConfig,
    limits: list[LimitRegion],
    on_finished: Callable[[object], None],
    on_failed: Callable[[str], None],
) -> tuple[QThread, MonteCarloWorker]:
    thread = QThread()
    worker = MonteCarloWorker(circuit, sweep, config, limits)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(
        on_finished, Qt.ConnectionType.QueuedConnection
    )
    worker.failed.connect(on_failed, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    worker.cancelled.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    thread._filterdesk_worker = worker  # type: ignore[attr-defined]
    return thread, worker


class OptimizeWorker(QObject):
    finished = Signal(object)  # OptimizationResult
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        circuit: Circuit,
        sweep: SweepConfig,
        limits: list[LimitRegion],
        config: OptimizationConfig,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._circuit = circuit
        self._sweep = sweep
        self._limits = limits
        self._config = config

    def run(self) -> None:
        try:
            result = optimize_circuit(
                self._circuit,
                self._sweep,
                self._limits,
                self._config,
                cancel=lambda: QThread.currentThread().isInterruptionRequested(),
            )
            self.finished.emit(result)
        except OptimizationCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.failed.emit(str(exc))


def start_optimize_thread(
    circuit: Circuit,
    sweep: SweepConfig,
    limits: list[LimitRegion],
    config: OptimizationConfig,
    on_finished: Callable[[object], None],
    on_failed: Callable[[str], None],
) -> tuple[QThread, OptimizeWorker]:
    thread = QThread()
    worker = OptimizeWorker(circuit, sweep, limits, config)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(
        on_finished, Qt.ConnectionType.QueuedConnection
    )
    worker.failed.connect(on_failed, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    worker.cancelled.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    thread._filterdesk_worker = worker  # type: ignore[attr-defined]
    return thread, worker


class ImportTouchstoneWorker(QObject):
    """Load a Touchstone file off the UI thread."""

    finished = Signal(object)  # TouchstoneData
    failed = Signal(str)

    def __init__(self, path: Path | str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._path = Path(path)

    def run(self) -> None:
        try:
            data = read_touchstone(self._path)
            self.finished.emit(data)
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.failed.emit(str(exc))


def start_import_thread(
    path: Path | str,
    on_finished: Callable[[object], None],
    on_failed: Callable[[str], None],
) -> tuple[QThread, ImportTouchstoneWorker]:
    thread = QThread()
    worker = ImportTouchstoneWorker(path)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(
        on_finished, Qt.ConnectionType.QueuedConnection
    )
    worker.failed.connect(on_failed, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    thread._filterdesk_worker = worker  # type: ignore[attr-defined]
    return thread, worker


class NanoVnaWorker(QObject):
    """Read a sweep from a NanoVNA without blocking the UI."""

    finished = Signal(object)  # NanoVnaSweep
    failed = Signal(str)

    def __init__(
        self,
        port: str,
        baudrate: int,
        start_hz: float,
        stop_hz: float,
        points: int,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._port = port
        self._baudrate = baudrate
        self._start_hz = start_hz
        self._stop_hz = stop_hz
        self._points = points

    def run(self) -> None:
        try:
            sweep = read_nanovna_sweep(
                self._port,
                baudrate=self._baudrate,
                start_hz=self._start_hz,
                stop_hz=self._stop_hz,
                points=self._points,
            )
            self.finished.emit(sweep)
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.failed.emit(str(exc))


def start_nanovna_thread(
    port: str,
    baudrate: int,
    start_hz: float,
    stop_hz: float,
    points: int,
    on_finished: Callable[[object], None],
    on_failed: Callable[[str], None],
) -> tuple[QThread, NanoVnaWorker]:
    thread = QThread()
    worker = NanoVnaWorker(port, baudrate, start_hz, stop_hz, points)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(
        on_finished, Qt.ConnectionType.QueuedConnection
    )
    worker.failed.connect(on_failed, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    thread._filterdesk_worker = worker  # type: ignore[attr-defined]
    return thread, worker




class DistributedDesignSignals(QObject):
    """Signals for the asynchronous distributed-synthesis worker."""

    finished = Signal(object)  # DistributedDesign
    failed = Signal(str)


class DistributedDesignWorker(QRunnable):
    """Run distributed synthesis off the UI thread."""

    def __init__(
        self,
        spec: FilterSpec,
        substrate: Substrate,
        mode: str,
        angle_deg: float,
        z0_min_ohm: float,
        z0_max_ohm: float,
        signals: DistributedDesignSignals,
    ) -> None:
        super().__init__()
        self._spec = spec
        self._substrate = substrate
        self._mode = mode
        self._angle_deg = angle_deg
        self._z0_min_ohm = z0_min_ohm
        self._z0_max_ohm = z0_max_ohm
        self.signals = signals

    @Slot()
    def run(self) -> None:
        try:
            design: DistributedDesign
            if self._mode == "lowpass":
                design = design_distributed_lowpass(
                    self._spec,
                    self._substrate,
                    electrical_length_deg=self._angle_deg,
                    z0_min_ohm=self._z0_min_ohm,
                    z0_max_ohm=self._z0_max_ohm,
                )
            elif self._mode == "series":
                design = design_distributed_highpass(
                    self._spec,
                    self._substrate,
                    z0_min_ohm=self._z0_min_ohm,
                    z0_max_ohm=self._z0_max_ohm,
                )
            elif self._mode == "shunt":
                design = design_distributed_highpass_shunt(
                    self._spec,
                    self._substrate,
                    z0_min_ohm=self._z0_min_ohm,
                    z0_max_ohm=self._z0_max_ohm,
                )
            else:  # pragma: no cover - guarded by the dialog
                raise ValueError(f"unknown distributed realization: {self._mode}")
            self.signals.finished.emit(design)
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.signals.failed.emit(str(exc))


def start_distributed_design(
    spec: FilterSpec,
    substrate: Substrate,
    mode: str,
    angle_deg: float,
    z0_min_ohm: float,
    z0_max_ohm: float,
    on_finished: Callable[[object], None],
    on_failed: Callable[[str], None],
    parent: QObject | None = None,
) -> DistributedDesignSignals:
    """Start distributed synthesis in ``QThreadPool`` and return its signals.

    The signals object is parented to ``parent`` (normally the dialog), so it
    survives the runnable and the queued callback.
    """
    signals = DistributedDesignSignals(parent)
    signals.finished.connect(
        on_finished, Qt.ConnectionType.QueuedConnection
    )
    signals.failed.connect(on_failed, Qt.ConnectionType.QueuedConnection)
    QThreadPool.globalInstance().start(
        DistributedDesignWorker(
            spec,
            substrate,
            mode,
            angle_deg,
            z0_min_ohm,
            z0_max_ohm,
            signals,
        )
    )
    return signals


__all__ = [
    "AnalyzeWorker",
    "AnalysisResult",
    "ImportTouchstoneWorker",
    "DistributedDesignSignals",
    "DistributedDesignWorker",
    "NanoVnaWorker",
    "MonteCarloWorker",
    "OptimizeWorker",
    "TouchstoneData",
    "start_analyze_thread",
    "start_distributed_design",
    "start_import_thread",
    "start_nanovna_thread",
    "start_monte_carlo_thread",
    "start_optimize_thread",
]
