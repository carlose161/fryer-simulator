"""Automatic Fryer Simulator - Modbus/TCP dashboard for Schneider M172 PLC.

Usage:
    python main.py                       # Simulation mode, internal virtual PLC
    python main.py --mode sim --connect  # start connected to the virtual PLC
    python main.py --mode hil --ip 192.168.1.50 --connect
    python main.py --lang es             # English (en), French (fr) or Spanish (es)
"""
import argparse
import sys

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from fryersim.gui.main_window import MainWindow
from fryersim.i18n import LANGUAGES, set_language
from fryersim.signals import load_template


def main():
    ap = argparse.ArgumentParser(description="Automatic fryer Modbus/TCP dashboard")
    ap.add_argument("--template", default="fryer_mb502_m172", help="template name or YAML path")
    ap.add_argument("--mode", choices=["sim", "plc", "hil"], default="sim")
    ap.add_argument("--ip", help="PLC IP address")
    ap.add_argument("--port", type=int, help="Modbus port (default 502)")
    ap.add_argument("--lang", choices=list(LANGUAGES), help="interface language")
    ap.add_argument("--connect", action="store_true", help="connect at start-up")
    a = ap.parse_args()

    app = QApplication(sys.argv)
    app.setApplicationName("Fryer Simulator")
    settings = QSettings("FryerSim", "Dashboard")
    lang = a.lang or settings.value("language", "en")
    set_language(lang)
    settings.setValue("language", lang)

    w = MainWindow(load_template(a.template))
    app.main_window = w
    w.cb_mode.setCurrentIndex(w.cb_mode.findData(a.mode))
    if a.ip:
        w.ed_ip.setText(a.ip)
    if a.port:
        w.sp_port.setValue(a.port)
    w.show()
    if a.connect:
        w.toggle_connection()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
