"""Elna 830 Studio — desktop editor za pripremu rama i direktno slanje na Elna eXpressive 830.

Funkcije:
- Otvaranje jednog ili više .jef / .jef+ fajlova (klik ili drag & drop direktno na ram)
- Izbor rama (RE28b, SQ20b, RE20b, SQ14b, 110×110, RE10b/FA10, 50×50, ili prilagođeni) + Auto ram
- Interaktivno pomeranje mišem po ramu (uz Snap na mrežu i Shift za zaključavanje ose)
- Rotacija ručkom direktno na ramu (+90°, -90°, 180° ili tačan ugao), ogledalo H/V, skala uz upozorenje za gustinu
- Kombinovanje više dizajna u jedan fajl, promena redosleda veza, dupliranje, skrivanje, promena boja konca
- Simulacija redosleda veza (Play / Pause / klizač), svetla/tamna tkanina, lenjiri u mm, Undo/Redo
- Snimanje čistog standardnog .jef fajla i direktno USB slanje na Elna eXpressive 830
"""

from __future__ import annotations

import math
import pathlib
import sys
import traceback
from typing import Optional

from PySide6.QtCore import (
    QEvent,
    QPointF,
    QRectF,
    QSettings,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsItem,
    QGraphicsScene,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStyle,
    QVBoxLayout,
    QWidget,
)

import elna_protocol as proto
import jef_codec as jc

APP_TITLE = "Elna 830 Studio"
APP_VERSION = "4.0.0"

STYLESHEET = """
QMainWindow, QWidget#rootWidget {
    background: #eef0f4;
    color: #111827;
    font-family: -apple-system, "SF Pro Text", "Helvetica Neue", sans-serif;
    font-size: 13px;
}
QWidget#topBar {
    background: #ffffff;
    border-bottom: 1px solid #d8dde6;
}
QWidget#playerBar {
    background: #ffffff;
    border-top: 1px solid #d8dde6;
}
QWidget#sidebar {
    background: #eef0f4;
    border-left: 1px solid #d8dde6;
}
QFrame#card {
    background: #ffffff;
    border: 1px solid #dce1ea;
    border-radius: 10px;
}
QLabel#cardTitle {
    font-size: 11px;
    font-weight: 700;
    color: #4b5563;
    letter-spacing: 0.4px;
}
QLabel#muted {
    color: #6b7280;
    font-size: 12px;
}
QLabel#warnText {
    color: #b91c1c;
    font-size: 11px;
    font-weight: 600;
}
QLabel#okText {
    color: #047857;
    font-size: 11px;
    font-weight: 600;
}
QLabel#usbPill {
    padding: 4px 10px;
    border-radius: 11px;
    font-size: 12px;
    font-weight: 600;
    background: #f3f4f6;
    color: #374151;
    border: 1px solid #e5e7eb;
}
QLabel#usbPill[state="ok"] {
    background: #ecfdf5;
    color: #065f46;
    border: 1px solid #a7f3d0;
}
QLabel#usbPill[state="err"] {
    background: #fef2f2;
    color: #991b1b;
    border: 1px solid #fecaca;
}
QPushButton {
    background: #f9fafb;
    border: 1px solid #cfd6e2;
    border-radius: 7px;
    padding: 5px 10px;
    color: #111827;
    font-weight: 500;
}
QPushButton:hover {
    background: #f0f3f8;
    border-color: #b6c0d1;
}
QPushButton:pressed {
    background: #e5eaf3;
}
QPushButton:disabled {
    color: #9ca3af;
    background: #f3f4f6;
    border-color: #e5e7eb;
}
QPushButton#primaryBtn {
    background: #2563eb;
    border: 1px solid #1d4ed8;
    color: #ffffff;
    font-weight: 600;
    padding: 6px 14px;
}
QPushButton#primaryBtn:hover {
    background: #1d4ed8;
}
QPushButton#primaryBtn:disabled {
    background: #93c5fd;
    border-color: #93c5fd;
}
QPushButton#toolToggle:checked {
    background: #dbeafe;
    border-color: #60a5fa;
    color: #1e40af;
    font-weight: 600;
}
QPushButton#miniBtn {
    padding: 3px 7px;
    font-size: 12px;
    border-radius: 6px;
}
QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit {
    background: #ffffff;
    border: 1px solid #cfd6e2;
    border-radius: 6px;
    padding: 4px 7px;
    color: #111827;
}
QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus, QLineEdit:focus {
    border-color: #2563eb;
}
QListWidget {
    background: #fafbfc;
    border: 1px solid #e2e6ee;
    border-radius: 7px;
    padding: 2px;
}
QListWidget::item {
    border-radius: 5px;
    padding: 4px 6px;
}
QListWidget::item:selected {
    background: #dbeafe;
    color: #1e3a8a;
}
QProgressBar {
    border: 1px solid #d1d5db;
    border-radius: 5px;
    background: #f3f4f6;
    height: 10px;
    text-align: center;
}
QProgressBar::chunk {
    background: #2563eb;
    border-radius: 4px;
}
QProgressBar#sizeBar[over="true"]::chunk {
    background: #dc2626;
}
QProgressBar#sizeBar[over="false"]::chunk {
    background: #059669;
}
QPlainTextEdit#logBox {
    background: #0f172a;
    color: #e2e8f0;
    border-radius: 7px;
    font-family: "SF Mono", Menlo, monospace;
    font-size: 11px;
    padding: 6px;
}
QScrollArea {
    border: none;
    background: transparent;
}
"""


def _resource_path(filename: str) -> Optional[pathlib.Path]:
    base = getattr(sys, "_MEIPASS", None)
    candidates = []
    if base:
        candidates.append(pathlib.Path(base) / filename)
    candidates.append(pathlib.Path(__file__).resolve().parent / filename)
    for c in candidates:
        if c.exists():
            return c
    return None


def _fmt_int(val: int) -> str:
    return f"{val:,}".replace(",", ".")


def _fmt_bytes(n: int) -> str:
    return f"{n:,} B".replace(",", ".")


