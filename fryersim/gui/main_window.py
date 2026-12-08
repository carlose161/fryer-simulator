"""Dashboard main window."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFileDialog, QHeaderView, QInputDialog, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
                               QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QToolBar, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from ..commands import CommandProcessor, help_text
from ..engine import MODES, Engine, mode_label
from ..i18n import LANGUAGES, get_language, set_language, tr
from ..signals import MachineTemplate
from .synoptic_fryer import FryerSynoptic
from .trend import TrendWidget

SYNOPTICS = {"fryer": FryerSynoptic}

STYLE = """
QMainWindow, QWidget { background: #16202b; color: #e8eef4; font-family: 'Segoe UI', Arial; font-size: 10pt; }
QToolBar { background: #0f1720; border-bottom: 1px solid #2c3e50; spacing: 6px; padding: 4px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QListWidget, QTreeWidget, QTableWidget {
  background: #0f1720; border: 1px solid #2c3e50; border-radius: 4px; padding: 3px; selection-background-color: #2b5d9c; }
QPushButton { background: #24384d; border: 1px solid #3b5670; border-radius: 4px; padding: 5px 12px; }
QPushButton:hover { background: #2f4a66; }
QPushButton#start { background: #1f6b3a; } QPushButton#stop { background: #7a2a22; } QPushButton#reset { background: #7a5a12; }
QTabWidget::pane { border: 1px solid #2c3e50; } QTabBar::tab { background: #0f1720; padding: 6px 14px; border: 1px solid #2c3e50; }
QTabBar::tab:selected { background: #24384d; }
QHeaderView::section { background: #0f1720; color: #8aa0b4; border: 0; border-bottom: 1px solid #2c3e50; padding: 4px; }
QMenuBar, QMenu { background: #0f1720; color: #e8eef4; } QMenu::item:selected, QMenuBar::item:selected { background: #2b5d9c; }
QSplitter::handle { background: #2c3e50; }
QToolBar#demo { background: #2a1d0c; border-bottom: 1px solid #a8641a; }
QLabel#demo_badge { background: #e08a1e; color: #16202b; font-weight: bold; border-radius: 4px; padding: 3px 8px; }
QPushButton#demo_btn { background: #8a4f12; border: 1px solid #e08a1e; font-weight: bold; }
QPushButton#demo_btn:hover { background: #a8641a; }
QPushButton:disabled, QComboBox:disabled, QSpinBox:disabled { color: #5c6b7a; }
"""

DEMO_FACTORS = (1, 2, 5, 10, 20)


class Bridge(QObject):
    """Passes events from the communication thread to the GUI thread."""
    values = Signal(dict, float)
    status = Signal(str, bool)
    log = Signal(str)


class ObjectsDialog(QDialog):
    """Selection of the objects (predefined variables) shown in the chart."""

    def __init__(self, tpl: MachineTemplate, selected: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("dlg.objects_title"))
        self.resize(540, 560)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(tr("dlg.objects_hdr").split("|"))
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        for group, sigs in tpl.groups().items():
            gi = QTreeWidgetItem(self.tree, [group])
            gi.setFlags(gi.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable)
            for s in sigs:
                it = QTreeWidgetItem(gi, [s.tag, s.name, s.unit])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if s.tag in selected else Qt.Unchecked)
            gi.setExpanded(True)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("dlg.objects_hint")))
        lay.addWidget(self.tree)
        lay.addWidget(bb)

    def selected(self) -> list[str]:
        out = []
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                if g.child(j).checkState(0) == Qt.Checked:
                    out.append(g.child(j).text(0))
        return out


class MainWindow(QMainWindow):
    """The engine is created outside the window so the language can be changed
    (the window is rebuilt) without dropping the PLC connection."""

    def __init__(self, template: MachineTemplate, engine: Engine | None = None, previous: "MainWindow | None" = None):
        super().__init__()
        self.tpl = template
        self.settings = QSettings("FryerSim", "Dashboard")
        self.engine = engine or Engine(template)
        self.bridge = Bridge()
        self.engine.on_values = self.bridge.values.emit
        self.engine.on_status = self.bridge.status.emit
        self.engine.on_log = self.bridge.log.emit
        self.bridge.values.connect(self._on_values)
        self.bridge.status.connect(self._on_status)
        self.bridge.log.connect(self._log)
        self.alarm_state: dict[str, int] = {}
        self._replaced = False

        self.setWindowTitle(tr("gui.title", name=template.name))
        self.resize(1560, 960)
        self.setStyleSheet(STYLE)

        self.trend = TrendWidget(template, self.engine)
        self.cmd = CommandProcessor(self.engine, self.trend.add, self.trend.remove, lambda: list(self.trend.tags))
        syn_cls = SYNOPTICS.get(template.machine.get("synoptic", ""), None)
        self.synoptic = syn_cls(template) if syn_cls else QLabel(tr("gui.no_synoptic"))
        if syn_cls:
            self.synoptic.write_requested.connect(self.ask_write)

        self._build_toolbar()
        self._build_central()
        self._build_menus()
        self.trend.changed.connect(self._on_trend_changed)

        saved = self.settings.value(f"trend/{template.id}")
        self.trend.set_tags(saved if isinstance(saved, list) and saved else template.default_trend)

        self.refresh_timer = QTimer(self, interval=500, timeout=self.trend.refresh)
        self.refresh_timer.start()

        if previous is not None:
            self._take_over(previous)
        else:
            self._log(tr("gui.ready"))

    # ================================================================== build
    def _build_toolbar(self):
        tb = QToolBar("Connection")
        tb.setMovable(False)
        self.addToolBar(tb)
        tb.addWidget(QLabel(tr("gui.mode")))
        self.cb_mode = QComboBox()
        for k in MODES:
            self.cb_mode.addItem(mode_label(k), k)
        self.cb_mode.currentIndexChanged.connect(self._mode_changed)
        tb.addWidget(self.cb_mode)
        tb.addWidget(QLabel(tr("gui.ip")))
        self.ed_ip = QLineEdit(self.settings.value("ip", "192.168.1.10"))
        self.ed_ip.setFixedWidth(120)
        tb.addWidget(self.ed_ip)
        tb.addWidget(QLabel(tr("gui.port")))
        self.sp_port = QSpinBox(maximum=65535, value=int(self.settings.value("port", 502)))
        tb.addWidget(self.sp_port)
        tb.addWidget(QLabel(tr("gui.unit")))
        self.sp_unit = QSpinBox(minimum=0, maximum=255, value=int(self.settings.value("unit", self.tpl.unit_id)))
        tb.addWidget(self.sp_unit)
        tb.addWidget(QLabel(tr("gui.cycle")))
        self.sp_period = QSpinBox(minimum=100, maximum=10000, singleStep=100, value=int(self.settings.value("period", 500)))
        tb.addWidget(self.sp_period)
        self.btn_conn = QPushButton(tr("gui.connect"))
        self.btn_conn.clicked.connect(self.toggle_connection)
        tb.addWidget(self.btn_conn)

        self.addToolBarBreak()
        tb = QToolBar("Commands")
        tb.setMovable(False)
        self.addToolBar(tb)
        for key, name, fn in (("gui.start", "start", lambda: self.engine.write("CMD_ENABLE", 1)),
                              ("gui.stop", "stop", lambda: self.engine.write("CMD_ENABLE", 0)),
                              ("gui.reset", "reset", lambda: self.engine.write("CMD_ALARM_RESET", 1))):
            b = QPushButton(tr(key), objectName=name)
            b.clicked.connect(fn)
            tb.addWidget(b)
        tb.addSeparator()
        tb.addWidget(QLabel(tr("gui.speed")))
        self.sp_speed = QDoubleSpinBox(minimum=0.1, maximum=60, value=1.0, singleStep=1, suffix=" x")
        self.sp_speed.valueChanged.connect(lambda v: setattr(self.engine.fakeplc, "speed", v) if self.engine.fakeplc else None)
        tb.addWidget(self.sp_speed)
        tb.addSeparator()
        tb.addWidget(QLabel(tr("gui.language")))
        self.cb_lang = QComboBox()
        for code, label in LANGUAGES.items():
            self.cb_lang.addItem(label, code)
        self.cb_lang.setCurrentIndex(self.cb_lang.findData(get_language()))
        self.cb_lang.currentIndexChanged.connect(lambda _i: self.change_language(self.cb_lang.currentData()))
        tb.addWidget(self.cb_lang)
        tb.addSeparator()
        self.lbl_status = QLabel("  ● " + tr("eng.disconnected"))
        self.lbl_status.setStyleSheet("color:#8aa0b4; font-weight:bold;")
        tb.addWidget(self.lbl_status)
        self._build_demo_toolbar()
        self._mode_changed()

    def _build_demo_toolbar(self):
        """Demo controls (client presentations): faster oil heating and direct oil temperature."""
        self.addToolBarBreak()
        tb = QToolBar("Demo", objectName="demo")
        tb.setMovable(False)
        self.addToolBar(tb)
        tb.addWidget(QLabel(tr("gui.demo"), objectName="demo_badge"))
        tb.addWidget(QLabel(tr("gui.demo_speed")))
        self.cb_demo = QComboBox()
        for f in DEMO_FACTORS:
            self.cb_demo.addItem(f"x{f}", f)
        self.cb_demo.setToolTip(tr("gui.demo_speed_tip"))
        self.cb_demo.currentIndexChanged.connect(self._apply_demo_speed)
        tb.addWidget(self.cb_demo)
        tb.addSeparator()
        tb.addWidget(QLabel(tr("gui.preheat_t")))
        self.sp_oil = QSpinBox(minimum=20, maximum=230, value=177, suffix=" °C")
        self.sp_oil.setToolTip(tr("gui.preheat_tip"))
        tb.addWidget(self.sp_oil)
        self.demo_widgets = [self.cb_demo, self.sp_oil]
        for key, arg in (("gui.preheat_l", "L"), ("gui.preheat_r", "R"), ("gui.preheat_both", "")):
            b = QPushButton(tr(key), objectName="demo_btn")
            b.setToolTip(tr("gui.preheat_tip"))
            b.clicked.connect(lambda _c=False, a=arg: self._log(self.cmd.execute(f"preheat {a} {self.sp_oil.value()}")))
            tb.addWidget(b)
            self.demo_widgets.append(b)

    def _apply_demo_speed(self, *_):
        model = self.engine.sim_model
        if model is not None and "demo_x" in model.params:
            self._log(self.cmd.execute(f"demo {self.cb_demo.currentData()}"))

    def _update_demo(self):
        model = self.engine.sim_model if self.engine.running else None
        on = model is not None
        for w in self.demo_widgets:
            w.setEnabled(on)
        if on and "demo_x" in model.params:
            i = self.cb_demo.findData(int(round(model.params["demo_x"])))
            if i >= 0 and i != self.cb_demo.currentIndex():
                self.cb_demo.blockSignals(True)
                self.cb_demo.setCurrentIndex(i)
                self.cb_demo.blockSignals(False)

    def _build_central(self):
        cols = tr("gui.cols").split("|")
        self.table = QTableWidget(len(self.tpl.signals), len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.row_of: dict[str, int] = {}
        mono = QFont("Consolas", 10)
        for r, s in enumerate(self.tpl.signals):
            self.row_of[s.tag] = r
            chk = QCheckBox()
            chk.setStyleSheet("margin-left:12px;")
            chk.toggled.connect(lambda on, t=s.tag: self.trend.add(t) if on else self.trend.remove(t))
            self.table.setCellWidget(r, 0, chk)
            addr = f"{s.area.upper()} {s.address + self.tpl.address_offset}"
            for c, txt in ((1, s.tag), (2, s.name), (3, "---"), (4, s.access), (5, f"{addr}  {s.type}"), (6, s.group)):
                it = QTableWidgetItem(txt)
                if c == 3:
                    it.setFont(mono)
                    if s.writable:
                        it.setForeground(QColor("#f6c85f"))
                        it.setToolTip(tr("gui.dbl_write"))
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(3, 170)
        self.table.cellDoubleClicked.connect(lambda r, c: self.ask_write(self.table.item(r, 1).text()))
        self.ed_filter = QLineEdit(placeholderText=tr("gui.filter"))
        self.ed_filter.textChanged.connect(self._filter_table)
        vars_w = QWidget()
        vl = QVBoxLayout(vars_w)
        vl.setContentsMargins(4, 4, 4, 4)
        vl.addWidget(self.ed_filter)
        vl.addWidget(self.table)

        self.console = QPlainTextEdit(readOnly=True)
        self.console.setFont(QFont("Consolas", 10))
        self.console.setMaximumBlockCount(5000)
        self.ed_cmd = QLineEdit(placeholderText=tr("gui.cmd_ph"))
        self.ed_cmd.setFont(QFont("Consolas", 10))
        words = ["help", "list", "read", "write", "info", "add", "remove", "trend", "start", "stop", "reset",
                 "cook", "cancel", "filter", "idle", "alarms", "raw", "fault", "sim", "speed", "demo", "preheat", "shift", "clear"] + [s.tag for s in self.tpl.signals]
        comp = QCompleter(words, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        self.ed_cmd.setCompleter(comp)
        self.ed_cmd.returnPressed.connect(self._run_command)
        self.ed_cmd.installEventFilter(self)
        self.cmd_hist: list[str] = []
        self.cmd_pos = 0
        cons_w = QWidget()
        cl = QVBoxLayout(cons_w)
        cl.setContentsMargins(4, 4, 4, 4)
        cl.addWidget(self.console)
        cl.addWidget(self.ed_cmd)

        self.alarm_list = QListWidget()
        self.alarm_list.setFont(QFont("Consolas", 10))
        al_w = QWidget()
        al = QVBoxLayout(al_w)
        al.setContentsMargins(4, 4, 4, 4)
        al.addWidget(QLabel(tr("gui.alarm_hist")))
        al.addWidget(self.alarm_list)
        b = QPushButton(tr("gui.reset"), objectName="reset")
        b.clicked.connect(lambda: self.engine.write("CMD_ALARM_RESET", 1))
        al.addWidget(b)

        self.tabs = QTabWidget()
        self.tabs.addTab(cons_w, tr("gui.tab_console"))
        self.tabs.addTab(vars_w, tr("gui.tab_vars"))
        self.tabs.addTab(al_w, tr("gui.tab_alarms"))

        top = QSplitter(Qt.Horizontal)
        top.addWidget(self.synoptic)
        top.addWidget(self.trend)
        top.setSizes([820, 740])
        main = QSplitter(Qt.Vertical)
        main.addWidget(top)
        main.addWidget(self.tabs)
        main.setSizes([600, 320])
        self.setCentralWidget(main)

    def _build_menus(self):
        mb = self.menuBar()
        m = mb.addMenu(tr("gui.m_file"))
        m.addAction(tr("gui.export_map"), self.export_map)
        m.addAction(tr("gui.export_trend"), self.export_trend)
        m.addSeparator()
        m.addAction(tr("gui.quit"), self.close, QKeySequence.Quit)

        self.m_obj = mb.addMenu(tr("gui.m_objects"))
        self.m_obj.addAction(tr("gui.objects_dlg"), self.objects_dialog, QKeySequence("Ctrl+O"))
        self.m_obj.addAction(tr("gui.objects_default"), lambda: self.trend.set_tags(self.tpl.default_trend))
        self.m_obj.addAction(tr("gui.objects_clear"), lambda: self.trend.set_tags([]))
        self.m_obj.addSeparator()
        self.obj_actions: dict[str, QAction] = {}
        for group, sigs in self.tpl.groups().items():
            sub = self.m_obj.addMenu(group)
            for s in sigs:
                a = QAction(f"{s.tag}  -  {s.name}", self, checkable=True)
                a.toggled.connect(lambda on, t=s.tag: self.trend.add(t) if on else self.trend.remove(t))
                sub.addAction(a)
                self.obj_actions[s.tag] = a

        self.m_sim = mb.addMenu(tr("gui.m_sim"))
        self.m_sim.aboutToShow.connect(self._fill_sim_menu)

        lm = mb.addMenu(tr("gui.m_lang"))
        grp = QActionGroup(self)
        for code, label in LANGUAGES.items():
            a = QAction(label, self, checkable=True, checked=(code == get_language()))
            a.triggered.connect(lambda _c=False, c=code: self.change_language(c))
            grp.addAction(a)
            lm.addAction(a)

        h = mb.addMenu(tr("gui.m_help"))
        h.addAction(tr("gui.help_cmds"), lambda: QMessageBox.information(self, tr("gui.commands"), help_text()))
        h.addAction(tr("gui.about"), lambda: QMessageBox.about(
            self, tr("gui.about"), tr("gui.about_text", name=self.tpl.name, file=self.tpl.path.name)))

    def _fill_sim_menu(self):
        self.m_sim.clear()
        model = self.engine.sim_model
        if model is None:
            a = self.m_sim.addAction(tr("gui.sim_need_conn"))
            a.setEnabled(False)
            return
        fm = self.m_sim.addMenu(tr("gui.inject"))
        for k in model.FAULTS:
            a = QAction(f"{k}: {model.fault_text(k)}", self, checkable=True, checked=model.faults[k])
            a.toggled.connect(lambda on, name=k: (model.set_fault(name, on),
                                                  self._log(tr("cmd.fault_on" if on else "cmd.fault_off", name=name))))
            fm.addAction(a)
        pm = self.m_sim.addMenu(tr("gui.params"))
        for k in model.PARAMS:
            pm.addAction(f"{k} = {model.params.get(k)}   ({model.param_text(k)})",
                         lambda name=k: self._ask_param(name, model.param_text(name)))

    def _ask_param(self, name, desc):
        txt, ok = QInputDialog.getText(self, tr("gui.param_title"), f"{desc}\n{name} =")
        if ok and txt:
            self._log(self.cmd.execute(f"sim {name} {txt}"))

    # ================================================================== language
    def change_language(self, code: str):
        if code == get_language():
            return
        set_language(code)
        self.settings.setValue("language", code)
        new = MainWindow(self.tpl, self.engine, previous=self)
        QApplication.instance().main_window = new  # keep a reference to the new window
        new.show()
        self._replaced = True
        self.close()

    def _take_over(self, old: "MainWindow"):
        """Copies the state of the previous window (connection, console, alarms)."""
        self.setGeometry(old.geometry())
        if old.isMaximized():
            self.showMaximized()
        self.cb_mode.setCurrentIndex(old.cb_mode.currentIndex())
        self.ed_ip.setText(old.ed_ip.text())
        self.sp_port.setValue(old.sp_port.value())
        self.sp_unit.setValue(old.sp_unit.value())
        self.sp_period.setValue(old.sp_period.value())
        self.sp_speed.blockSignals(True)
        self.sp_speed.setValue(old.sp_speed.value())
        self.sp_speed.blockSignals(False)
        self.cb_demo.blockSignals(True)
        self.cb_demo.setCurrentIndex(old.cb_demo.currentIndex())
        self.cb_demo.blockSignals(False)
        self.sp_oil.setValue(old.sp_oil.value())
        self.console.setPlainText(old.console.toPlainText())
        QTimer.singleShot(0, lambda: self.console.verticalScrollBar().setValue(
            self.console.verticalScrollBar().maximum()))
        self.cmd_hist = list(old.cmd_hist)
        self.cmd_pos = len(self.cmd_hist)
        for i in range(old.alarm_list.count()):
            it = old.alarm_list.item(i)
            new_it = QListWidgetItem(it.text())
            new_it.setForeground(it.foreground())
            self.alarm_list.addItem(new_it)
        self.alarm_state = dict(old.alarm_state)
        self.trend.win.setCurrentIndex(old.trend.win.currentIndex())
        self.tabs.setCurrentIndex(old.tabs.currentIndex())
        if self.engine.running:
            self.btn_conn.setText(tr("gui.disconnect"))
            self.cb_mode.setEnabled(False)
            self.lbl_status.setText("  ● " + tr("eng.connected", addr=f"{self.engine.link.host}:{self.engine.link.port}",
                                                 mode=mode_label(self.engine.mode)))
            self.lbl_status.setStyleSheet("color:#3ecf6e; font-weight:bold;")
            self._on_values(dict(self.engine.values), 0)
        self._update_demo()
        self._log(tr("gui.lang_changed"))

    # ================================================================== connection
    def _mode_changed(self):
        sim = self.cb_mode.currentData() == "sim"
        for w in (self.ed_ip, self.sp_port, self.sp_unit):
            w.setEnabled(not sim)
        self.sp_speed.setEnabled(sim)
        if hasattr(self, "demo_widgets"):
            self._update_demo()

    def toggle_connection(self):
        if self.engine.running:
            self.engine.stop()
            self.btn_conn.setText(tr("gui.connect"))
            self.cb_mode.setEnabled(True)
            self._update_demo()
            return
        mode = self.cb_mode.currentData()
        self.settings.setValue("ip", self.ed_ip.text())
        self.settings.setValue("port", self.sp_port.value())
        self.settings.setValue("unit", self.sp_unit.value())
        self.settings.setValue("period", self.sp_period.value())
        if mode == "hil":
            r = QMessageBox.question(self, tr("gui.hil_title"), tr("gui.hil_warn"))
            if r != QMessageBox.Yes:
                return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ok = self.engine.start(mode, self.ed_ip.text().strip(), self.sp_port.value(), self.sp_unit.value(),
                                   self.sp_period.value() / 1000)
        finally:
            QApplication.restoreOverrideCursor()
        if ok:
            self.btn_conn.setText(tr("gui.disconnect"))
            self.cb_mode.setEnabled(False)
            if self.engine.fakeplc:
                self.engine.fakeplc.speed = self.sp_speed.value()
            if self.cb_demo.currentData() != 1:
                self._apply_demo_speed()
        self._update_demo()

    def _on_status(self, msg, ok):
        col = "#3ecf6e" if ok else "#ff4d4d" if self.engine.running else "#8aa0b4"
        self.lbl_status.setText(f"  ● {msg}")
        self.lbl_status.setStyleSheet(f"color:{col}; font-weight:bold;")

    # ================================================================== data
    def _on_values(self, values: dict, t: float):
        if hasattr(self.synoptic, "set_values"):
            self.synoptic.set_values(values)
        for tag, v in values.items():
            r = self.row_of.get(tag)
            if r is not None:
                self.table.item(r, 3).setText(self.tpl.by_tag[tag].fmt(v))
        stamp = time.strftime("%H:%M:%S")
        for s in self.tpl.signals:
            if not s.alarm:
                continue
            cur = int(values.get(s.tag) or 0)
            prev = self.alarm_state.get(s.tag, 0)
            if cur != prev:
                state = tr("gui.alarm_active") if cur else tr("gui.alarm_normal")
                self.alarm_list.insertItem(0, f"{stamp}  {state}  {s.tag:<14} {s.name}")
                self.alarm_list.item(0).setForeground(QColor("#ff4d4d" if cur else "#3ecf6e"))
                if cur:
                    self._log(tr("gui.alarm", name=s.name))
            self.alarm_state[s.tag] = cur

    def _on_trend_changed(self, tags):
        for tag, a in self.obj_actions.items():
            a.blockSignals(True)
            a.setChecked(tag in tags)
            a.blockSignals(False)
        for tag, r in self.row_of.items():
            chk = self.table.cellWidget(r, 0)
            chk.blockSignals(True)
            chk.setChecked(tag in tags)
            chk.blockSignals(False)
        self.settings.setValue(f"trend/{self.tpl.id}", list(tags))

    def _filter_table(self, text):
        t = text.lower()
        for s in self.tpl.signals:
            hit = not t or t in s.tag.lower() or t in s.name.lower() or t in s.group.lower()
            self.table.setRowHidden(self.row_of[s.tag], not hit)

    # ================================================================== actions
    def ask_write(self, tag: str):
        s = self.tpl.get(tag)
        if not s.writable:
            self._log(tr("gui.read_only", tag=s.tag))
            return
        if not self.engine.running:
            self._log(tr("gui.connect_first"))
            return
        if s.pulse:  # buttons (cook, cancel, filter, idle, reset): write the pulse directly
            self.engine.write(s.tag, 1)
            return
        cur = self.engine.values.get(s.tag)
        title = tr("gui.write_title", tag=s.tag)
        if s.is_bool:
            txt, ok = QInputDialog.getItem(self, title, s.name, ["OFF", "ON"], int(bool(cur)), False)
        elif s.enum:
            items = list(s.enum.values())
            idx = list(s.enum).index(int(cur)) if cur is not None and int(cur) in s.enum else 0
            txt, ok = QInputDialog.getItem(self, title, s.name, items, idx, False)
        else:
            rng = f"  [{s.min} .. {s.max} {s.unit}]" if s.min is not None else ""
            val, ok = QInputDialog.getDouble(self, title, f"{s.name}{rng}",
                                             cur if cur is not None else (s.default or 0),
                                             s.min if s.min is not None else -1e9,
                                             s.max if s.max is not None else 1e9, 1)
            txt = str(val)
        if ok:
            try:
                self.engine.write(s.tag, s.parse(txt))
            except ValueError as e:
                self._log(tr("cmd.error", err=e))

    def objects_dialog(self):
        d = ObjectsDialog(self.tpl, self.trend.tags, self)
        if d.exec():
            self.trend.set_tags(d.selected())

    def export_map(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("gui.export_map_title"), f"modbus_map_{self.tpl.id}.csv", "CSV (*.csv)")
        if path:
            self.tpl.export_csv(path)
            self._log(tr("gui.map_exported", path=path))

    def export_trend(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("gui.export_trend_title"), "trends.csv", "CSV (*.csv)")
        if path:
            self.trend.export_csv(path)
            self._log(tr("gui.trend_exported", path=path))

    # ================================================================== console
    def _log(self, msg: str):
        self.console.appendPlainText(f"[{time.strftime('%H:%M:%S')}] {msg}")

    def _run_command(self):
        line = self.ed_cmd.text().strip()
        self.ed_cmd.clear()
        if not line:
            return
        self.cmd_hist.append(line)
        self.cmd_pos = len(self.cmd_hist)
        self.console.appendPlainText(f"> {line}")
        if line.lower() == "clear":
            self.console.clear()
            return
        out = self.cmd.execute(line)
        if out:
            self.console.appendPlainText(out)

    def eventFilter(self, obj, ev):
        if obj is self.ed_cmd and ev.type() == ev.Type.KeyPress and self.cmd_hist:
            if ev.key() == Qt.Key_Up:
                self.cmd_pos = max(0, self.cmd_pos - 1)
                self.ed_cmd.setText(self.cmd_hist[self.cmd_pos])
                return True
            if ev.key() == Qt.Key_Down:
                self.cmd_pos = min(len(self.cmd_hist), self.cmd_pos + 1)
                self.ed_cmd.setText(self.cmd_hist[self.cmd_pos] if self.cmd_pos < len(self.cmd_hist) else "")
                return True
        return super().eventFilter(obj, ev)

    def closeEvent(self, ev):
        self.refresh_timer.stop()
        if not self._replaced:
            self.engine.stop()
        super().closeEvent(ev)
