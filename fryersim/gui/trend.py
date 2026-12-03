"""Trend chart: one panel per unit, objects added/removed live."""
from __future__ import annotations

import time

import pyqtgraph as pg
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..i18n import tr

PALETTE = ["#4fd1c5", "#f6c85f", "#e8553e", "#3e8ee8", "#b48ef0", "#3ecf6e", "#ff8fab",
           "#f39c12", "#9ad0f5", "#c0ca33", "#ffffff", "#ff6f61", "#7bdff2", "#d4a5ff"]

WINDOWS = {"1 min": 60, "5 min": 300, "15 min": 900, "1 h": 3600}


class TrendWidget(QWidget):
    changed = Signal(list)  # tags currently in the chart

    def __init__(self, template, engine, parent=None):
        super().__init__(parent)
        self.tpl, self.engine = template, engine
        self.tags: list[str] = []
        self.curves: dict[str, pg.PlotDataItem] = {}
        self.plots: dict[str, pg.PlotItem] = {}
        self.paused = False
        self.color = {s.tag: PALETTE[i % len(PALETTE)] for i, s in enumerate(template.signals)}

        pg.setConfigOptions(antialias=True, background="#101820", foreground="#c9d6e3")
        self.glw = pg.GraphicsLayoutWidget()
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("trend.window")))
        self.win = QComboBox()
        self.win.addItems(list(WINDOWS))
        self.win.setCurrentText("5 min")
        bar.addWidget(self.win)
        self.btn_pause = QPushButton(tr("trend.pause"))
        self.btn_pause.setCheckable(True)
        self.btn_pause.toggled.connect(self._pause)
        bar.addWidget(self.btn_pause)
        bar.addStretch(1)
        self.lbl = QLabel("")
        bar.addWidget(self.lbl)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(bar)
        lay.addWidget(self.glw)

    # ------------------------------------------------------------------
    def _panel_key(self, tag):
        s = self.tpl.get(tag)
        if s.is_bool or s.enum:
            return tr("trend.states")
        return s.unit or tr("trend.no_unit")

    def _pause(self, on):
        self.paused = on
        self.btn_pause.setText(tr("trend.resume") if on else tr("trend.pause"))

    def has(self, tag):
        return tag in self.tags

    def add(self, tag: str):
        tag = self.tpl.get(tag).tag
        if tag in self.tags:
            return
        self.tags.append(tag)
        self._rebuild()

    def remove(self, tag: str):
        tag = tag.upper()
        if tag in self.tags:
            self.tags.remove(tag)
            self._rebuild()

    def set_tags(self, tags):
        self.tags = [t for t in dict.fromkeys(t.upper() for t in tags) if t in self.tpl.by_tag]
        self._rebuild()

    def _rebuild(self):
        self.glw.clear()
        self.plots.clear()
        self.curves.clear()
        order: list[str] = []
        for t in self.tags:
            k = self._panel_key(t)
            if k not in order:
                order.append(k)
        first = None
        for row, key in enumerate(order):
            axis = pg.DateAxisItem(orientation="bottom")
            pl = self.glw.addPlot(row=row, col=0, axisItems={"bottom": axis})
            pl.showGrid(x=True, y=True, alpha=0.2)
            pl.setLabel("left", key)
            pl.addLegend(offset=(5, 5), labelTextSize="8pt")
            if first is None:
                first = pl
            else:
                pl.setXLink(first)
            self.plots[key] = pl
        for t in self.tags:
            s = self.tpl.get(t)
            pl = self.plots[self._panel_key(t)]
            pen = pg.mkPen(self.color[t], width=2)
            label = f"{t} - {s.name}"
            if s.is_bool or s.enum:
                c = pl.plot([], [], pen=pen, name=label, stepMode=None)
            else:
                c = pl.plot([], [], pen=pen, name=label)
            self.curves[t] = c
        self.lbl.setText(tr("trend.count", n=len(self.tags)))
        self.refresh(force=True)
        self.changed.emit(list(self.tags))

    def refresh(self, force=False):
        if self.paused and not force:
            return
        span = WINDOWS[self.win.currentText()]
        t0 = self.engine.t0
        now = time.time()
        for tag, c in self.curves.items():
            data = [(t + t0, v) for t, v in self.engine.history[tag] if now - (t + t0) <= span]
            if data:
                xs, ys = zip(*data)
                c.setData(list(xs), list(ys))
            else:
                c.setData([], [])
        for pl in self.plots.values():
            pl.setXRange(now - span, now, padding=0)

    def export_csv(self, path):
        import csv
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            tags = self.tags or [s.tag for s in self.tpl.signals]
            w.writerow([tr("trend.time")] + tags)
            series = {t: dict(self.engine.history[t]) for t in tags}
            times = sorted({t for d in series.values() for t in d})
            for t in times:
                stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t + self.engine.t0))
                w.writerow([stamp] + [series[tag].get(t, "") for tag in tags])