def _fmt_time_min(stitches: int, spm: int) -> str:
    if stitches <= 0 or spm <= 0:
        return "0 min"
    total_s = int(round((stitches / spm) * 60.0))
    if total_s < 60:
        return f"~{total_s} s"
    m, s = divmod(total_s, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"~{h} h {m} min"
    return f"~{m} min {s:02d} s" if m < 10 else f"~{m} min"


# ---------------------------------------------------------------------------
# Pozadinski USB radnici
# ---------------------------------------------------------------------------
class ProbeWorker(QThread):
    finished_probe = Signal(bool, str)

    def run(self) -> None:
        try:
            info = proto.probe_machine()
            self.finished_probe.emit(True, info["status_hex"])
        except Exception as exc:  # noqa: BLE001
            self.finished_probe.emit(False, str(exc))


class SendWorker(QThread):
    progress = Signal(int, str)
    log_line = Signal(str)
    done = Signal(dict)
    failed = Signal(str)

    def __init__(self, raw_data: bytes, remote_name: str, dry_run: bool) -> None:
        super().__init__()
        self._raw = raw_data
        self._name = remote_name
        self._dry = dry_run

    def run(self) -> None:
        try:
            res = proto.send_bytes(
                self._raw,
                self._name,
                dry_run=self._dry,
                on_progress=lambda _s, pct, msg: self.progress.emit(pct, msg),
                on_log=lambda line: self.log_line.emit(line),
            )
            self.done.emit(res)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


# ---------------------------------------------------------------------------
# Grafički prikaz rama i slojeva
# ---------------------------------------------------------------------------
class HoopBackdropItem(QGraphicsItem):
    """Iscrtava realističan Elna ram, tkaninu, mrežu, lenjire i centar (0, 0)."""

    def __init__(self) -> None:
        super().__init__()
        self.hoop = jc.get_hoop(jc.DEFAULT_HOOP_ID)
        self.grid_mm = 10.0  # 0 = bez mreže
        self.dark_fabric = False
        self.has_out_of_bounds = False
        self.setZValue(-1000)

    def boundingRect(self) -> QRectF:
        pad = 36.0
        return QRectF(
            -self.hoop.half_w - pad,
            -self.hoop.half_h - pad - 14.0,
            self.hoop.width_mm + pad * 2.0,
            self.hoop.height_mm + pad * 2.0 + 14.0,
        )

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        hw = self.hoop.half_w
        hh = self.hoop.half_h
        inner = QRectF(-hw, -hh, self.hoop.width_mm, self.hoop.height_mm)

        # Spoljašnji plastični okvir (Elna/Janome stil)
        outer = inner.adjusted(-12.0, -12.0, 12.0, 12.0)
        shadow = outer.translated(0.0, 3.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 30))
        painter.drawRoundedRect(shadow, 16.0, 16.0)

        painter.setBrush(QColor("#e3e6ec"))
        painter.setPen(QPen(QColor("#b8c0ce"), 1.2))
        painter.drawRoundedRect(outer, 15.0, 15.0)

        # Mali vijak za zatezanje rama na vrhu
        screw_rect = QRectF(-16.0, outer.top() - 9.0, 32.0, 9.0)
        painter.setBrush(QColor("#cbd2de"))
        painter.setPen(QPen(QColor("#9aa3b2"), 1.0))
        painter.drawRoundedRect(screw_rect, 3.0, 3.0)

        # Tkanina unutar rama
        fabric_color = QColor("#1f242d") if self.dark_fabric else QColor("#fbfaf6")
        painter.setBrush(fabric_color)
        if self.has_out_of_bounds:
            border_pen = QPen(QColor("#dc2626"), 1.8)
        else:
            border_pen = QPen(QColor("#8c96a6"), 1.2)
        painter.setPen(border_pen)
        painter.drawRect(inner)

        # Mreža
        if self.grid_mm > 0:
            step = self.grid_mm
            minor_col = QColor(255, 255, 255, 20) if self.dark_fabric else QColor(0, 0, 0, 18)
            major_col = QColor(255, 255, 255, 42) if self.dark_fabric else QColor(0, 0, 0, 38)
            minor_pen = QPen(minor_col, 0.0)
            major_pen = QPen(major_col, 0.0)
            minor_pen.setCosmetic(True)
            major_pen.setCosmetic(True)

            # Vertikalne linije
            k = 1
            while k * step < hw:
                x = k * step
                is_major = (abs(x % 50.0) < 0.01) or (step <= 5.0 and abs(x % 10.0) < 0.01)
                painter.setPen(major_pen if is_major else minor_pen)
                painter.drawLine(QPointF(x, -hh), QPointF(x, hh))
                painter.drawLine(QPointF(-x, -hh), QPointF(-x, hh))
                k += 1

            # Horizontalne linije
            k = 1
            while k * step < hh:
                y = k * step
                is_major = (abs(y % 50.0) < 0.01) or (step <= 5.0 and abs(y % 10.0) < 0.01)
                painter.setPen(major_pen if is_major else minor_pen)
                painter.drawLine(QPointF(-hw, y), QPointF(hw, y))
                painter.drawLine(QPointF(-hw, -y), QPointF(hw, -y))
                k += 1

        # Centralni krstić (0, 0)
        axis_col = QColor(96, 165, 250, 150) if self.dark_fabric else QColor(37, 99, 235, 110)
        axis_pen = QPen(axis_col, 0.0, Qt.PenStyle.DashLine)
        axis_pen.setCosmetic(True)
        painter.setPen(axis_pen)
        painter.drawLine(QPointF(-hw, 0.0), QPointF(hw, 0.0))
        painter.drawLine(QPointF(0.0, -hh), QPointF(0.0, hh))

        # Lenjiri (mm) — gornja i leva ivica
        tick_pen = QPen(QColor("#6b7280"), 0.0)
        tick_pen.setCosmetic(True)
        painter.setPen(tick_pen)
        font = QFont()
        font.setPointSizeF(3.6 if self.hoop.width_mm > 120 else 2.8)
        painter.setFont(font)

        step_lbl = 20.0 if hw >= 60 else 10.0
        # Gornji lenjir (+X desno)
        x = -int(hw // step_lbl) * step_lbl
        while x <= hw:
            painter.drawLine(QPointF(x, outer.top() - 0.5), QPointF(x, outer.top() - 3.5))
            lbl = f"{int(x)}"
            painter.drawText(QRectF(x - 10, outer.top() - 10.5, 20, 7), Qt.AlignmentFlag.AlignCenter, lbl)
            x += step_lbl

        # Levi lenjir (+Y GORE, identično JEF koordinatama!)
        y = -int(hh // step_lbl) * step_lbl
        while y <= hh:
            sy = -y  # JEF -> scena
            painter.drawLine(QPointF(outer.left() - 0.5, sy), QPointF(outer.left() - 3.5, sy))
            lbl = f"{int(y)}"
            painter.drawText(QRectF(outer.left() - 17, sy - 3.5, 12.5, 7), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, lbl)
            y += step_lbl

        # Naziv rama u donjem delu okvira
        label_font = QFont()
        label_font.setPointSizeF(4.2)
        label_font.setBold(True)
        painter.setFont(label_font)
        painter.setPen(QColor("#4b5563"))
        painter.drawText(
            QRectF(-hw, outer.bottom() + 2.5, self.hoop.width_mm, 8.0),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.hoop.name}  •  centar (0, 0) mm",
        )


class EmbroideryLayerItem(QGraphicsItem):
    """Prikazuje jedan DesignLayer preko keširanih QPainterPath-ova radi brzine."""

    def __init__(self, layer: jc.DesignLayer) -> None:
        super().__init__()
        self.layer = layer
        self.show_jumps = False
        self.is_selected_layer = False
        self.out_of_hoop = False
        self.dimmed = False  # koristi se tokom simulacije
        self._paths: list[tuple[QColor, QPainterPath]] = []
        self._jump_path = QPainterPath()
        self._bbox = QRectF()
        self._rot_handle_pos = QPointF()
        self.rebuild_geometry()

    def rebuild_geometry(self) -> None:
        self.prepareGeometryChange()
        blocks = self.layer.transform_blocks()
        paths: list[tuple[QColor, QPainterPath]] = []
        jump_path = QPainterPath()

        min_x = 1e9
        max_x = -1e9
        min_y = 1e9
        max_y = -1e9

        prev_pt: Optional[QPointF] = None
        for blk in blocks:
            sp = QPainterPath()
            pen_down = False
            for kind, fx, fy in blk.commands:
                sx = fx / 10.0
                sy = -fy / 10.0  # +Y gore -> Qt +Y dole
                pt = QPointF(sx, sy)
                if kind == "jump":
                    if prev_pt is not None:
                        jump_path.moveTo(prev_pt)
                        jump_path.lineTo(pt)
                    pen_down = False
                    prev_pt = pt
                else:
                    if not pen_down:
                        sp.moveTo(pt)
                        pen_down = True
                    else:
                        sp.lineTo(pt)
                    prev_pt = pt
                    if sx < min_x:
                        min_x = sx
                    if sx > max_x:
                        max_x = sx
                    if sy < min_y:
                        min_y = sy
                    if sy > max_y:
                        max_y = sy
            if not sp.isEmpty():
                paths.append((QColor(blk.rgb_hex), sp))

        if min_x > max_x:
            cx, cy = self.layer.pos_x_mm, -self.layer.pos_y_mm
            self._bbox = QRectF(cx - 5.0, cy - 5.0, 10.0, 10.0)
        else:
            self._bbox = QRectF(min_x, min_y, max(0.5, max_x - min_x), max(0.5, max_y - min_y))

        self._paths = paths
        self._jump_path = jump_path
        self._rot_handle_pos = QPointF(self._bbox.center().x(), self._bbox.top() - 12.0)
        self.update()

    def design_rect(self) -> QRectF:
        return self._bbox

    def rot_handle_scene_pos(self) -> QPointF:
        return self._rot_handle_pos

    def boundingRect(self) -> QRectF:
        return self._bbox.adjusted(-6.0, -20.0, 6.0, 6.0)

    def shape(self) -> QPainterPath:
        p = QPainterPath()
        p.addRect(self._bbox.adjusted(-2.0, -2.0, 2.0, 2.0))
        return p

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        if not self.layer.visible:
            return

        painter.save()
        if self.dimmed:
            painter.setOpacity(0.14)

        # Skokovi (isprekidana linija)
        if self.show_jumps and not self._jump_path.isEmpty():
            jp = QPen(QColor(156, 163, 175, 160), 0.15, Qt.PenStyle.DashLine)
            jp.setCosmetic(False)
            painter.setPen(jp)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(self._jump_path)

        # Bodovi u bojama konca
        for color, path in self._paths:
            pen = QPen(color, 0.34, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        painter.restore()

        # Okvir selekcije / upozorenje van rama
        if self.is_selected_layer or self.out_of_hoop:
            box_color = QColor("#dc2626") if self.out_of_hoop else QColor("#2563eb")
            bpen = QPen(box_color, 0.0, Qt.PenStyle.DashLine if not self.out_of_hoop else Qt.PenStyle.SolidLine)
            bpen.setCosmetic(True)
            painter.setPen(bpen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self._bbox.adjusted(-0.8, -0.8, 0.8, 0.8))

        if self.is_selected_layer:
            # Uglovi okvira
            accent = QColor("#dc2626") if self.out_of_hoop else QColor("#2563eb")
            painter.setBrush(QColor("#ffffff"))
            cp = QPen(accent, 0.0)
            cp.setCosmetic(True)
            painter.setPen(cp)
            r = self._bbox.adjusted(-0.8, -0.8, 0.8, 0.8)
            for corner in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
                painter.drawRect(QRectF(corner.x() - 1.3, corner.y() - 1.3, 2.6, 2.6))

            # Centar sloja
            c = self._bbox.center()
            painter.setPen(cp)
            painter.drawLine(QPointF(c.x() - 2.0, c.y()), QPointF(c.x() + 2.0, c.y()))
            painter.drawLine(QPointF(c.x(), c.y() - 2.0), QPointF(c.x(), c.y() + 2.0))

            # Ručka za rotaciju na vrhu
            top_mid = QPointF(r.center().x(), r.top())
            hpos = self._rot_handle_pos
            painter.setPen(cp)
            painter.drawLine(top_mid, hpos)
            painter.setBrush(accent)
            painter.setPen(QPen(QColor("#ffffff"), 0.0))
            painter.drawEllipse(hpos, 2.6, 2.6)


class SimulationOverlayItem(QGraphicsItem):
    """Prikazuje napredak simulacije veza do izabranog boda."""

    def __init__(self) -> None:
        super().__init__()
        self.setZValue(500)
        self._segs: list[tuple[QColor, float, float, float, float]] = []
        self._count = 0
        self._bbox = QRectF()

    def set_segments(self, segs: list[tuple[str, float, float, float, float]]) -> None:
        self.prepareGeometryChange()
        self._segs = [(QColor(c), x0, y0, x1, y1) for c, x0, y0, x1, y1 in segs]
        if segs:
            xs = [s[1] for s in segs] + [s[3] for s in segs]
            ys = [s[2] for s in segs] + [s[4] for s in segs]
            self._bbox = QRectF(min(xs) - 5, min(ys) - 5, max(xs) - min(xs) + 10, max(ys) - min(ys) + 10)
        else:
            self._bbox = QRectF()
        self._count = 0
        self.update()

    def set_count(self, n: int) -> None:
        self._count = max(0, min(len(self._segs), n))
        self.update()

    def boundingRect(self) -> QRectF:
        return self._bbox

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        if not self._segs or self._count <= 0:
            return
        end = min(self._count, len(self._segs))
        last_color: Optional[QColor] = None
        for i in range(end):
            col, x0, y0, x1, y1 = self._segs[i]
            if col != last_color:
                pen = QPen(col, 0.36, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                last_color = col
            painter.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        # Položaj igle
        _, _, _, nx, ny = self._segs[end - 1]
        npen = QPen(QColor("#dc2626"), 0.0)
        npen.setCosmetic(True)
        painter.setPen(npen)
        painter.setBrush(QColor("#fee2e2"))
        painter.drawEllipse(QPointF(nx, ny), 2.5, 2.5)


class HoopCanvas(QGraphicsView):
    """Interaktivni prikaz rama sa prevlačenjem, rotacijom ručkom, zumiranjem i drag & drop-om."""

    layer_selected = Signal(str)
    transform_started = Signal()
    transform_moved = Signal(str, float, float)     # layer_id, x_mm, y_mm
    transform_rotated = Signal(str, float)          # layer_id, angle_deg
    transform_finished = Signal(bool)               # changed
    cursor_moved = Signal(float, float)             # x_mm, y_mm (JEF)
    files_dropped = Signal(list, float, float)      # paths, x_mm, y_mm

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setBackgroundBrush(QColor("#dde2ea"))

        self._layer_items: dict[str, EmbroideryLayerItem] = {}
        self._layer_order: list[str] = []  # odozdo nagore
        self._selected_id: Optional[str] = None
        self.snap_mm = 0.0

        self._mode: Optional[str] = None  # "move" | "rotate" | "pan"
        self._drag_changed = False
        self._drag_layer_id: Optional[str] = None
        self._drag_start_scene = QPointF()
        self._drag_start_layer_xy = (0.0, 0.0)
        self._drag_start_angle = 0.0
        self._drag_rot_center = QPointF()
        self._drag_rot_ref_deg = 0.0
        self._pan_last = QPointF()

    def set_items(self, order: list[str], items: dict[str, EmbroideryLayerItem], selected_id: Optional[str]) -> None:
        self._layer_order = list(order)
        self._layer_items = items
        self._selected_id = selected_id

    def _hit_rot_handle(self, scene_pos: QPointF) -> Optional[str]:
        if not self._selected_id or self._selected_id not in self._layer_items:
            return None
        it = self._layer_items[self._selected_id]
        if not it.layer.visible:
            return None
        hpos = it.rot_handle_scene_pos()
        scale = max(0.2, self.transform().m11())
        tol = 12.0 / scale
        if math.hypot(scene_pos.x() - hpos.x(), scene_pos.y() - hpos.y()) <= tol:
            return self._selected_id
        return None

    def _hit_layer(self, scene_pos: QPointF) -> Optional[str]:
        # Proverava odozgo nagore (poslednji nacrtan je najviši)
        for lid in reversed(self._layer_order):
            it = self._layer_items.get(lid)
            if not it or not it.layer.visible:
                continue
            if it.design_rect().adjusted(-2.5, -2.5, 2.5, 2.5).contains(scene_pos):
                return lid
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos_pt = event.position().toPoint()
        scene_pos = self.mapToScene(pos_pt)

        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._mode = "pan"
            self._pan_last = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            rot_id = self._hit_rot_handle(scene_pos)
            if rot_id:
                it = self._layer_items[rot_id]
                self._mode = "rotate"
                self._drag_layer_id = rot_id
                self._drag_changed = False
                self._drag_rot_center = it.design_rect().center()
                dx = scene_pos.x() - self._drag_rot_center.x()
                dy = scene_pos.y() - self._drag_rot_center.y()
                self._drag_rot_ref_deg = math.degrees(math.atan2(dy, dx))
                self._drag_start_angle = it.layer.angle_deg
                self.transform_started.emit()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return

            hit_id = self._hit_layer(scene_pos)
            if hit_id:
                self.layer_selected.emit(hit_id)
                it = self._layer_items[hit_id]
                self._mode = "move"
                self._drag_layer_id = hit_id
                self._drag_changed = False
                self._drag_start_scene = scene_pos
                self._drag_start_layer_xy = (it.layer.pos_x_mm, it.layer.pos_y_mm)
                self.transform_started.emit()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return

            self.layer_selected.emit("")
            # Prazan klik omogućava lagano pomeranje pogleda (pan)
            self._mode = "pan"
            self._pan_last = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos_pt = event.position().toPoint()
        scene_pos = self.mapToScene(pos_pt)
        self.cursor_moved.emit(scene_pos.x(), -scene_pos.y())

        if self._mode == "pan":
            delta = event.position() - self._pan_last
            self._pan_last = event.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - delta.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - delta.y()))
            event.accept()
            return

        if self._mode == "move" and self._drag_layer_id:
            dx = scene_pos.x() - self._drag_start_scene.x()
            dy = scene_pos.y() - self._drag_start_scene.y()
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if abs(dx) >= abs(dy):
                    dy = 0.0
                else:
                    dx = 0.0
            nx = self._drag_start_layer_xy[0] + dx
            ny = self._drag_start_layer_xy[1] - dy  # JEF +Y je gore
            if self.snap_mm > 0:
                nx = round(nx / self.snap_mm) * self.snap_mm
                ny = round(ny / self.snap_mm) * self.snap_mm
            nx = round(nx, 1)
            ny = round(ny, 1)
            if abs(nx - self._drag_start_layer_xy[0]) > 0.01 or abs(ny - self._drag_start_layer_xy[1]) > 0.01:
                self._drag_changed = True
            self.transform_moved.emit(self._drag_layer_id, nx, ny)
            event.accept()
            return

        if self._mode == "rotate" and self._drag_layer_id:
            dx = scene_pos.x() - self._drag_rot_center.x()
            dy = scene_pos.y() - self._drag_rot_center.y()
            cur_deg = math.degrees(math.atan2(dy, dx))
            angle = (self._drag_start_angle + (cur_deg - self._drag_rot_ref_deg)) % 360.0
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                angle = round(angle / 15.0) * 15.0 % 360.0
            else:
                angle = round(angle, 1)
            if abs(angle - self._drag_start_angle) > 0.05:
                self._drag_changed = True
            self.transform_rotated.emit(self._drag_layer_id, angle)
            event.accept()
            return

        # Kursor na hover
        if self._hit_rot_handle(scene_pos):
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self._hit_layer(scene_pos):
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._mode in ("move", "rotate"):
            changed = self._drag_changed
            self._mode = None
            self._drag_layer_id = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.transform_finished.emit(changed)
            event.accept()
            return
        if self._mode == "pan":
            self._mode = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta != 0:
            factor = 1.15 if delta > 0 else 1.0 / 1.15
            cur = self.transform().m11()
            new_s = cur * factor
            if 0.6 <= new_s <= 40.0:
                self.scale(factor, factor)
            event.accept()
            return
        super().wheelEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith((".jef", ".jef+")):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragMoveEvent(self, event) -> None:
        event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths: list[str] = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                lp = url.toLocalFile()
                if lp.lower().endswith((".jef", ".jef+")):
                    paths.append(lp)
        if paths:
            sp = self.mapToScene(event.position().toPoint())
            self.files_dropped.emit(paths, sp.x(), -sp.y())
            event.acceptProposedAction()


# ---------------------------------------------------------------------------
# Dijalog za prilagođeni ram
# ---------------------------------------------------------------------------
class CustomHoopDialog(QDialog):
    def __init__(self, width_mm: float, height_mm: float, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Prilagođeni ram")
        self.setModal(True)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.w_spin = QDoubleSpinBox()
        self.w_spin.setRange(20.0, 400.0)
        self.w_spin.setValue(width_mm)
        self.w_spin.setSuffix(" mm")
        self.w_spin.setDecimals(1)
        self.h_spin = QDoubleSpinBox()
        self.h_spin.setRange(20.0, 400.0)
        self.h_spin.setValue(height_mm)
        self.h_spin.setSuffix(" mm")
        self.h_spin.setDecimals(1)
        form.addRow("Širina rama:", self.w_spin)
        form.addRow("Visina rama:", self.h_spin)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


# ---------------------------------------------------------------------------
# Dijalog za direktno USB slanje na Elna eXpressive 830
# ---------------------------------------------------------------------------
class SendDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        hoop: jc.HoopSpec,
        layers: list[jc.DesignLayer],
        out_of_hoop: bool,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pošalji na Elna eXpressive 830")
        self.setMinimumWidth(520)
        self._hoop = hoop
        self._layers = layers
        self._out_of_hoop = out_of_hoop
        self._worker: Optional[SendWorker] = None

        vis = [ly for ly in layers if ly.visible]
        self._single_unmod_jefplus = (
            len(vis) == 1
            and vis[0].data.source_ext == ".jef+"
            and vis[0].is_unmodified_transform()
        )
        self._single_layer = vis[0] if self._single_unmod_jefplus else None
        self._edited_bytes = jc.export_jef_bytes(layers, hoop)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        if self._out_of_hoop:
            warn = QLabel(f"⚠ Deo dizajna prelazi granice rama {hoop.name}! Preporuka je da ga prvo vratiš u okvir.")
            warn.setWordWrap(True)
            warn.setStyleSheet("background:#fef2f2;color:#991b1b;border:1px solid #fecaca;border-radius:7px;padding:8px;")
            layout.addWidget(warn)

        mode_box = QFrame()
        mode_box.setObjectName("card")
        mv = QVBoxLayout(mode_box)
        self.rb_edited = QRadioButton(f"Izvezeni .jef iz editora ({_fmt_bytes(len(self._edited_bytes))})")
        self.rb_raw = QRadioButton("Originalni neizmenjeni .jef+ fajl")
        if self._single_unmod_jefplus and self._single_layer is not None:
            raw_len = len(self._single_layer.data.source_bytes)
            self.rb_raw.setText(f"Originalni neizmenjeni .jef+ fajl ({_fmt_bytes(raw_len)}) — preporučeno")
            self.rb_raw.setChecked(True)
            mv.addWidget(self.rb_raw)
            mv.addWidget(self.rb_edited)
            self.rb_raw.toggled.connect(self._update_name_and_size)
        else:
            self.rb_edited.setChecked(True)
            self.rb_raw.setVisible(False)
            mv.addWidget(self.rb_edited)
        layout.addWidget(mode_box)

        form = QFormLayout()
        default_name = (
            proto.sanitize_filename(self._single_layer.data.source_name)
            if self._single_unmod_jefplus and self._single_layer is not None
            else proto.sanitize_filename(f"{vis[0].name}.jef" if vis else "DIZAJN.jef")
        )
        self.name_edit = QLineEdit(default_name)
        self.name_edit.textChanged.connect(self._refresh_preview)
        form.addRow("Ime fajla na mašini:", self.name_edit)

        self.path_preview = QLabel("")
        self.path_preview.setObjectName("muted")
        form.addRow("Putanja:", self.path_preview)

        self.dry_chk = QCheckBox("Simulacija (testiraj prenos bez mašine)")
        form.addRow("", self.dry_chk)
        layout.addLayout(form)

        self.size_info = QLabel("")
        layout.addWidget(self.size_info)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.status_lbl = QLabel("Spreman za slanje.")
        self.status_lbl.setObjectName("muted")
        layout.addWidget(self.status_lbl)

        self.log_box = QPlainTextEdit()
        self.log_box.setObjectName("logBox")
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(160)
        layout.addWidget(self.log_box)

        btns = QHBoxLayout()
        self.copy_btn = QPushButton("Kopiraj log")
        self.copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.log_box.toPlainText()))
        self.close_btn = QPushButton("Zatvori")
        self.close_btn.clicked.connect(self.reject)
        self.send_btn = QPushButton("Pošalji sada")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.clicked.connect(self._start_send)
        btns.addWidget(self.copy_btn)
        btns.addStretch(1)
        btns.addWidget(self.close_btn)
        btns.addWidget(self.send_btn)
        layout.addLayout(btns)

        self._update_name_and_size()

    def _current_payload(self) -> bytes:
        if self._single_unmod_jefplus and self.rb_raw.isChecked() and self._single_layer is not None:
            return self._single_layer.data.source_bytes
        return self._edited_bytes

    def _update_name_and_size(self) -> None:
        raw_name = self.name_edit.text().strip() or "DIZAJN.jef"
        stem = pathlib.PurePosixPath(raw_name).stem
        if self._single_unmod_jefplus and self.rb_raw.isChecked():
            if not raw_name.lower().endswith(".jef+"):
                self.name_edit.setText(f"{stem}.jef+")
        else:
            if not raw_name.lower().endswith(".jef"):
                self.name_edit.setText(f"{stem}.jef")
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        payload = self._current_payload()
        n = len(payload)
        try:
            rpath, _rb = proto.build_remote_path_bytes(self.name_edit.text())
            self.path_preview.setText(rpath)
        except Exception as exc:  # noqa: BLE001
            self.path_preview.setText(f"⚠ {exc}")

        if n > proto.MAX_FILE_SIZE:
            self.size_info.setText(
                f"⚠ Fajl ima {_fmt_bytes(n)}, preko direktnog USB limita ({_fmt_bytes(proto.MAX_FILE_SIZE)}). "
                "Sačuvaj ga kao .jef na USB fleš ili smanji dizajn."
            )
            self.size_info.setStyleSheet("color:#b91c1c;font-weight:600;")
            self.send_btn.setEnabled(False)
        else:
            self.size_info.setText(f"Veličina za prenos: {_fmt_bytes(n)} / {_fmt_bytes(proto.MAX_FILE_SIZE)}")
            self.size_info.setStyleSheet("color:#047857;font-weight:600;")
            self.send_btn.setEnabled(self._worker is None)

    def _start_send(self) -> None:
        payload = self._current_payload()
        if len(payload) > proto.MAX_FILE_SIZE:
            return
        if self._out_of_hoop and not self.dry_chk.isChecked():
            ans = QMessageBox.warning(
                self,
                "Dizajn izlazi van rama",
                f"Deo dizajna je van granica rama {self._hoop.name}.\n"
                "Da li si siguran da želiš ipak da ga pošalješ?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        clean_name = proto.sanitize_filename(self.name_edit.text())
        self.name_edit.setText(clean_name)
        self.log_box.clear()
        self.progress.setValue(0)
        self.send_btn.setEnabled(False)
        self.close_btn.setEnabled(False)
        self.status_lbl.setText("Prenos u toku...")

        self._worker = SendWorker(payload, clean_name, self.dry_chk.isChecked())
        self._worker.progress.connect(self._on_progress)
        self._worker.log_line.connect(self.log_box.appendPlainText)
        self._worker.done.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_done(self, res: dict) -> None:
        self._worker = None
        self.send_btn.setEnabled(True)
        self.close_btn.setEnabled(True)
        prefix = "[SIMULACIJA] " if res.get("dry_run") else ""
        self.status_lbl.setText(f"{prefix}Uspešno poslato: {res['remote_path']}")
        self.status_lbl.setStyleSheet("color:#047857;font-weight:600;")

    def _on_failed(self, err: str) -> None:
        self._worker = None
        self.send_btn.setEnabled(True)
        self.close_btn.setEnabled(True)
        self.log_box.appendPlainText(f"[GREŠKA] {err}")
        self.status_lbl.setText(f"Greška: {err}")
        self.status_lbl.setStyleSheet("color:#b91c1c;font-weight:600;")


# ---------------------------------------------------------------------------
# Glavni prozor aplikacije
# ---------------------------------------------------------------------------
class ElnaStudioWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_TITLE} — v{APP_VERSION}")
        icon_p = _resource_path("app_icon.png")
        if icon_p:
            self.setWindowIcon(QIcon(str(icon_p)))

        self._settings = QSettings("OBAS Studio", "Elna830Studio")
        self._layers: list[jc.DesignLayer] = []
        self._layer_items: dict[str, EmbroideryLayerItem] = {}
        self._selected_id: Optional[str] = None
        self._updating_ui = False
        self._probe_worker: Optional[ProbeWorker] = None

        self._undo_stack: list[tuple[list[dict], Optional[str]]] = []
        self._redo_stack: list[tuple[list[dict], Optional[str]]] = []
        self._pending_drag_snapshot: Optional[tuple[list[dict], Optional[str]]] = None

        # Stanje rama
        saved_hoop_id = str(self._settings.value("hoop_id", jc.DEFAULT_HOOP_ID))
        self._custom_w = float(self._settings.value("custom_hoop_w", 160.0))
        self._custom_h = float(self._settings.value("custom_hoop_h", 200.0))
        if saved_hoop_id == "CUSTOM":
            self._hoop = jc.HoopSpec("CUSTOM", f"Prilagođeni ({int(self._custom_w)} × {int(self._custom_h)} mm)", self._custom_w, self._custom_h, 4)
        else:
            self._hoop = jc.get_hoop(saved_hoop_id)

        # Stanje simulacije
        self._sim_active = False
        self._sim_playing = False
        self._sim_segs: list[tuple[str, float, float, float, float]] = []
        self._sim_timer = QTimer(self)
        self._sim_timer.setInterval(25)
        self._sim_timer.timeout.connect(self._sim_tick)

        self._build_ui()
        self._setup_shortcuts()
        self._apply_hoop_settings()
        self._refresh_all()

        # Početna veličina prilagođena MacBook ekranu
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            w = min(1320, max(980, avail.width() - 60))
            h = min(840, max(660, avail.height() - 60))
            self.resize(w, h)
        else:
            self.resize(1240, 780)

        QTimer.singleShot(80, self._fit_hoop)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("rootWidget")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── Gornja traka sa alatima ──
        top = QWidget()
        top.setObjectName("topBar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(12, 8, 12, 8)
        tl.setSpacing(7)

        icon_p = _resource_path("app_icon.png")
        if icon_p:
            logo_lbl = QLabel()
            logo_lbl.setPixmap(QPixmap(str(icon_p)).scaled(26, 26, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            tl.addWidget(logo_lbl)

        title_lbl = QLabel(APP_TITLE)
        title_lbl.setStyleSheet("font-weight:700;font-size:14px;margin-right:6px;")
        tl.addWidget(title_lbl)

        self.add_btn = QPushButton("+ Dodaj dizajn…")
        self.add_btn.clicked.connect(self._open_files_dialog)
        tl.addWidget(self.add_btn)

        tl.addSpacing(4)
        hoop_lbl = QLabel("Ram:")
        hoop_lbl.setObjectName("muted")
        tl.addWidget(hoop_lbl)
        self.hoop_combo = QComboBox()
        for h in jc.HOOPS:
            self.hoop_combo.addItem(h.name, h.id)
        self.hoop_combo.addItem(f"Prilagođeni ({int(self._custom_w)} × {int(self._custom_h)} mm)…", "CUSTOM")
        idx = self.hoop_combo.findData(self._hoop.id)
        if idx >= 0:
            self.hoop_combo.setCurrentIndex(idx)
        self.hoop_combo.currentIndexChanged.connect(self._on_hoop_changed)
        tl.addWidget(self.hoop_combo)

        self.auto_hoop_btn = QPushButton("Auto")
        self.auto_hoop_btn.setToolTip("Izaberi najmanji ram u koji dizajn staje")
        self.auto_hoop_btn.clicked.connect(self._auto_pick_hoop)
        tl.addWidget(self.auto_hoop_btn)

        self.grid_combo = QComboBox()
        self.grid_combo.addItem("Mreža 10 mm", 10.0)
        self.grid_combo.addItem("Mreža 5 mm", 5.0)
        self.grid_combo.addItem("Mreža 1 mm", 1.0)
        self.grid_combo.addItem("Bez mreže", 0.0)
        saved_grid = float(self._settings.value("grid_mm", 10.0))
        gi = self.grid_combo.findData(saved_grid)
        if gi >= 0:
            self.grid_combo.setCurrentIndex(gi)
        self.grid_combo.currentIndexChanged.connect(self._on_grid_changed)
        tl.addWidget(self.grid_combo)

        self.snap_btn = QPushButton("Snap")
        self.snap_btn.setObjectName("toolToggle")
        self.snap_btn.setCheckable(True)
        self.snap_btn.setToolTip("Priljubi pomeranje na korak mreže")
        self.snap_btn.toggled.connect(self._on_snap_toggled)
        tl.addWidget(self.snap_btn)

        self.jumps_btn = QPushButton("Skokovi")
        self.jumps_btn.setObjectName("toolToggle")
        self.jumps_btn.setCheckable(True)
        self.jumps_btn.setChecked(bool(self._settings.value("show_jumps", False, type=bool)))
        self.jumps_btn.toggled.connect(self._on_jumps_toggled)
        tl.addWidget(self.jumps_btn)

        self.fabric_btn = QPushButton("Tamna tkanina")
        self.fabric_btn.setObjectName("toolToggle")
        self.fabric_btn.setCheckable(True)
        self.fabric_btn.setChecked(bool(self._settings.value("dark_fabric", False, type=bool)))
        self.fabric_btn.toggled.connect(self._on_fabric_toggled)
        tl.addWidget(self.fabric_btn)

        z_out = QPushButton("−")
        z_out.setObjectName("miniBtn")
        z_out.clicked.connect(lambda: self._zoom_by(1.0 / 1.25))
        z_in = QPushButton("+")
        z_in.setObjectName("miniBtn")
        z_in.clicked.connect(lambda: self._zoom_by(1.25))
        fit_btn = QPushButton("Uklopi")
        fit_btn.setObjectName("miniBtn")
        fit_btn.clicked.connect(self._fit_hoop)
        tl.addWidget(z_out)
        tl.addWidget(z_in)
        tl.addWidget(fit_btn)

        tl.addStretch(1)

        self.usb_pill = QLabel("● Nije provereno")
        self.usb_pill.setObjectName("usbPill")
        self.usb_pill.setProperty("state", "idle")
        tl.addWidget(self.usb_pill)

        self.probe_btn = QPushButton("Proveri")
        self.probe_btn.clicked.connect(self._probe_usb)
        tl.addWidget(self.probe_btn)

        self.save_btn = QPushButton("Sačuvaj .jef…")
        self.save_btn.clicked.connect(self._save_jef_dialog)
        tl.addWidget(self.save_btn)

        self.send_btn = QPushButton("Pošalji na Elnu")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.clicked.connect(self._open_send_dialog)
        tl.addWidget(self.send_btn)

        outer.addWidget(top)

        # ── Središnji deo: canvas levo + inspektor desno ──
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(0)

        self.scene = QGraphicsScene(self)
        self.backdrop = HoopBackdropItem()
        self.scene.addItem(self.backdrop)
        self.sim_overlay = SimulationOverlayItem()
        self.scene.addItem(self.sim_overlay)

        self.empty_hint = QLabel("Prevuci .jef ili .jef+ fajl ovde\nili klikni „+ Dodaj dizajn…“")
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint.setStyleSheet(
            "background:rgba(255,255,255,0.88);color:#374151;border:1px dashed #9ca3af;"
            "border-radius:10px;padding:18px 24px;font-size:14px;font-weight:500;"
        )
        self.canvas = HoopCanvas(self.scene)
        self.canvas.layer_selected.connect(self._select_layer)
        self.canvas.transform_started.connect(self._on_canvas_drag_start)
        self.canvas.transform_moved.connect(self._on_canvas_drag_move)
        self.canvas.transform_rotated.connect(self._on_canvas_drag_rotate)
        self.canvas.transform_finished.connect(self._on_canvas_drag_end)
        self.canvas.cursor_moved.connect(self._on_cursor_moved)
        self.canvas.files_dropped.connect(self._on_files_dropped)

        canvas_wrap = QWidget()
        cw_layout = QVBoxLayout(canvas_wrap)
        cw_layout.setContentsMargins(0, 0, 0, 0)
        cw_layout.addWidget(self.canvas)
        self.empty_hint.setParent(canvas_wrap)
        self.empty_hint.resize(300, 76)
        self._canvas_wrap = canvas_wrap
        left_col.addWidget(canvas_wrap, 1)

        # Bar za simulaciju redosleda veza
        pbar = QWidget()
        pbar.setObjectName("playerBar")
        pl = QHBoxLayout(pbar)
        pl.setContentsMargins(12, 6, 12, 6)
        pl.setSpacing(8)

        self.sim_play_btn = QPushButton("▶ Simuliraj vez")
        self.sim_play_btn.setObjectName("miniBtn")
        self.sim_play_btn.clicked.connect(self._toggle_sim_play)
        pl.addWidget(self.sim_play_btn)

        self.sim_slider = QSlider(Qt.Orientation.Horizontal)
        self.sim_slider.setRange(0, 0)
        self.sim_slider.valueChanged.connect(self._on_sim_slider)
        pl.addWidget(self.sim_slider, 1)

        self.sim_speed = QComboBox()
        self.sim_speed.addItem("1×", 6)
        self.sim_speed.addItem("3×", 20)
        self.sim_speed.addItem("10×", 75)
        self.sim_speed.addItem("30×", 250)
        self.sim_speed.setCurrentIndex(1)
        pl.addWidget(self.sim_speed)

        self.sim_lbl = QLabel("Ceo prikaz")
        self.sim_lbl.setObjectName("muted")
        self.sim_lbl.setMinimumWidth(120)
        pl.addWidget(self.sim_lbl)

        self.sim_exit_btn = QPushButton("Prikaži sve")
        self.sim_exit_btn.setObjectName("miniBtn")
        self.sim_exit_btn.clicked.connect(self._exit_simulation)
        self.sim_exit_btn.setEnabled(False)
        pl.addWidget(self.sim_exit_btn)

        left_col.addWidget(pbar)
        mid.addLayout(left_col, 1)

        # ── Desna bočna traka (Inspektor) ──
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(322)
        sb_outer = QVBoxLayout(sidebar)
        sb_outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        sc_inner = QWidget()
        sc_inner.setStyleSheet("background:transparent;")
        sl = QVBoxLayout(sc_inner)
        sl.setContentsMargins(10, 10, 10, 10)
        sl.setSpacing(10)

        # Karta 1: Slojevi
        c_layers = QFrame()
        c_layers.setObjectName("card")
        cl = QVBoxLayout(c_layers)
        cl.setSpacing(6)
        t1 = QLabel("SLOJEVI / DIZAJNI NA RAMU")
        t1.setObjectName("cardTitle")
        cl.addWidget(t1)
        self.layer_list = QListWidget()
        self.layer_list.setMaximumHeight(140)
        self.layer_list.currentRowChanged.connect(self._on_layer_row_changed)
        self.layer_list.itemChanged.connect(self._on_layer_check_changed)
        cl.addWidget(self.layer_list)

        lbtns = QHBoxLayout()
        lbtns.setSpacing(4)
        self.dup_btn = QPushButton("Dupliraj")
        self.dup_btn.setObjectName("miniBtn")
        self.dup_btn.clicked.connect(self._duplicate_selected)
        self.up_btn = QPushButton("▲")
        self.up_btn.setObjectName("miniBtn")
        self.up_btn.setToolTip("Šij kasnije (iznad)")
        self.up_btn.clicked.connect(lambda: self._move_layer_order(1))
        self.dn_btn = QPushButton("▼")
        self.dn_btn.setObjectName("miniBtn")
        self.dn_btn.setToolTip("Šij ranije (ispod)")
        self.dn_btn.clicked.connect(lambda: self._move_layer_order(-1))
        self.del_btn = QPushButton("Obriši")
        self.del_btn.setObjectName("miniBtn")
        self.del_btn.clicked.connect(self._delete_selected)
        lbtns.addWidget(self.dup_btn)
        lbtns.addWidget(self.up_btn)
        lbtns.addWidget(self.dn_btn)
        lbtns.addWidget(self.del_btn)
        cl.addLayout(lbtns)
        sl.addWidget(c_layers)

        # Karta 2: Pozicija i transformacija
        c_tr = QFrame()
        c_tr.setObjectName("card")
        ct = QVBoxLayout(c_tr)
        ct.setSpacing(7)
        t2 = QLabel("POZICIJA I TRANSFORMACIJA")
        t2.setObjectName("cardTitle")
        ct.addWidget(t2)

        xy_grid = QGridLayout()
        xy_grid.setSpacing(6)
        self.x_spin = QDoubleSpinBox()
        self.x_spin.setRange(-250.0, 250.0)
        self.x_spin.setDecimals(1)
        self.x_spin.setSingleStep(0.5)
        self.x_spin.setSuffix(" mm")
        self.x_spin.valueChanged.connect(self._on_transform_edited)

        self.y_spin = QDoubleSpinBox()
        self.y_spin.setRange(-250.0, 250.0)
        self.y_spin.setDecimals(1)
        self.y_spin.setSingleStep(0.5)
        self.y_spin.setSuffix(" mm")
        self.y_spin.valueChanged.connect(self._on_transform_edited)

        xy_grid.addWidget(QLabel("X (levo/desno):"), 0, 0)
        xy_grid.addWidget(self.x_spin, 0, 1)
        xy_grid.addWidget(QLabel("Y (dole/gore):"), 1, 0)
        xy_grid.addWidget(self.y_spin, 1, 1)
        ct.addLayout(xy_grid)

        align_row = QHBoxLayout()
        align_row.setSpacing(4)
        self.cen_btn = QPushButton("Centar")
        self.cen_btn.setObjectName("miniBtn")
        self.cen_btn.clicked.connect(lambda: self._align_selected("both"))
        self.cx_btn = QPushButton("Centar X")
        self.cx_btn.setObjectName("miniBtn")
        self.cx_btn.clicked.connect(lambda: self._align_selected("x"))
        self.cy_btn = QPushButton("Centar Y")
        self.cy_btn.setObjectName("miniBtn")
        self.cy_btn.clicked.connect(lambda: self._align_selected("y"))
        self.call_btn = QPushButton("Centar sve")
        self.call_btn.setObjectName("miniBtn")
        self.call_btn.clicked.connect(self._center_all_layers)
        for b in (self.cen_btn, self.cx_btn, self.cy_btn, self.call_btn):
            align_row.addWidget(b)
        ct.addLayout(align_row)

        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.HLine)
        sep1.setStyleSheet("color:#e5e7eb;")
        ct.addWidget(sep1)

        rot_row = QHBoxLayout()
        rot_row.addWidget(QLabel("Rotacija:"))
        self.rot_spin = QDoubleSpinBox()
        self.rot_spin.setRange(0.0, 359.9)
        self.rot_spin.setDecimals(1)
        self.rot_spin.setSingleStep(1.0)
        self.rot_spin.setWrapping(True)
        self.rot_spin.setSuffix(" °")
        self.rot_spin.valueChanged.connect(self._on_transform_edited)
        rot_row.addWidget(self.rot_spin, 1)
        ct.addLayout(rot_row)

        rot_btns = QHBoxLayout()
        rot_btns.setSpacing(4)
        for lbl, delta in (("−90°", -90.0), ("+90°", 90.0), ("180°", 180.0), ("0°", None)):
            rb = QPushButton(lbl)
            rb.setObjectName("miniBtn")
            rb.clicked.connect(lambda _c=False, d=delta: self._rotate_quick(d))
            rot_btns.addWidget(rb)
        ct.addLayout(rot_btns)

        flip_row = QHBoxLayout()
        flip_row.setSpacing(5)
        self.flip_h_btn = QPushButton("↔ Ogledalo H")
        self.flip_h_btn.setObjectName("toolToggle")
        self.flip_h_btn.setCheckable(True)
        self.flip_h_btn.toggled.connect(self._on_transform_edited)
        self.flip_v_btn = QPushButton("↕ Ogledalo V")
        self.flip_v_btn.setObjectName("toolToggle")
        self.flip_v_btn.setCheckable(True)
        self.flip_v_btn.toggled.connect(self._on_transform_edited)
        flip_row.addWidget(self.flip_h_btn)
        flip_row.addWidget(self.flip_v_btn)
        ct.addLayout(flip_row)

        sc_row = QHBoxLayout()
        sc_row.addWidget(QLabel("Skala:"))
        self.scale_spin = QDoubleSpinBox()
        self.scale_spin.setRange(50.0, 200.0)
        self.scale_spin.setDecimals(0)
        self.scale_spin.setSingleStep(5.0)
        self.scale_spin.setSuffix(" %")
        self.scale_spin.valueChanged.connect(self._on_transform_edited)
        sc_row.addWidget(self.scale_spin, 1)
        ct.addLayout(sc_row)

        self.density_warn = QLabel("⚠ Skaliranje >±15% menja gustinu bodova.")
        self.density_warn.setObjectName("warnText")
        self.density_warn.setWordWrap(True)
        self.density_warn.setVisible(False)
        ct.addWidget(self.density_warn)

        self.reset_tr_btn = QPushButton("Vrati originalnu poziciju")
        self.reset_tr_btn.setObjectName("miniBtn")
        self.reset_tr_btn.clicked.connect(self._reset_selected_transform)
        ct.addWidget(self.reset_tr_btn)

        self._transform_widgets = [
            self.x_spin, self.y_spin, self.cen_btn, self.cx_btn, self.cy_btn,
            self.rot_spin, self.flip_h_btn, self.flip_v_btn, self.scale_spin,
            self.reset_tr_btn, self.dup_btn, self.up_btn, self.dn_btn, self.del_btn,
        ]
        sl.addWidget(c_tr)

        # Karta 3: Boje konca
        c_col = QFrame()
        c_col.setObjectName("card")
        cc = QVBoxLayout(c_col)
        cc.setSpacing(6)
        t3 = QLabel("BOJE KONCA (KLIK ZA PROMENU)")
        t3.setObjectName("cardTitle")
        cc.addWidget(t3)
        self.colors_container = QVBoxLayout()
        self.colors_container.setSpacing(4)
        cc.addLayout(self.colors_container)
        self.colors_empty = QLabel("Izaberi dizajn na ramu.")
        self.colors_empty.setObjectName("muted")
        cc.addWidget(self.colors_empty)
        sl.addWidget(c_col)

        # Karta 4: Rezime rama i slanja
        c_sum = QFrame()
        c_sum.setObjectName("card")
        cs = QVBoxLayout(c_sum)
        cs.setSpacing(5)
        t4 = QLabel("REZIME KOMPOZICIJE")
        t4.setObjectName("cardTitle")
        cs.addWidget(t4)

        self.sum_fit = QLabel("Nema učitanih dizajna")
        self.sum_fit.setObjectName("muted")
        self.sum_fit.setWordWrap(True)
        cs.addWidget(self.sum_fit)

        self.sum_dims = QLabel("Dimenzije: —")
        self.sum_stitches = QLabel("Bodovi: —")
        self.sum_colors = QLabel("Boje / skokovi: —")
        for lbl in (self.sum_dims, self.sum_stitches, self.sum_colors):
            lbl.setStyleSheet("font-size:12px;")
            cs.addWidget(lbl)

        sp_row = QHBoxLayout()
        sp_row.addWidget(QLabel("Vreme pri:"))
        self.spm_combo = QComboBox()
        for spm in (400, 600, 800, 860):
            self.spm_combo.addItem(f"{spm} bod/min", spm)
        self.spm_combo.setCurrentIndex(1)
        self.spm_combo.currentIndexChanged.connect(self._update_summary)
        sp_row.addWidget(self.spm_combo, 1)
        cs.addLayout(sp_row)

        self.sum_time = QLabel("Procena: —")
        self.sum_time.setStyleSheet("font-size:12px;font-weight:600;")
        cs.addWidget(self.sum_time)

        self.size_lbl = QLabel("USB .jef veličina: —")
        self.size_lbl.setStyleSheet("font-size:12px;")
        cs.addWidget(self.size_lbl)
        self.size_bar = QProgressBar()
        self.size_bar.setObjectName("sizeBar")
        self.size_bar.setRange(0, proto.MAX_FILE_SIZE)
        self.size_bar.setValue(0)
        self.size_bar.setTextVisible(False)
        cs.addWidget(self.size_bar)
        sl.addWidget(c_sum)

        sl.addStretch(1)
        scroll.setWidget(sc_inner)
        sb_outer.addWidget(scroll)
        mid.addWidget(sidebar)

        outer.addLayout(mid, 1)

        # Statusna traka
        self.status_bar = self.statusBar()
        self.cursor_lbl = QLabel("X: 0.0 mm  Y: 0.0 mm")
        self.cursor_lbl.setStyleSheet("color:#4b5563;font-size:12px;padding:0 8px;")
        self.status_bar.addPermanentWidget(self.cursor_lbl)
        self.status_bar.showMessage("Spreman. Prevuci .jef ili .jef+ fajl na ram.")

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self._open_files_dialog)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_jef_dialog)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._open_send_dialog)
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self._undo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self._redo)
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self._duplicate_selected)
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self._fit_hoop)

        # Strelice za fino pomeranje po ramu (1 mm, Shift = 5 mm, Alt = 0.1 mm)
        for key, dx, dy in (
            ("Left", -1.0, 0.0),
            ("Right", 1.0, 0.0),
            ("Up", 0.0, 1.0),
            ("Down", 0.0, -1.0),
        ):
            QShortcut(QKeySequence(key), self, activated=lambda x=dx, y=dy: self._nudge(x, y))
            QShortcut(QKeySequence(f"Shift+{key}"), self, activated=lambda x=dx, y=dy: self._nudge(x * 5.0, y * 5.0))
            QShortcut(QKeySequence(f"Alt+{key}"), self, activated=lambda x=dx, y=dy: self._nudge(x * 0.1, y * 0.1))

        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=self._delete_selected)
        QShortcut(QKeySequence(Qt.Key.Key_Backspace), self, activated=self._delete_selected)
        QShortcut(QKeySequence("["), self, activated=lambda: self._rotate_quick(-15.0))
        QShortcut(QKeySequence("]"), self, activated=lambda: self._rotate_quick(15.0))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_canvas_wrap") and hasattr(self, "empty_hint"):
            cr = self._canvas_wrap.rect()
            self.empty_hint.move(
                (cr.width() - self.empty_hint.width()) // 2,
                (cr.height() - self.empty_hint.height()) // 2,
            )

    # ── Undo / Redo ──
    def _capture_state(self) -> tuple[list[dict], Optional[str]]:
        return ([ly.clone_state() for ly in self._layers], self._selected_id)

    def _push_undo(self) -> None:
        self._undo_stack.append(self._capture_state())
        if len(self._undo_stack) > 60:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _restore_state(self, state: tuple[list[dict], Optional[str]]) -> None:
        layer_dicts, sel_id = state
        self._layers = [jc.DesignLayer.from_state(d) for d in layer_dicts]
        self._selected_id = sel_id if any(l.layer_id == sel_id for l in self._layers) else (self._layers[-1].layer_id if self._layers else None)
        self._rebuild_all_scene_items()
        self._refresh_all()

    def _undo(self) -> None:
        if not self._undo_stack:
            return
        self._redo_stack.append(self._capture_state())
        self._restore_state(self._undo_stack.pop())
        self.status_bar.showMessage("Poništena poslednja izmena.", 2500)

    def _redo(self) -> None:
        if not self._redo_stack:
            return
        self._undo_stack.append(self._capture_state())
        self._restore_state(self._redo_stack.pop())
        self.status_bar.showMessage("Vraćena izmena.", 2500)

    # ── Rad sa fajlovima ──
    def open_external_path(self, path: str) -> None:
        self._add_files([path])

    def _open_files_dialog(self) -> None:
        start_dir = str(self._settings.value("last_dir", str(pathlib.Path.home())))
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Dodaj .jef ili .jef+ dizajn",
            start_dir,
            "Elna/Janome dizajn (*.jef *.jef+ *.JEF *.JEF+);;Svi fajlovi (*)",
        )
        if paths:
            self._settings.setValue("last_dir", str(pathlib.Path(paths[0]).parent))
            self._add_files(paths)

    def _on_files_dropped(self, paths: list[str], x_mm: float, y_mm: float) -> None:
        self._add_files(paths, drop_xy=(x_mm, y_mm))

    def _add_files(self, paths: list[str], drop_xy: Optional[tuple[float, float]] = None) -> None:
        self._exit_simulation()
        loaded = 0
        errors: list[str] = []
        self._push_undo()
        for i, p in enumerate(paths):
            try:
                layer = jc.load_jef_file(p)
                if drop_xy is not None:
                    layer.pos_x_mm = round(drop_xy[0] + i * 8.0, 1)
                    layer.pos_y_mm = round(drop_xy[1] - i * 8.0, 1)
                self._layers.append(layer)
                item = EmbroideryLayerItem(layer)
                item.show_jumps = self.jumps_btn.isChecked()
                self._layer_items[layer.layer_id] = item
                self.scene.addItem(item)
                self._selected_id = layer.layer_id
                loaded += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{pathlib.Path(p).name}: {exc}")

        if loaded == 0 and self._undo_stack:
            self._undo_stack.pop()

        self._refresh_all()
        if loaded:
            self.status_bar.showMessage(f"Učitano dizajna: {loaded}. Prevlači ga mišem po ramu!", 4000)
            self._fit_hoop()
        if errors:
            QMessageBox.warning(self, "Greška pri otvaranju fajla", "\n".join(errors))

    def _save_jef_dialog(self) -> None:
        vis = [ly for ly in self._layers if ly.visible]
        if not vis:
            QMessageBox.information(self, "Nema dizajna", "Prvo dodaj bar jedan .jef ili .jef+ dizajn na ram.")
            return
        try:
            out = jc.export_jef_bytes(self._layers, self._hoop)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Greška pri izvozu", str(exc))
            return

        start_dir = str(self._settings.value("last_dir", str(pathlib.Path.home())))
        suggested = f"{vis[0].name}_ram.jef" if len(vis) == 1 else "kompozicija.jef"
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Sačuvaj kao .jef",
            str(pathlib.Path(start_dir) / suggested),
            "Janome/Elna JEF (*.jef)",
        )
        if not save_path:
            return
        if not save_path.lower().endswith(".jef"):
            save_path += ".jef"
        try:
            pathlib.Path(save_path).write_bytes(out)
            self._settings.setValue("last_dir", str(pathlib.Path(save_path).parent))
            self.status_bar.showMessage(f"Sačuvano: {save_path} ({_fmt_bytes(len(out))})", 5000)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Greška pri snimanju", str(exc))

    def _open_send_dialog(self) -> None:
        vis = [ly for ly in self._layers if ly.visible]
        if not vis:
            QMessageBox.information(self, "Nema dizajna", "Prvo dodaj bar jedan .jef ili .jef+ dizajn na ram.")
            return
        dlg = SendDialog(self, self._hoop, self._layers, self._any_out_of_hoop())
        dlg.exec()

    # ── Ram i prikaz ──
    def _apply_hoop_settings(self) -> None:
        self.backdrop.hoop = self._hoop
        self.backdrop.grid_mm = float(self.grid_combo.currentData())
        self.backdrop.dark_fabric = self.fabric_btn.isChecked()
        self.backdrop.update()
        self.scene.setSceneRect(
            -self._hoop.half_w - 60.0,
            -self._hoop.half_h - 60.0,
            self._hoop.width_mm + 120.0,
            self._hoop.height_mm + 120.0,
        )

    def _on_hoop_changed(self) -> None:
        hid = self.hoop_combo.currentData()
        if hid == "CUSTOM":
            dlg = CustomHoopDialog(self._custom_w, self._custom_h, self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self._custom_w = dlg.w_spin.value()
                self._custom_h = dlg.h_spin.value()
                self._settings.setValue("custom_hoop_w", self._custom_w)
                self._settings.setValue("custom_hoop_h", self._custom_h)
                self._hoop = jc.HoopSpec(
                    "CUSTOM",
                    f"Prilagođeni ({int(self._custom_w)} × {int(self._custom_h)} mm)",
                    self._custom_w,
                    self._custom_h,
                    4,
                )
                self.hoop_combo.setItemText(self.hoop_combo.currentIndex(), self._hoop.name + "…")
                self._settings.setValue("hoop_id", "CUSTOM")
            else:
                idx = self.hoop_combo.findData(self._hoop.id)
                if idx >= 0:
                    self.hoop_combo.blockSignals(True)
                    self.hoop_combo.setCurrentIndex(idx)
                    self.hoop_combo.blockSignals(False)
                return
        else:
            self._hoop = jc.get_hoop(hid)
            self._settings.setValue("hoop_id", self._hoop.id)

        self._apply_hoop_settings()
        self._refresh_all()
        self._fit_hoop()

    def _auto_pick_hoop(self) -> None:
        b = jc.combined_bounds_mm(self._layers)
        if not b:
            return
        best = jc.choose_best_hoop(*b)
        idx = self.hoop_combo.findData(best.id)
        if idx >= 0:
            self.hoop_combo.setCurrentIndex(idx)
            self.status_bar.showMessage(f"Automatski izabran ram: {best.name}", 3500)

    def _on_grid_changed(self) -> None:
        g = float(self.grid_combo.currentData())
        self._settings.setValue("grid_mm", g)
        self.backdrop.grid_mm = g
        self.backdrop.update()
        if self.snap_btn.isChecked():
            self.canvas.snap_mm = g

    def _on_snap_toggled(self, checked: bool) -> None:
        g = float(self.grid_combo.currentData())
        self.canvas.snap_mm = g if (checked and g > 0) else 0.0

    def _on_jumps_toggled(self, checked: bool) -> None:
        self._settings.setValue("show_jumps", checked)
        for it in self._layer_items.values():
            it.show_jumps = checked
            it.update()

    def _on_fabric_toggled(self, checked: bool) -> None:
        self._settings.setValue("dark_fabric", checked)
        self.backdrop.dark_fabric = checked
        self.backdrop.update()

    def _zoom_by(self, factor: float) -> None:
        cur = self.canvas.transform().m11()
        if 0.6 <= cur * factor <= 40.0:
            self.canvas.scale(factor, factor)

    def _fit_hoop(self) -> None:
        rect = self.backdrop.boundingRect().adjusted(-12, -12, 12, 12)
        self.canvas.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

    def _on_cursor_moved(self, x_mm: float, y_mm: float) -> None:
        self.cursor_lbl.setText(f"X: {x_mm:6.1f} mm   Y: {y_mm:6.1f} mm")

    # ── Upravljanje slojevima ──
    def _selected_layer(self) -> Optional[jc.DesignLayer]:
        if not self._selected_id:
            return None
        for ly in self._layers:
            if ly.layer_id == self._selected_id:
                return ly
        return None

    def _select_layer(self, layer_id: str) -> None:
        self._selected_id = layer_id if layer_id else None
        self._sync_selection_visuals()
        self._refresh_inspector()

    def _on_layer_row_changed(self, row: int) -> None:
        if self._updating_ui:
            return
        if 0 <= row < self.layer_list.count():
            lid = self.layer_list.item(row).data(Qt.ItemDataRole.UserRole)
            self._selected_id = lid
        else:
            self._selected_id = None
        self._sync_selection_visuals()
        self._refresh_inspector()

    def _on_layer_check_changed(self, item: QListWidgetItem) -> None:
        if self._updating_ui:
            return
        lid = item.data(Qt.ItemDataRole.UserRole)
        checked = item.checkState() == Qt.CheckState.Checked
        for ly in self._layers:
            if ly.layer_id == lid and ly.visible != checked:
                self._push_undo()
                ly.visible = checked
                if lid in self._layer_items:
                    self._layer_items[lid].update()
                self._exit_simulation()
                self._update_summary()
                break

    def _duplicate_selected(self) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        dup = jc.duplicate_layer(ly)
        self._layers.append(dup)
        item = EmbroideryLayerItem(dup)
        item.show_jumps = self.jumps_btn.isChecked()
        self._layer_items[dup.layer_id] = item
        self.scene.addItem(item)
        self._selected_id = dup.layer_id
        self._refresh_all()

    def _delete_selected(self) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        self._layers = [x for x in self._layers if x.layer_id != ly.layer_id]
        it = self._layer_items.pop(ly.layer_id, None)
        if it:
            self.scene.removeItem(it)
        self._selected_id = self._layers[-1].layer_id if self._layers else None
        self._refresh_all()

    def _move_layer_order(self, direction: int) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        idx = self._layers.index(ly)
        new_idx = idx + direction
        if not (0 <= new_idx < len(self._layers)):
            return
        self._exit_simulation()
        self._push_undo()
        self._layers[idx], self._layers[new_idx] = self._layers[new_idx], self._layers[idx]
        self._refresh_all()

    # ── Transformacije ──
    def _on_canvas_drag_start(self) -> None:
        self._exit_simulation()
        self._pending_drag_snapshot = self._capture_state()

    def _on_canvas_drag_move(self, lid: str, x_mm: float, y_mm: float) -> None:
        for ly in self._layers:
            if ly.layer_id == lid:
                ly.pos_x_mm = x_mm
                ly.pos_y_mm = y_mm
                if lid in self._layer_items:
                    self._layer_items[lid].rebuild_geometry()
                self._sync_selection_visuals()
                self._sync_transform_controls()
                self._update_summary()
                self.status_bar.showMessage(f"{ly.name} → X: {x_mm:.1f} mm, Y: {y_mm:.1f} mm")
                break

    def _on_canvas_drag_rotate(self, lid: str, angle_deg: float) -> None:
        for ly in self._layers:
            if ly.layer_id == lid:
                ly.angle_deg = angle_deg
                if lid in self._layer_items:
                    self._layer_items[lid].rebuild_geometry()
                self._sync_selection_visuals()
                self._sync_transform_controls()
                self._update_summary()
                self.status_bar.showMessage(f"{ly.name} → rotacija: {angle_deg:.1f}°")
                break

    def _on_canvas_drag_end(self, changed: bool) -> None:
        if changed and self._pending_drag_snapshot is not None:
            self._undo_stack.append(self._pending_drag_snapshot)
            if len(self._undo_stack) > 60:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
        self._pending_drag_snapshot = None

    def _on_transform_edited(self) -> None:
        if self._updating_ui:
            return
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        ly.pos_x_mm = round(self.x_spin.value(), 1)
        ly.pos_y_mm = round(self.y_spin.value(), 1)
        ly.angle_deg = round(self.rot_spin.value() % 360.0, 1)
        ly.flip_h = self.flip_h_btn.isChecked()
        ly.flip_v = self.flip_v_btn.isChecked()
        ly.scale_pct = round(self.scale_spin.value(), 1)
        self.density_warn.setVisible(ly.scale_pct < 85.0 or ly.scale_pct > 115.0)
        if ly.layer_id in self._layer_items:
            self._layer_items[ly.layer_id].rebuild_geometry()
        self._sync_selection_visuals()
        self._update_selected_layer_label()
        self._update_summary()

    def _rotate_quick(self, delta: Optional[float]) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        ly.angle_deg = 0.0 if delta is None else round((ly.angle_deg + delta) % 360.0, 1)
        if ly.layer_id in self._layer_items:
            self._layer_items[ly.layer_id].rebuild_geometry()
        self._refresh_all()

    def _nudge(self, dx_mm: float, dy_mm: float) -> None:
        if isinstance(self.focusWidget(), (QLineEdit, QDoubleSpinBox, QSpinBox)):
            return
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        ly.pos_x_mm = round(ly.pos_x_mm + dx_mm, 1)
        ly.pos_y_mm = round(ly.pos_y_mm + dy_mm, 1)
        if ly.layer_id in self._layer_items:
            self._layer_items[ly.layer_id].rebuild_geometry()
        self._sync_selection_visuals()
        self._sync_transform_controls()
        self._update_summary()

    def _align_selected(self, mode: str) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        if mode in ("both", "x"):
            ly.pos_x_mm = 0.0
        if mode in ("both", "y"):
            ly.pos_y_mm = 0.0
        if ly.layer_id in self._layer_items:
            self._layer_items[ly.layer_id].rebuild_geometry()
        self._refresh_all()

    def _center_all_layers(self) -> None:
        b = jc.combined_bounds_mm(self._layers)
        if not b:
            return
        cx = (b[0] + b[2]) / 2.0
        cy = (b[1] + b[3]) / 2.0
        if abs(cx) < 0.05 and abs(cy) < 0.05:
            return
        self._exit_simulation()
        self._push_undo()
        for ly in self._layers:
            if ly.visible:
                ly.pos_x_mm = round(ly.pos_x_mm - cx, 1)
                ly.pos_y_mm = round(ly.pos_y_mm - cy, 1)
                if ly.layer_id in self._layer_items:
                    self._layer_items[ly.layer_id].rebuild_geometry()
        self._refresh_all()

    def _reset_selected_transform(self) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        self._exit_simulation()
        self._push_undo()
        ly.pos_x_mm = 0.0
        ly.pos_y_mm = 0.0
        ly.angle_deg = 0.0
        ly.flip_h = False
        ly.flip_v = False
        ly.scale_pct = 100.0
        if ly.layer_id in self._layer_items:
            self._layer_items[ly.layer_id].rebuild_geometry()
        self._refresh_all()

    # ── Promena boja konca ──
    def _pick_thread_color(self, block_idx: int) -> None:
        ly = self._selected_layer()
        if not ly or block_idx >= len(ly.data.blocks):
            return
        blk = ly.data.blocks[block_idx]
        cur_hex = ly.color_overrides.get(block_idx, (blk.color_index, blk.rgb_hex))[1]
        chosen = QColorDialog.getColor(QColor(cur_hex), self, "Izaberi boju konca")
        if not chosen.isValid():
            return
        self._push_undo()
        hex_col = chosen.name()
        j_idx = jc.nearest_janome_index(hex_col)
        ly.color_overrides[block_idx] = (j_idx, hex_col)
        if ly.layer_id in self._layer_items:
            self._layer_items[ly.layer_id].rebuild_geometry()
        self._exit_simulation()
        self._refresh_inspector()
        self._update_summary()

    # ── Osvežavanje prikaza i kontrola ──
    def _rebuild_all_scene_items(self) -> None:
        for it in self._layer_items.values():
            self.scene.removeItem(it)
        self._layer_items.clear()
        for ly in self._layers:
            it = EmbroideryLayerItem(ly)
            it.show_jumps = self.jumps_btn.isChecked()
            self._layer_items[ly.layer_id] = it
            self.scene.addItem(it)

    def _is_layer_in_hoop(self, ly: jc.DesignLayer) -> bool:
        min_x, min_y, max_x, max_y = ly.bounds_mm()
        return (
            min_x >= -self._hoop.half_w - 0.05
            and max_x <= self._hoop.half_w + 0.05
            and min_y >= -self._hoop.half_h - 0.05
            and max_y <= self._hoop.half_h + 0.05
        )

    def _any_out_of_hoop(self) -> bool:
        return any(ly.visible and not self._is_layer_in_hoop(ly) for ly in self._layers)

    def _sync_selection_visuals(self) -> None:
        any_oob = False
        for z_idx, ly in enumerate(self._layers):
            it = self._layer_items.get(ly.layer_id)
            if not it:
                continue
            oob = ly.visible and not self._is_layer_in_hoop(ly)
            if oob:
                any_oob = True
            it.setZValue(z_idx + (100 if ly.layer_id == self._selected_id else 0))
            it.is_selected_layer = (ly.layer_id == self._selected_id)
            it.out_of_hoop = oob
            it.dimmed = self._sim_active
            it.update()

        self.backdrop.has_out_of_bounds = any_oob
        self.backdrop.update()
        self.canvas.set_items([ly.layer_id for ly in self._layers], self._layer_items, self._selected_id)

    def _refresh_all(self) -> None:
        self.empty_hint.setVisible(len(self._layers) == 0)
        self._sync_selection_visuals()
        self._refresh_layer_list()
        self._refresh_inspector()
        self._update_summary()

    def _update_selected_layer_label(self) -> None:
        ly = self._selected_layer()
        if not ly:
            return
        b = ly.bounds_mm()
        w, h = b[2] - b[0], b[3] - b[1]
        txt = f"{ly.name}  ({w:.0f}×{h:.0f} mm · {_fmt_int(ly.data.stitch_count)})"
        for i in range(self.layer_list.count()):
            it = self.layer_list.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == ly.layer_id:
                self._updating_ui = True
                try:
                    it.setText(txt)
                finally:
                    self._updating_ui = False
                break

    def _refresh_layer_list(self) -> None:
        self._updating_ui = True
        try:
            self.layer_list.clear()
            sel_row = -1
            for i, ly in enumerate(self._layers):
                b = ly.bounds_mm()
                w, h = b[2] - b[0], b[3] - b[1]
                txt = f"{ly.name}  ({w:.0f}×{h:.0f} mm · {_fmt_int(ly.data.stitch_count)})"
                item = QListWidgetItem(txt)
                item.setData(Qt.ItemDataRole.UserRole, ly.layer_id)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if ly.visible else Qt.CheckState.Unchecked)
                self.layer_list.addItem(item)
                if ly.layer_id == self._selected_id:
                    sel_row = i
            if sel_row >= 0:
                self.layer_list.setCurrentRow(sel_row)
        finally:
            self._updating_ui = False

    def _sync_transform_controls(self) -> None:
        ly = self._selected_layer()
        self._updating_ui = True
        try:
            enabled = ly is not None
            for w in self._transform_widgets:
                w.setEnabled(enabled)
            if ly:
                self.x_spin.setValue(ly.pos_x_mm)
                self.y_spin.setValue(ly.pos_y_mm)
                self.rot_spin.setValue(ly.angle_deg % 360.0)
                self.flip_h_btn.setChecked(ly.flip_h)
                self.flip_v_btn.setChecked(ly.flip_v)
                self.scale_spin.setValue(ly.scale_pct)
                self.density_warn.setVisible(ly.scale_pct < 85.0 or ly.scale_pct > 115.0)
            else:
                self.density_warn.setVisible(False)
        finally:
            self._updating_ui = False

    def _refresh_inspector(self) -> None:
        self._sync_transform_controls()

        # Očisti prethodne boje
        while self.colors_container.count():
            child = self.colors_container.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        ly = self._selected_layer()
        if not ly:
            self.colors_empty.setVisible(True)
            return
        self.colors_empty.setVisible(False)

        for idx, blk in enumerate(ly.data.blocks):
            c_idx, c_hex = ly.color_overrides.get(idx, (blk.color_index, blk.rgb_hex))
            row_w = QWidget()
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(6)

            sw = QPushButton()
            sw.setFixedSize(22, 22)
            sw.setCursor(Qt.CursorShape.PointingHandCursor)
            sw.setStyleSheet(f"background:{c_hex};border:1px solid #6b7280;border-radius:4px;")
            sw.clicked.connect(lambda _c=False, bi=idx: self._pick_thread_color(bi))
            rl.addWidget(sw)

            info = QLabel(f"#{idx + 1}  {jc.palette_color_name(c_idx)} ({c_idx}) — {_fmt_int(blk.stitch_count)} b.")
            info.setStyleSheet("font-size:12px;")
            rl.addWidget(info, 1)
            self.colors_container.addWidget(row_w)

    def _update_summary(self) -> None:
        vis = [ly for ly in self._layers if ly.visible]
        if not vis:
            self.sum_fit.setText("Nema učitanih dizajna")
            self.sum_fit.setObjectName("muted")
            self.sum_dims.setText("Dimenzije: —")
            self.sum_stitches.setText("Bodovi: —")
            self.sum_colors.setText("Boje / skokovi: —")
            self.sum_time.setText("Procena: —")
            self.size_lbl.setText("USB .jef veličina: —")
            self.size_bar.setValue(0)
            self.style().polish(self.sum_fit)
            return

        b = jc.combined_bounds_mm(vis)
        assert b is not None
        w_mm = b[2] - b[0]
        h_mm = b[3] - b[1]
        oob = self._any_out_of_hoop()

        if oob:
            self.sum_fit.setText(f"⚠ Izlazi van rama {self._hoop.name}! Pomeri dizajn ili klikni Auto.")
            self.sum_fit.setObjectName("warnText")
        else:
            self.sum_fit.setText(f"✓ Staje u ram {self._hoop.name}")
            self.sum_fit.setObjectName("okText")
        self.style().unpolish(self.sum_fit)
        self.style().polish(self.sum_fit)

        total_st = sum(ly.data.stitch_count for ly in vis)
        total_jm = sum(ly.data.jump_count for ly in vis)
        total_cl = sum(ly.data.color_count for ly in vis)
        spm = int(self.spm_combo.currentData())

        self.sum_dims.setText(f"Dimenzije: {w_mm:.1f} × {h_mm:.1f} mm")
        self.sum_stitches.setText(f"Bodovi: {_fmt_int(total_st)}")
        self.sum_colors.setText(f"Promene boja: {total_cl}  •  Skokovi: {_fmt_int(total_jm)}")
        self.sum_time.setText(f"Procena vremena: {_fmt_time_min(total_st, spm)}")

        try:
            est_bytes = len(jc.export_jef_bytes(self._layers, self._hoop))
            over = est_bytes > proto.MAX_FILE_SIZE
            self.size_bar.setValue(min(est_bytes, proto.MAX_FILE_SIZE))
            self.size_bar.setProperty("over", "true" if over else "false")
            self.style().unpolish(self.size_bar)
            self.style().polish(self.size_bar)
            if over:
                self.size_lbl.setText(f"USB .jef: {_fmt_bytes(est_bytes)} (preko 65 KB — koristi USB fleš)")
                self.size_lbl.setStyleSheet("font-size:11px;color:#b91c1c;font-weight:600;")
            else:
                self.size_lbl.setText(f"USB .jef: {_fmt_bytes(est_bytes)} / {_fmt_bytes(proto.MAX_FILE_SIZE)}")
                self.size_lbl.setStyleSheet("font-size:12px;color:#047857;font-weight:600;")
        except Exception:  # noqa: BLE001
            self.size_lbl.setText("USB .jef: —")

    # ── Simulacija redosleda veza ──
    def _build_sim_segments(self) -> list[tuple[str, float, float, float, float]]:
        segs: list[tuple[str, float, float, float, float]] = []
        for ly in self._layers:
            if not ly.visible:
                continue
            for blk in ly.transform_blocks():
                pen_down = False
                lx = ly_pt = 0.0
                for kind, fx, fy in blk.commands:
                    sx, sy = fx / 10.0, -fy / 10.0
                    if kind == "jump":
                        pen_down = False
                        lx, ly_pt = sx, sy
                    else:
                        if pen_down:
                            segs.append((blk.rgb_hex, lx, ly_pt, sx, sy))
                        pen_down = True
                        lx, ly_pt = sx, sy
        return segs

    def _toggle_sim_play(self) -> None:
        if not self._sim_active:
            self._sim_segs = self._build_sim_segments()
            if not self._sim_segs:
                return
            self._sim_active = True
            self.sim_overlay.set_segments(self._sim_segs)
            self.sim_slider.blockSignals(True)
            self.sim_slider.setRange(0, len(self._sim_segs))
            self.sim_slider.setValue(0)
            self.sim_slider.blockSignals(False)
            self.sim_exit_btn.setEnabled(True)
            self._sync_selection_visuals()

        if self._sim_playing:
            self._sim_playing = False
            self._sim_timer.stop()
            self.sim_play_btn.setText("▶ Nastavi")
        else:
            if self.sim_slider.value() >= len(self._sim_segs):
                self.sim_slider.setValue(0)
            self._sim_playing = True
            self._sim_timer.start()
            self.sim_play_btn.setText("⏸ Pauza")

    def _sim_tick(self) -> None:
        step = int(self.sim_speed.currentData())
        nxt = self.sim_slider.value() + step
        if nxt >= len(self._sim_segs):
            nxt = len(self._sim_segs)
            self._sim_playing = False
            self._sim_timer.stop()
            self.sim_play_btn.setText("▶ Ponovo")
        self.sim_slider.setValue(nxt)

    def _on_sim_slider(self, val: int) -> None:
        if not self._sim_active:
            if val > 0:
                return
            return
        self.sim_overlay.set_count(val)
        self.sim_lbl.setText(f"Bod {_fmt_int(val)} / {_fmt_int(len(self._sim_segs))}")

    def _exit_simulation(self) -> None:
        if not self._sim_active and not self._sim_playing:
            return
        self._sim_playing = False
        self._sim_timer.stop()
        self._sim_active = False
        self._sim_segs = []
        self.sim_overlay.set_segments([])
        self.sim_slider.blockSignals(True)
        self.sim_slider.setRange(0, 0)
        self.sim_slider.setValue(0)
        self.sim_slider.blockSignals(False)
        self.sim_play_btn.setText("▶ Simuliraj vez")
        self.sim_lbl.setText("Ceo prikaz")
        self.sim_exit_btn.setEnabled(False)
        self._sync_selection_visuals()

    # ── USB provera ──
    def _probe_usb(self) -> None:
        if self._probe_worker is not None:
            return
        self.probe_btn.setEnabled(False)
        self.usb_pill.setText("● Proveravam…")
        self.usb_pill.setProperty("state", "idle")
        self.style().unpolish(self.usb_pill)
        self.style().polish(self.usb_pill)
        self._probe_worker = ProbeWorker()
        self._probe_worker.finished_probe.connect(self._on_probe_done)
        self._probe_worker.start()

    def _on_probe_done(self, ok: bool, detail: str) -> None:
        self._probe_worker = None
        self.probe_btn.setEnabled(True)
        if ok:
            self.usb_pill.setText("● Povezana")
            self.usb_pill.setProperty("state", "ok")
            self.status_bar.showMessage(f"Elna 830 povezana (0a77:0007), status: {detail}", 5000)
        else:
            self.usb_pill.setText("● Nije povezana")
            self.usb_pill.setProperty("state", "err")
            self.status_bar.showMessage(detail, 7000)
        self.style().unpolish(self.usb_pill)
        self.style().polish(self.usb_pill)


