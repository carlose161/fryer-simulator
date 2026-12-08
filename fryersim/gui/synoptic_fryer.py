"""Animated synoptic of the automatic fryer (two vats, auto-lift baskets, filtration, ventless hood)."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ..i18n import tr

W, H = 1000.0, 600.0

C_BG = QColor("#16202b")
C_STEEL = QColor("#2c3e50")
C_EDGE = QColor("#5d7a96")
C_TEXT = QColor("#e8eef4")
C_DIM = QColor("#8aa0b4")
C_VAL = QColor("#4fd1c5")
C_SP = QColor("#f6c85f")
C_HEAT = QColor("#e8553e")
C_OK = QColor("#3ecf6e")
C_ALARM = QColor("#ff4d4d")
C_OFF = QColor("#6b7b8c")
C_OIL = QColor("#d9a62e")

STATE_COLORS = {0: C_OFF, 1: C_SP, 2: C_OK, 3: QColor("#ff9f43"), 4: C_OK, 5: QColor("#5aa9e6"),
                6: QColor("#b48ef0"), 7: QColor("#b48ef0"), 8: QColor("#b48ef0"), 9: C_ALARM}

VATS = {"L": (175.0, 415.0, 8.0), "R": (585.0, 825.0, 842.0)}   # vat x0, x1, side column x
VAT_TOP, VAT_BOT, FILL_Y = 215.0, 385.0, 232.0


def oil_color(t, alpha=215):
    """Fresh-oil yellow when cold, deep amber when hot."""
    if t is None:
        return QColor(C_OIL.red(), C_OIL.green(), C_OIL.blue(), alpha)
    x = max(0.0, min(1.0, (t - 30) / 160))
    c1, c2 = QColor("#e6c55a"), QColor("#c2560f")
    return QColor(int(c1.red() + (c2.red() - c1.red()) * x), int(c1.green() + (c2.green() - c1.green()) * x),
                  int(c1.blue() + (c2.blue() - c1.blue()) * x), alpha)


class FryerSynoptic(QWidget):
    """Shows the fryer state. Double-clicking a setpoint or a button emits write_requested(tag)."""

    write_requested = Signal(str)

    def __init__(self, template, parent=None):
        super().__init__(parent)
        self.tpl = template
        self.v: dict = {}
        self.fan_angle = 0.0
        self.pump_angle = 0.0
        self.phase = 0.0
        self.bubbles: dict[str, list[list[float]]] = {"L": [], "R": []}
        self.hotspots: list[tuple[QRectF, str]] = []
        self._scale, self._ox, self._oy = 1.0, 0.0, 0.0
        self.setMinimumSize(560, 340)
        self._rng = random.Random(1)
        self._timer = QTimer(self, interval=50, timeout=self._animate)
        self._timer.start()

    def set_values(self, values: dict):
        self.v = values
        self.update()

    def _g(self, tag, default=0.0):
        val = self.v.get(tag)
        return default if val is None else val

    def _animate(self):
        g = self._g
        self.fan_angle = (self.fan_angle + 30 * g("HOOD_AIRFLOW") / 850.0) % 360
        if g("PUMP_RUN"):
            self.pump_angle = (self.pump_angle + 35) % 360
        self.phase = (self.phase + 1.2) % 40
        for side, (x0, x1, _c) in VATS.items():
            bub = self.bubbles[side]
            lvl = g(f"OIL_LVL_{side}")
            oil_y = VAT_BOT - (VAT_BOT - FILL_Y) * lvl / 100.0
            frying = g(f"BSKT_POS_{side}") > 60 and int(g(f"VAT_STATE_{side}")) == 3
            rate = 3 if frying else (1 if g(f"HEAT_OUT_{side}") > 50 and lvl > 20 else 0)
            for _ in range(rate):
                bub.append([self._rng.uniform(x0 + 25, x1 - 25), VAT_BOT - 22, self._rng.uniform(1.5, 4.0)])
            for b in bub:
                b[1] -= 3.0 + b[2]
                b[0] += self._rng.uniform(-1, 1)
            self.bubbles[side] = [b for b in bub if b[1] > oil_y + 2][-80:]
        self.update()

    # ------------------------------------------------------------------ drawing helpers
    def _text(self, p, x, y, text, color=C_TEXT, size=11, bold=False, align=Qt.AlignLeft, w=200):
        f = QFont("Segoe UI", size)
        f.setBold(bold)
        p.setFont(f)
        p.setPen(color)
        if align == Qt.AlignCenter:
            p.drawText(QRectF(x - w / 2, y - size - 4, w, size * 2 + 6), Qt.AlignCenter, text)
        elif align == Qt.AlignRight:
            p.drawText(QRectF(x - w, y - size - 4, w, size * 2 + 6), Qt.AlignRight | Qt.AlignVCenter, text)
        else:
            p.drawText(QRectF(x, y - size - 4, w, size * 2 + 6), Qt.AlignLeft | Qt.AlignVCenter, text)

    def _tag_box(self, p, x, y, tag, label=None, w=118):
        """Label + value box of a signal. Writable ones can be edited with a double-click."""
        s = self.tpl.by_tag.get(tag)
        if s is None:
            return
        rect = QRectF(x, y, w, 40)
        writable = s.writable
        p.setPen(QPen(C_SP if writable else C_EDGE, 1.2))
        p.setBrush(QColor(10, 16, 24, 220))
        p.drawRoundedRect(rect, 5, 5)
        self._text(p, x + 6, y + 11, label or s.tag, C_SP if writable else C_DIM, 8, w=w - 8)
        self._text(p, x + 6, y + 28, s.fmt(self.v.get(tag)), C_SP if writable else C_VAL, 11, True, w=w - 8)
        if writable:
            self.hotspots.append((rect, tag))

    def _button(self, p, x, y, w, h, tag, label, color):
        """Pulse command button (double-click)."""
        if tag not in self.tpl.by_tag:
            return
        rect = QRectF(x, y, w, h)
        p.setPen(QPen(color, 1.4))
        p.setBrush(QColor(color.red(), color.green(), color.blue(), 60))
        p.drawRoundedRect(rect, 5, 5)
        f = QFont("Segoe UI")
        f.setBold(True)
        size = 8.0
        f.setPointSizeF(size)
        while QFontMetricsF(f).horizontalAdvance(label) > w - 6 and size > 5:   # long labels (es / fr)
            size -= 0.5
            f.setPointSizeF(size)
        p.setFont(f)
        p.setPen(C_TEXT)
        p.drawText(rect, Qt.AlignCenter, label)
        self.hotspots.append((rect, tag))

    def _valve(self, p, x, y, is_open, horizontal=False):
        """Bow-tie valve symbol: filled green when open, grey outline when closed."""
        col = C_OK if is_open else C_OFF
        p.setPen(QPen(col, 1.5))
        p.setBrush(col if is_open else QColor(10, 16, 24))
        d = 9
        if horizontal:
            a = QPolygonF([QPointF(x - d, y - d * .7), QPointF(x + d, y + d * .7), QPointF(x + d, y - d * .7),
                           QPointF(x - d, y + d * .7)])
        else:
            a = QPolygonF([QPointF(x - d * .7, y - d), QPointF(x + d * .7, y + d), QPointF(x - d * .7, y + d),
                           QPointF(x + d * .7, y - d)])
        p.drawPolygon(a)

    def _pipe(self, p, pts, active):
        pen = QPen(oil_color(150) if active else C_STEEL, 6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        path = QPainterPath(QPointF(*pts[0]))
        for pt in pts[1:]:
            path.lineTo(QPointF(*pt))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        if active:
            dash = QPen(QColor(255, 255, 255, 120), 2, Qt.DashLine)
            dash.setDashOffset(-self.phase)
            p.setPen(dash)
            p.drawPath(path)

    def _fan(self, p, cx, cy, r, angle, on, alarm=False):
        p.setPen(QPen(C_ALARM if alarm else (C_OK if on else C_OFF), 2.5))
        p.setBrush(QColor(10, 16, 24, 220))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.save()
        p.translate(cx, cy)
        p.rotate(angle)
        p.setBrush(C_OK if on else C_OFF)
        p.setPen(Qt.NoPen)
        k = r / 42.0
        for _ in range(4):
            p.rotate(90)
            blade = QPainterPath(QPointF(0, 0))
            blade.cubicTo(QPointF(12 * k, -8 * k), QPointF(30 * k, -10 * k), QPointF(34 * k, 2 * k))
            blade.cubicTo(QPointF(22 * k, 6 * k), QPointF(10 * k, 6 * k), QPointF(0, 0))
            p.drawPath(blade)
        p.restore()

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), C_BG)
        sc = min(self.width() / W, self.height() / H)
        ox, oy = (self.width() - W * sc) / 2, (self.height() - H * sc) / 2
        p.translate(ox, oy)
        p.scale(sc, sc)
        self._scale, self._ox, self._oy = sc, ox, oy
        self.hotspots = []
        g = self._g

        # --------- title, unit state, global buttons
        state = self.tpl.by_tag.get("UNIT_STATE")
        st = int(g("UNIT_STATE"))
        st_col = {0: C_OFF, 1: C_HEAT, 2: C_OK, 3: C_SP, 4: QColor("#5aa9e6"), 5: QColor("#9b8cff"),
                  9: C_ALARM}.get(st, C_OFF)
        self._text(p, 20, 24, self.tpl.name.upper(), C_TEXT, 14, True, w=560)
        p.setBrush(st_col)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(28, 54), 7, 7)
        self._text(p, 42, 54, state.fmt(st) if state else "", st_col, 11, True, w=260)
        if g("BUZZER"):
            self._text(p, 210, 54, "♪ BUZZER", C_SP, 10, True, w=120)
        self._button(p, 600, 14, 80, 38, "CMD_IDLE", tr("syn.btn_idle"), QColor("#5aa9e6"))
        self._button(p, 688, 14, 80, 38, "CMD_ALARM_RESET", tr("syn.btn_reset"), QColor("#d9a02b"))
        self._tag_box(p, 776, 12, "CMD_ENABLE", tr("syn.enable"), 216)

        # --------- settings
        self._text(p, 8, 72, tr("syn.setpoints"), C_SP, 7, True, w=300)
        self._tag_box(p, 8, 80, "SP_IDLE_T", tr("syn.sp_idle_t"), 150)
        self._tag_box(p, 8, 126, "SP_IDLE_DELAY", tr("syn.sp_idle_delay"), 150)
        self._tag_box(p, 842, 80, "SP_FILTER_BATCHES", tr("syn.sp_batches"), 150)
        self._tag_box(p, 842, 126, "SP_FILTER_TIME", tr("syn.sp_filter_time"), 150)

        self._draw_hood(p)
        for side in ("L", "R"):
            self._draw_vat(p, side)
        self._draw_filtration(p)

        # --------- alarm banner
        alarms = [s for s in self.tpl.signals if s.alarm and g(s.tag)]
        if alarms:
            r = QRectF(8, 552, 984, 42)
            p.setBrush(QColor(120, 20, 20, 225))
            p.setPen(QPen(C_ALARM, 1.5))
            p.drawRoundedRect(r, 6, 6)
            self._text(p, 20, 573, tr("syn.alarms") + "  |  ".join(s.name for s in alarms), QColor("#ffdede"),
                       10, True, w=960)
        p.end()

    def _draw_hood(self, p):
        g = self._g
        r = QRectF(175, 64, 650, 78)
        p.setPen(QPen(C_EDGE, 2))
        p.setBrush(C_STEEL)
        p.drawRoundedRect(r, 6, 6)
        self._text(p, 188, 77, tr("syn.hood"), C_DIM, 8, True, w=200)
        # grease baffle / opening towards the vats
        p.setPen(QPen(C_EDGE, 2))
        for i in range(16):
            x = 200 + i * 38
            p.drawLine(QPointF(x, 142), QPointF(x + 16, 152))
        # HEPA filter
        clog_alarm = bool(g("AL_HOOD_FILTER"))
        fr = QRectF(190, 88, 150, 46)
        filters_in = bool(g("HOOD_FILTERS_IN", 1))
        p.setPen(QPen(C_ALARM if clog_alarm else QColor("#c9d6e3"), 1.6, Qt.SolidLine if filters_in else Qt.DashLine))
        p.setBrush(QColor(10, 16, 24, 200) if filters_in else Qt.NoBrush)
        p.drawRect(fr)
        if filters_in:
            p.setPen(QPen(C_ALARM if clog_alarm else C_DIM, 1))
            for i in range(1, 15):
                p.drawLine(QPointF(fr.left() + i * 10, fr.top() + 2), QPointF(fr.left() + i * 10, fr.bottom() - 2))
        self._text(p, fr.center().x(), fr.center().y(), "HEPA", C_TEXT if filters_in else C_ALARM, 9, True,
                   Qt.AlignCenter, w=140)
        self._tag_box(p, 352, 88, "HOOD_FILTER_DP", tr("syn.hepa"), 110)
        self._tag_box(p, 470, 88, "HOOD_AIRFLOW", tr("syn.airflow"), 110)
        # safety badges
        for i, (ok, label) in enumerate(((filters_in, "INTERLOCK"), (not g("FIRE_DISCHARGED"), "ANSUL R-102"))):
            br = QRectF(590, 86 + i * 25, 120, 20)
            col = C_OK if ok else C_ALARM
            p.setPen(QPen(col, 1.2))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 50))
            p.drawRoundedRect(br, 4, 4)
            self._text(p, br.center().x(), br.center().y(), label, col, 8, True, Qt.AlignCenter, w=120)
        self._fan(p, 770, 103, 30, self.fan_angle, bool(g("HOOD_FAN")), bool(g("AL_HOOD_AIRFLOW")))

    def _draw_vat(self, p, side):
        g = self._g
        x0, x1, col_x = VATS[side]
        cx = (x0 + x1) / 2
        vs = int(g(f"VAT_STATE_{side}"))
        scol = STATE_COLORS.get(vs, C_OFF)
        temp = self.v.get(f"OIL_T_{side}")
        lvl = g(f"OIL_LVL_{side}")
        heat = g(f"HEAT_OUT_{side}")
        pos = g(f"BSKT_POS_{side}")

        # ---- tank and oil
        tank = QRectF(x0, VAT_TOP, x1 - x0, VAT_BOT - VAT_TOP)
        p.setPen(QPen(C_EDGE, 3))
        p.setBrush(QColor(10, 16, 24, 230))
        p.drawRect(tank)
        oil_y = VAT_BOT - (VAT_BOT - FILL_Y) * lvl / 100.0
        if lvl > 0.5:
            p.setPen(Qt.NoPen)
            p.setBrush(oil_color(temp))
            p.drawRect(QRectF(x0 + 2, oil_y, x1 - x0 - 4, VAT_BOT - oil_y - 2))
        p.setPen(QPen(C_DIM, 1, Qt.DashLine))
        p.drawLine(QPointF(x0 + 2, FILL_Y), QPointF(x0 + 30, FILL_Y))
        p.drawLine(QPointF(x1 - 30, FILL_Y), QPointF(x1 - 2, FILL_Y))

        # ---- heating elements (glow with the heater output)
        glow = QColor(C_OFF)
        if heat > 0.5:
            k = min(1.0, heat / 100.0)
            glow = QColor(int(110 + 145 * k), int(110 - 40 * k), int(120 - 90 * k))
        p.setPen(QPen(glow, 4))
        p.setBrush(Qt.NoBrush)
        for row in range(2):
            y = VAT_BOT - 30 + row * 12
            zz = QPainterPath(QPointF(x0 + 18, y))
            for i in range(1, 14):
                zz.lineTo(QPointF(x0 + 18 + i * (x1 - x0 - 36) / 13, y + (-6 if i % 2 else 0)))
            p.drawPath(zz)

        # ---- bubbles
        p.setPen(QPen(QColor(255, 250, 220, 170), 1))
        p.setBrush(QColor(255, 250, 220, 60))
        for bx, by, br in self.bubbles[side]:
            if by > oil_y:
                p.drawEllipse(QPointF(bx, by), br, br)

        # ---- basket on the auto-lift (0 % = up above the vat, 100 % = down in the oil)
        b_bot = 212 + (VAT_BOT - 12 - 212) * pos / 100.0
        b_top = b_bot - 56
        br = QRectF(cx - 80, b_top, 160, b_bot - b_top)
        lift_al = bool(g(f"AL_LIFT_{side}"))
        p.setPen(QPen(C_ALARM if lift_al else QColor("#c9d6e3"), 2))
        p.drawLine(QPointF(cx, 152), QPointF(cx, b_top))                  # lift rod
        p.setBrush(QColor(200, 210, 220, 40))
        p.drawRect(br)
        p.setPen(QPen(QColor(200, 210, 220, 140), 1))
        for i in range(1, 16):
            p.drawLine(QPointF(br.left() + i * 10, br.top()), QPointF(br.left() + i * 10, br.bottom()))
        for i in range(1, 6):
            p.drawLine(QPointF(br.left(), br.top() + i * 9.3), QPointF(br.right(), br.top() + i * 9.3))
        p.setPen(QPen(QColor("#d23b3b"), 5))                                # red handle as in the photo
        p.drawLine(QPointF(br.right(), br.top() + 6), QPointF(br.right() + 26, br.top() - 12))
        if b_bot > oil_y and lvl > 0.5:                                     # submerged part tinted by oil
            p.setPen(Qt.NoPen)
            p.setBrush(oil_color(temp, 120))
            p.drawRect(QRectF(br.left(), max(oil_y, br.top()), br.width(), b_bot - max(oil_y, br.top())))

        # ---- hi-limit badge
        if g(f"HL_TRIP_{side}"):
            hr = QRectF(cx - 95, VAT_TOP + 8, 190, 20)
            p.setPen(QPen(C_ALARM, 1.2))
            p.setBrush(QColor(120, 20, 20, 230))
            p.drawRoundedRect(hr, 4, 4)
            self._text(p, cx, hr.center().y(), tr("syn.hl"), QColor("#ffdede"), 8, True, Qt.AlignCenter, w=190)

        # ---- info line under the vat
        batches, maxb = int(g(f"BATCH_CNT_{side}")), int(g("SP_FILTER_BATCHES", 8))
        info = "   ".join((tr("syn.level", v=lvl), tr("syn.heat", v=heat), tr("syn.batches", n=batches, m=maxb)))
        self._text(p, cx, 398, info, C_DIM, 8, True, Qt.AlignCenter, w=x1 - x0 + 40)

        # ---- side column: controller "screen", temperatures, buttons
        name = tr("syn.left") if side == "L" else tr("syn.right")
        scr = QRectF(col_x, 168, 150, 70)
        p.setPen(QPen(scol, 1.6))
        p.setBrush(QColor(8, 12, 18, 240))
        p.drawRoundedRect(scr, 6, 6)
        self._text(p, col_x + 8, 180, name, C_DIM, 8, True, w=140)
        sig = self.tpl.by_tag.get(f"VAT_STATE_{side}")
        self._text(p, col_x + 8, 197, sig.fmt(vs).split(" (")[0] if sig else "", scol, 11, True, w=140)
        if vs == 3:
            rem = int(g(f"COOK_REMAIN_{side}"))
            self._text(p, col_x + 142, 222, f"{rem // 60}:{rem % 60:02d}", C_ALARM if rem <= 10 else C_TEXT, 17, True,
                       Qt.AlignRight, w=134)
        elif batches >= maxb and vs in (1, 2, 5):
            self._text(p, col_x + 8, 222, tr("syn.filter_due"), C_SP, 9, True, w=140)
        self._tag_box(p, col_x, 244, f"OIL_T_{side}", tr("syn.oil_t"), 150)
        self._tag_box(p, col_x, 290, f"SP_COOK_T_{side}", tr("syn.sp_t"), 150)
        self._tag_box(p, col_x, 336, f"SP_COOK_TIME_{side}", tr("syn.sp_time"), 150)
        bw = 48
        for i, (tag, key, colr) in enumerate(((f"CMD_COOK_{side}", "syn.btn_cook", C_OK),
                                              (f"CMD_CANCEL_{side}", "syn.btn_cancel", C_HEAT),
                                              (f"CMD_FILTER_{side}", "syn.btn_filter", QColor("#b48ef0")))):
            self._button(p, col_x + i * (bw + 3), 382, bw, 28, tag, tr(key), colr)

    def _draw_filtration(self, p):
        g = self._g
        pump = bool(g("PUMP_RUN"))
        pan_lvl = g("PAN_LVL")
        # return line: pump -> manifold -> return valves -> vats
        ret = {s: bool(g(f"RET_VALVE_{s}")) and pump for s in ("L", "R")}
        self._pipe(p, [(760, 478), (760, 456), (165, 456), (165, VAT_BOT - 14), (176, VAT_BOT - 14)], ret["L"])
        self._pipe(p, [(760, 456), (835, 456), (835, VAT_BOT - 14), (824, VAT_BOT - 14)], ret["R"])
        self._valve(p, 165, 432, bool(g("RET_VALVE_L")))
        self._valve(p, 835, 432, bool(g("RET_VALVE_R")))
        # drain lines: vats -> filter pan
        for side, (x0, x1, _c) in VATS.items():
            cx = (x0 + x1) / 2
            dr = bool(g(f"DRAIN_OPEN_{side}"))
            self._pipe(p, [(cx, 410), (cx, 478)], dr and g(f"OIL_LVL_{side}") > 0.5)
            p.setPen(QPen(C_STEEL, 3))
            p.drawLine(QPointF(cx, VAT_BOT + 2), QPointF(cx, 388))
            self._valve(p, cx, 432, dr)
            self._text(p, cx + 14, 432, f"{tr('syn.drain')} {tr('syn.open') if dr else tr('syn.closed')}",
                       C_OK if dr else C_DIM, 8, True, w=150)
        # filter pan
        pr = QRectF(250, 478, 420, 56)
        p.setPen(QPen(C_EDGE, 2))
        p.setBrush(QColor(10, 16, 24, 230))
        p.drawRect(pr)
        if pan_lvl > 0.5:
            h = (pr.height() - 4) * min(1.0, pan_lvl / 110.0)
            p.setPen(Qt.NoPen)
            p.setBrush(oil_color(120, 190))
            p.drawRect(QRectF(pr.left() + 2, pr.bottom() - 2 - h, pr.width() - 4, h))
        self._text(p, pr.left() + 8, pr.top() + 11, tr("syn.pan"), C_DIM, 8, True, w=200)
        s = self.tpl.by_tag.get("PAN_LVL")
        self._text(p, pr.right() - 8, pr.top() + 11, s.fmt(pan_lvl) if s else "", C_VAL, 9, True, Qt.AlignRight, w=120)
        # pan -> pump
        self._pipe(p, [(670, 520), (740, 520)], pump and pan_lvl > 1)
        self._fan(p, 760, 505, 20, self.pump_angle, pump, bool(g("AL_PUMP_OVL")))
        self._text(p, 790, 474, tr("syn.pump"), C_DIM, 8, True, w=120)
        self._tag_box(p, 790, 484, "PUMP_CURRENT", "A", 92)

    # ------------------------------------------------------------------ events
    def mouseDoubleClickEvent(self, ev):
        pos = ev.position()
        x = (pos.x() - self._ox) / self._scale
        y = (pos.y() - self._oy) / self._scale
        for rect, tag in self.hotspots:
            if rect.contains(QPointF(x, y)):
                self.write_requested.emit(tag)
                return
