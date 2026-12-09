from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from ..core.history import History

COLUMNS = ["Fecha", "Identificador", "Documento", "Destinatario", "Finalidad", "Págs.", "Cifrado", "Archivo exportado"]


class HistoryDialog(QDialog):
    def __init__(self, history: History, parent=None):
        super().__init__(parent)
        self.history = history
        self.setWindowTitle("Historial de entregas")
        self.resize(1000, 480)

        self.search = QLineEdit(objectName="bigInput", placeholderText="Buscar por identificador, documento, destinatario o finalidad…")
        self.search.textChanged.connect(self.reload)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)

        note = QLabel(
            "El historial se guarda solo en este equipo y no contiene los documentos. "
            "Si encuentras una copia circulando, busca su identificador aquí para saber "
            "a quién se la entregaste."
        )
        note.setWordWrap(True)
        note.setObjectName("hint")

        delete_btn = QPushButton("Eliminar seleccionados", objectName="secondary")
        delete_btn.clicked.connect(self.delete_selected)
        clear_btn = QPushButton("Borrar todo el historial", objectName="ghost")
        clear_btn.clicked.connect(self.clear_all)
        close_btn = QPushButton("Cerrar", objectName="primary")
        close_btn.clicked.connect(self.accept)

        buttons = QHBoxLayout()
        buttons.addWidget(delete_btn)
        buttons.addWidget(clear_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        layout.addWidget(self.search)
        layout.addWidget(self.table)
        layout.addWidget(note)
        layout.addLayout(buttons)
        self.reload()

    def reload(self) -> None:
        entries = self.history.list(self.search.text())
        self.table.setRowCount(len(entries))
        for row, e in enumerate(entries):
            values = [e.created_at, e.delivery_id, e.document, e.recipient, e.purpose,
                      str(e.pages), "Sí" if e.encrypted else "No", e.output]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, e.id)
                self.table.setItem(row, col, item)

    def _selected_ids(self) -> list[int]:
        rows = {i.row() for i in self.table.selectedIndexes()}
        return [self.table.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in rows]

    def delete_selected(self) -> None:
        ids = self._selected_ids()
        if ids:
            self.history.delete(ids)
            self.reload()

    def clear_all(self) -> None:
        answer = QMessageBox.question(self, "Borrar historial",
                                      "¿Borrar todos los registros de entregas? No se puede deshacer.")
        if answer == QMessageBox.StandardButton.Yes:
            self.history.clear()
            self.reload()
