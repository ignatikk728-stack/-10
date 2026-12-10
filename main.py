import sqlite3
import sys
from contextlib import closing

import serial
from serial.tools import list_ports
from PyQt6 import QtCore, QtWidgets, uic

import database


LEVELS = {"below_low": "ниже низкого порога", "low": "низкий", "medium": "средний", "high": "высокий"}


class Monitor(QtWidgets.QMainWindow):
    def __init__(self, connection):
        super().__init__()
        uic.loadUi(str(database.ROOT / "untitled.ui"), self)
        self.setWindowTitle("Контроль уровня шума")
        self.connection = connection
        self.session_id = None
        self.arduino = None
        self.pending = b""
        self.timer = QtCore.QTimer(self, interval=50)
        self.timer.timeout.connect(self.sample)
        self.low = self.spinBox
        self.high = self.spin_low
        self.medium = self.spinBox_2
        self.low.setPrefix("Низкий от ")
        self.low.setRange(0, 98)
        self.medium.setRange(1, 99)
        self.high.setRange(2, 100)
        self.high.setPrefix("Высокий от ")
        self.medium.setPrefix("Средний от ")
        for threshold in (self.low, self.medium, self.high):
            threshold.valueChanged.connect(self.update_threshold_ranges)
        self.update_threshold_ranges()
        self.statusbar.addWidget(QtWidgets.QLabel("Порт Arduino"))
        self.port = QtWidgets.QComboBox()
        self.statusbar.addWidget(self.port)
        self.refresh_button = QtWidgets.QPushButton("Обновить порты")
        self.statusbar.addWidget(self.refresh_button)
        self.refresh_button.clicked.connect(self.refresh_ports)
        self.refresh_ports()
        self.pushButton.clicked.connect(self.start)
        self.pushButton_2.clicked.connect(self.stop)
        self.pushButton_2.setEnabled(False)
        self.history_button = QtWidgets.QPushButton("История измерений")
        self.statusbar.addPermanentWidget(self.history_button)
        self.history_button.clicked.connect(self.show_history)
        self.progressBar.setValue(0)
        self.label_3.setText("—")
        self.label_8.setText("Мониторинг остановлен")

    def refresh_ports(self):
        previous = self.port.currentData()
        self.port.clear()
        ports = sorted(list_ports.comports())
        if len(ports) != 1:
            self.port.addItem("Выберите порт" if ports else "Порты не найдены")
        for port in ports:
            self.port.addItem(f"{port.device} · {port.description}", port.device)
        index = self.port.findData(previous)
        if previous is not None and index >= 0:
            self.port.setCurrentIndex(index)

    def update_threshold_ranges(self):
        self.low.setMaximum(self.medium.value() - 1)
        self.medium.setRange(self.low.value() + 1, self.high.value() - 1)
        self.high.setMinimum(self.medium.value() + 1)

    def start(self):
        device = self.port.currentData()
        if device is None:
            QtWidgets.QMessageBox.warning(
                self, "Порт Arduino", "Подключите Arduino и выберите её порт."
            )
            return
        try:
            self.arduino = serial.Serial(device, baudrate=115200, timeout=0, write_timeout=0.1)
            self.arduino.reset_input_buffer()
            self.pending = b""
            self.session_id = database.start_session(
                self.connection, self.medium.value(), self.high.value(), low=self.low.value()
            )
        except (OSError, sqlite3.Error) as error:
            self.monitoring_error(error)
            return
        self.set_running(True)
        self.progressBar.setValue(0)
        self.label_3.setText("—")
        self.label_8.setText("Ожидание данных от Arduino")
        self.timer.start()

    def sample(self):
        try:
            count = min(self.arduino.in_waiting, 4096)
            if not count:
                return
            data = self.arduino.read(count)
            lines = (self.pending + data).split(b"\n")
            self.pending = lines.pop()
            if len(self.pending) > 32:
                self.pending = b"?"
            for line in lines:
                prefix, _, value = line.rstrip(b"\r").partition(b":")
                if prefix == b"NOISE" and 1 <= len(value) <= 3 and value.isdigit():
                    percent = int(value)
                    if percent <= 100:
                        self.record_sample(percent)
        except (OSError, sqlite3.Error) as error:
            self.monitoring_error(error)

    def record_sample(self, percent):
        level = database.record_measurement(self.connection, self.session_id, percent)
        # A fresh Uno can reset when the USB port opens. Send thresholds after it reports data.
        self.arduino.write(
            bytes((0xFE, self.low.value(), self.medium.value(), self.high.value()))
        )
        self.progressBar.setValue(percent)
        self.label_3.setText(f"{percent}%")
        self.label_8.setText(f"Уровень шума: {LEVELS[level]}")
        self.label_7.setText("Зуммер: тревога" if level == "high" else "Зуммер: выключен")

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
        if self.arduino is not None:
            try:
                self.arduino.close()
            except OSError as error:
                errors.append(str(error))
            self.arduino = None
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
        self.low.setEnabled(not running)
        self.high.setEnabled(not running)
        self.medium.setEnabled(not running)
        self.port.setEnabled(not running)
        self.refresh_button.setEnabled(not running)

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
