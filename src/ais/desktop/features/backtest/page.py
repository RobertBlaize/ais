from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ais.desktop.features.backtest.controls import BacktestControls
from ais.desktop.features.backtest.models import BacktestRequest, BacktestViewResult
from ais.desktop.features.backtest.results_view import BacktestResultsView
from ais.desktop.services.api import DesktopApi
from ais.desktop.widgets.panel import Panel


class BacktestWorker(QObject):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, api: DesktopApi, request: BacktestRequest) -> None:
        super().__init__()
        self._api = api
        self._request = request

    def run(self) -> None:
        try:
            self.completed.emit(self._api.run_backtest(self._request))
        except Exception as error:  # noqa: BLE001
            self.failed.emit(str(error))


class BacktestPage(QWidget):
    def __init__(self, api: DesktopApi) -> None:
        super().__init__()
        self._api = api
        self._thread: QThread | None = None
        self._worker: BacktestWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        controls_panel = Panel()
        self._controls = BacktestControls()
        self._controls.run_requested.connect(self._run_backtest)
        controls_panel.layout.addWidget(self._controls)
        layout.addWidget(controls_panel)

        self._status = QLabel("Ready")
        self._status.setObjectName("PageSubtitle")
        layout.addWidget(self._status)

        self._results = BacktestResultsView()
        layout.addWidget(self._results, stretch=1)
        self._results.set_placeholder()

    def _run_backtest(self, request: BacktestRequest) -> None:
        self._controls.set_running(True)
        self._status.setText("Running backtest")

        self._thread = QThread()
        self._worker = BacktestWorker(self._api, request)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.completed.connect(self._handle_result)
        self._worker.failed.connect(self._handle_error)
        self._worker.completed.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._clear_worker)
        self._thread.start()

    def _handle_result(self, result: BacktestViewResult) -> None:
        self._results.set_result(result)
        self._status.setText(result.message)
        self._controls.set_running(False)

    def _handle_error(self, message: str) -> None:
        self._status.setText(message)
        self._controls.set_running(False)

    def _clear_worker(self) -> None:
        self._thread = None
        self._worker = None
