print('hello world')
print("отправил макет в гит")
import sys
from PyQt6 import QtWidgets, uic
app = QtWidgets.QApplication(sys.argv)
window = uic.loadUi("untitled.ui")
window.show()
sys.exit(app.exec())
