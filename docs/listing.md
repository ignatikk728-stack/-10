# Листинг программы

## main.py

```python
import random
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
        self.session_id = database.start_session(
            self.connection, self.medium.value(), self.high.value()
        )
        self.set_running(True)
        self.sample()
        self.timer.start()

    def sample(self):
        percent = random.randint(0, 100)
        level = database.record_measurement(self.connection, self.session_id, percent)
        self.progressBar.setValue(percent)
        self.label_3.setText(f"{percent}%")
        self.label_8.setText(f"Уровень шума: {LEVELS[level]}")
        self.label_7.setText("Зуммер: включён" if level == "high" else "Зуммер: выключен")

    def stop(self):
        if self.session_id is None:
            return
        self.timer.stop()
        database.finish_session(self.connection, self.session_id)
        self.session_id = None
        self.set_running(False)
        self.label_8.setText("Мониторинг остановлен")
        self.label_7.setText("Зуммер: выключен")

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
```

## database.py

```python
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def connect(path=ROOT / "noise.sqlite3"):
    connection = sqlite3.connect(path)
    try:
        connection.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    except Exception:
        connection.close()
        raise
    return connection


def start_session(connection, medium, high):
    with connection:
        cursor = connection.execute(
            "INSERT INTO monitoring_sessions (medium_threshold, high_threshold) VALUES (?, ?)",
            (medium, high),
        )
    return cursor.lastrowid


def finish_session(connection, session_id):
    with connection:
        connection.execute(
            """UPDATE monitoring_sessions
               SET ended_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE id = ? AND ended_at IS NULL""",
            (session_id,),
        )


def record_measurement(connection, session_id, percent):
    with connection:
        cursor = connection.execute(
            "INSERT INTO measurements (session_id, noise_percent) VALUES (?, ?)",
            (session_id, percent),
        )
        return connection.execute(
            "SELECT noise_level FROM measurement_history WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()[0]


def recent_measurements(connection):
    return connection.execute(
        """SELECT session_id, measured_at, noise_percent, noise_level
           FROM measurement_history
           ORDER BY measured_at DESC, id DESC LIMIT 20"""
    ).fetchall()
```

## schema.sql

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS monitoring_sessions (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ended_at TEXT,
    medium_threshold INTEGER NOT NULL CHECK (medium_threshold BETWEEN 1 AND 99),
    high_threshold INTEGER NOT NULL CHECK (
        high_threshold BETWEEN 2 AND 100 AND high_threshold > medium_threshold
    ),
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES monitoring_sessions(id),
    measured_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    noise_percent INTEGER NOT NULL CHECK (noise_percent BETWEEN 0 AND 100)
);

CREATE INDEX IF NOT EXISTS measurements_session_time
    ON measurements(session_id, measured_at, id);

CREATE VIEW IF NOT EXISTS measurement_history AS
SELECT m.id, m.session_id, m.measured_at, m.noise_percent,
       CASE
           WHEN m.noise_percent >= s.high_threshold THEN 'high'
           WHEN m.noise_percent >= s.medium_threshold THEN 'medium'
           ELSE 'low'
       END AS noise_level
FROM measurements AS m
JOIN monitoring_sessions AS s ON s.id = m.session_id;
```

## queries.sql

```sql
-- Последние 20 измерений.
SELECT id, session_id, measured_at, noise_percent, noise_level
FROM measurement_history
ORDER BY measured_at DESC, id DESC
LIMIT 20;

-- Минимум, среднее, максимум и число превышений по каждому сеансу.
SELECT s.id, s.started_at, s.ended_at, COUNT(h.id) AS sample_count,
       MIN(h.noise_percent) AS minimum,
       ROUND(AVG(h.noise_percent), 1) AS average,
       MAX(h.noise_percent) AS maximum,
       COUNT(CASE WHEN h.noise_level = 'high' THEN 1 END) AS high_count
FROM monitoring_sessions AS s
LEFT JOIN measurement_history AS h ON h.session_id = s.id
GROUP BY s.id
ORDER BY s.id DESC;

-- Измерения, при которых сработал индикатор зуммера.
SELECT session_id, measured_at, noise_percent
FROM measurement_history
WHERE noise_level = 'high'
ORDER BY measured_at DESC, id DESC;
```
