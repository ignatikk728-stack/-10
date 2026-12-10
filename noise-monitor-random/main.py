import random
import sqlite3
import sys
from contextlib import closing

from PyQt6 import QtCore, QtWidgets, uic

import database


LEVELS = {"low": "низкий", "medium": "средний", "high": "высокий"}


class Monitor(QtWidgets.QMainWindow):
    def __init__(self, connection):
        super().__init__()
        uic.loadUi(str(database.ROOT / "untitled.ui"), self)
        self.setWindowTitle("Контроль уровня шума")
        self.connection = connection
        self.session_id = None
        self.timer = QtCore.QTimer(self, interval=1000)
        self.timer.timeout.connect(self.sample)
        self.high = self.spin_low
        self.medium = self.spinBox_2
        self.high.setRange(2, 100)
        self.medium.setRange(1, 99)
        self.high.setPrefix("Высокий от ")
        self.medium.setPrefix("Средний от ")
        self.spinBox.hide()
        self.statusbar.showMessage("Демонстрационный режим · случайные значения")
        self.pushButton.clicked.connect(self.start)
        self.pushButton_2.clicked.connect(self.stop)
        self.pushButton_2.setEnabled(False)
        self.history_button = QtWidgets.QPushButton("История измерений")
        self.statusbar.addPermanentWidget(self.history_button)
        self.history_button.clicked.connect(self.show_history)
        self.progressBar.setValue(0)
        self.label_3.setText("—")
        self.label_8.setText("Мониторинг остановлен")

    def start(self):
        if self.medium.value() >= self.high.value():
            QtWidgets.QMessageBox.warning(
                self, "Пороги", "Средний порог должен быть ниже высокого."
            )
            return
        try:
            self.session_id = database.start_session(
                self.connection, self.medium.value(), self.high.value()
            )
        except sqlite3.Error as error:
            self.monitoring_error(error)
            return
        self.set_running(True)
        self.timer.start()
        self.sample()

    def sample(self):
        try:
            self.record_sample(random.randint(0, 100))
        except sqlite3.Error as error:
            self.monitoring_error(error)

    def record_sample(self, percent):
        level = database.record_measurement(self.connection, self.session_id, percent)
        self.progressBar.setValue(percent)
        self.label_3.setText(f"{percent}%")
        self.label_8.setText(f"Уровень шума: {LEVELS[level]}")
        self.label_7.setText("Зуммер: включён" if level == "high" else "Зуммер: выключен")

    def stop(self):
        errors = self.release_session()
        if errors:
            QtWidgets.QMessageBox.warning(self, "Ошибка остановки", "\n".join(errors))

    def monitoring_error(self, error):
        details = "\n".join([str(error), *self.release_session()])
        QtWidgets.QMessageBox.warning(self, "Ошибка мониторинга", details)

    def release_session(self):
        self.timer.stop()
        errors = []
        if self.session_id is not None:
            try:
                database.finish_session(self.connection, self.session_id)
            except sqlite3.Error as error:
                errors.append(str(error))
            self.session_id = None
        self.set_running(False)
        self.label_8.setText("Мониторинг остановлен")
        self.label_7.setText("Зуммер: выключен")
        return errors

    def set_running(self, running):
        self.pushButton.setEnabled(not running)
        self.pushButton_2.setEnabled(running)
        self.high.setEnabled(not running)
        self.medium.setEnabled(not running)

    def history_dialog(self):
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("История измерений · SQLite")
        dialog.resize(760, 450)
        layout = QtWidgets.QVBoxLayout(dialog)
        rows = database.recent_measurements(self.connection)
        table = QtWidgets.QTableWidget(len(rows), 4, dialog)
        table.setHorizontalHeaderLabels(["Сеанс", "Время (UTC)", "Шум, %", "Уровень"])
        table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        table.verticalHeader().hide()
        table.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background: #263449; color: #EAF0F6; padding: 6px; }"
        )
        table.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        for row_index, (session, timestamp, percent, level) in enumerate(rows):
            for column, value in enumerate((session, timestamp, percent, LEVELS[level])):
                table.setItem(row_index, column, QtWidgets.QTableWidgetItem(str(value)))
        layout.addWidget(table)
        return dialog

    def show_history(self):
        self.history_dialog().exec()

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)


def main():
    app = QtWidgets.QApplication(sys.argv)
    with closing(database.connect()) as connection:
        window = Monitor(connection)
        window.show()
        return app.exec()


if __name__ == "__main__":
    sys.exit(main())
