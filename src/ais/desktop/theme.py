from __future__ import annotations

from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication) -> None:
    app.setStyleSheet(
        """
        QWidget {
            background: #f7f8fa;
            color: #18202a;
            font-family: "Helvetica Neue", Arial;
            font-size: 13px;
        }
        QMainWindow {
            background: #f7f8fa;
        }
        QLabel#PageTitle {
            color: #111827;
            font-size: 22px;
            font-weight: 700;
        }
        QLabel#PageSubtitle {
            color: #5f6b7a;
            font-size: 12px;
        }
        QWidget#Sidebar {
            background: #111827;
            border-right: 1px solid #0b1220;
        }
        QLabel#Brand {
            background: #111827;
            color: #f9fafb;
            font-size: 18px;
            font-weight: 700;
        }
        QPushButton#NavButton {
            background: transparent;
            border: 0;
            border-radius: 6px;
            color: #d1d5db;
            padding: 10px 12px;
            text-align: left;
        }
        QPushButton#NavButton:checked {
            background: #2563eb;
            color: #ffffff;
            font-weight: 600;
        }
        QPushButton#NavButton:hover:!checked {
            background: #1f2937;
            color: #ffffff;
        }
        QPushButton {
            background: #2563eb;
            border: 0;
            border-radius: 6px;
            color: #ffffff;
            font-weight: 600;
            padding: 8px 12px;
        }
        QPushButton:hover {
            background: #1d4ed8;
        }
        QPushButton:disabled {
            background: #aab4c3;
        }
        QLineEdit, QDateEdit, QDoubleSpinBox, QSpinBox, QComboBox {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 6px;
            padding: 6px 8px;
        }
        QCheckBox {
            spacing: 8px;
        }
        QWidget#MetricCard, QWidget#Panel {
            background: #ffffff;
            border: 1px solid #d7dee8;
            border-radius: 6px;
        }
        QLabel#MetricLabel {
            background: transparent;
            color: #687385;
            font-size: 11px;
            font-weight: 600;
        }
        QLabel#MetricValue {
            background: transparent;
            color: #111827;
            font-size: 20px;
            font-weight: 700;
        }
        QLabel#MetricDetail {
            background: transparent;
            color: #64748b;
            font-size: 11px;
        }
        QTableWidget {
            background: #ffffff;
            border: 1px solid #d7dee8;
            border-radius: 6px;
            gridline-color: #e5e7eb;
            selection-background-color: #dbeafe;
            selection-color: #111827;
        }
        QHeaderView::section {
            background: #eef2f7;
            border: 0;
            border-bottom: 1px solid #d7dee8;
            color: #334155;
            font-weight: 600;
            padding: 8px;
        }
        QFrame#Divider {
            color: #d7dee8;
            background: #d7dee8;
        }
        """
    )
