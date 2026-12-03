from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QLineEdit


class ClickableLineEdit(QLineEdit):
    clicked = pyqtSignal()  # Сигнал при клике

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()  # emit наш сигнал
        super().mousePressEvent(event)


# Использование
# line_edit = ClickableLineEdit()
# line_edit.clicked.connect(lambda: print("Клик!"))  # Или какой-то другой слот
