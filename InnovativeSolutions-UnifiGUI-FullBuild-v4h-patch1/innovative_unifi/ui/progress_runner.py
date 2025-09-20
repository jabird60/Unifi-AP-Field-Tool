from PySide6 import QtWidgets, QtCore

class TaskProgressDialog(QtWidgets.QDialog):
    progress = QtCore.Signal(int, str)
    finished = QtCore.Signal(bool, str)

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(480, 160)
        self.label = QtWidgets.QLabel("Starting…")
        self.bar = QtWidgets.QProgressBar()
        self.bar.setRange(0, 100)
        self.btn_cancel = QtWidgets.QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(self.label); lay.addWidget(self.bar); lay.addWidget(self.btn_cancel)
        self._cancelled = False
        self.progress.connect(self._on_progress)
        self.finished.connect(self._on_finished)

    def _on_progress(self, pct: int, msg: str):
        self.bar.setValue(max(0, min(100, pct)))
        self.label.setText(msg)

    def _on_finished(self, ok: bool, msg: str):
        self.label.setText(msg)
        QtCore.QTimer.singleShot(500, self.accept)

    def cancelled(self) -> bool:
        return self._cancelled or self.result() == QtWidgets.QDialog.Rejected

    def reject(self):
        self._cancelled = True
        super().reject()