class StudioApplication(QApplication):
    """Podržava macOS FileOpen događaj (dupli klik / prevlačenje .jef na ikonicu u Dock-u)."""

    def __init__(self, argv: list[str]) -> None:
        super().__init__(argv)
        self.setApplicationName(APP_TITLE)
        self.setOrganizationName("OBAS Studio")
        self.main_win: Optional[ElnaStudioWindow] = None
        self._pending_files: list[str] = []

    def event(self, ev: QEvent) -> bool:
        if ev.type() == QEvent.Type.FileOpen:
            fp = ev.file()
            if fp.lower().endswith((".jef", ".jef+")):
                if self.main_win is not None:
                    self.main_win.open_external_path(fp)
                else:
                    self._pending_files.append(fp)
                return True
        return super().event(ev)

    def flush_pending(self) -> None:
        if self.main_win is not None and self._pending_files:
            files = list(self._pending_files)
            self._pending_files.clear()
            for f in files:
                self.main_win.open_external_path(f)


def main() -> None:
    app = StudioApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    win = ElnaStudioWindow()
    app.main_win = win
    win.show()
    app.flush_pending()
    for arg in sys.argv[1:]:
        if arg.lower().endswith((".jef", ".jef+")) and pathlib.Path(arg).exists():
            win.open_external_path(arg)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
