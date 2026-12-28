"""Elna 830 Sender — nativna macOS desktop aplikacija (PySide6 / Qt 6).

Otvara pravi prozor bez Terminala, bez pregledača i bez lokalnog servera.
Podržava prevlačenje .jef/.jef+ fajlova u prozor ili na ikonicu u Dock-u,
proveru USB veze, live dnevnik prenosa i simulaciju bez mašine.
"""

from __future__ import annotations

import pathlib
import sys
from typing import Optional

from PySide6.QtCore import QCoreApplication, QEvent, QThread, QTimer, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
    QKeySequence,
    QPalette,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BASE_DIR = pathlib.Path(sys._MEIPASS)
else:
    BASE_DIR = pathlib.Path(__file__).resolve().parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import elna_protocol as ep  # noqa: E402


def _asset_path(name: str) -> pathlib.Path:
    direct = BASE_DIR / name
    if direct.exists():
        return direct
    return pathlib.Path(__file__).resolve().parent / name


def _is_dark_mode(app: QApplication) -> bool:
    return app.palette().color(QPalette.ColorRole.Window).lightness() < 128


def _build_stylesheet(dark: bool) -> str:
    if dark:
        bg = "#17191c"
        card = "#212429"
        subtle = "#1b1e22"
        ink = "#f0f1f3"
        muted = "#9ea4b0"
        border = "#32363e"
        accent = "#2c8284"
        accent_hover = "#23696b"
        accent_soft = "#1d3536"
        input_bg = "#181b1f"
        drop_border = "#4a515e"
        log_bg = "#121417"
        log_fg = "#d6dde8"
        bar_bg = "#2d3139"
    else:
        bg = "#f4f3ef"
        card = "#ffffff"
        subtle = "#faf9f6"
        ink = "#1b1d21"
        muted = "#5e646e"
        border = "#e0ddd6"
        accent = "#1d4e4f"
        accent_hover = "#153b3c"
        accent_soft = "#e6f0ef"
        input_bg = "#ffffff"
        drop_border = "#c6c2b8"
        log_bg = "#181a1f"
        log_fg = "#dfe4ec"
        bar_bg = "#e8e5dd"

    return f"""
        QMainWindow, QWidget#root {{
            background-color: {bg};
            color: {ink};
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", sans-serif;
            font-size: 13px;
        }}
        QFrame#card {{
            background-color: {card};
            border: 1px solid {border};
            border-radius: 13px;
        }}
        QFrame#metaBox {{
            background-color: {subtle};
            border: 1px solid {border};
            border-radius: 10px;
        }}
        QFrame#dropZone {{
            background-color: {subtle};
            border: 2px dashed {drop_border};
            border-radius: 11px;
        }}
        QFrame#dropZone[dragging="true"] {{
            background-color: {accent_soft};
            border-color: {accent};
        }}
        QLabel {{
            color: {ink};
            background: transparent;
        }}
        QLabel#title {{
            font-size: 19px;
            font-weight: 700;
        }}
        QLabel#sectionTitle {{
            font-size: 14px;
            font-weight: 600;
        }}
        QLabel#muted {{
            color: {muted};
            font-size: 12px;
        }}
        QLabel#metaKey {{
            color: {muted};
            font-size: 10px;
            font-weight: 600;
        }}
        QLabel#metaVal {{
            color: {ink};
            font-size: 12px;
            font-weight: 600;
            font-family: Menlo, Monaco, monospace;
        }}
        QLabel#pillNeutral {{
            background-color: {card};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 5px 11px;
            color: {muted};
            font-size: 12px;
            font-weight: 500;
        }}
        QLabel#pillOk {{
            background-color: #e4f5ec;
            border: 1px solid #a9dcc1;
            border-radius: 12px;
            padding: 5px 11px;
            color: #145a35;
            font-size: 12px;
            font-weight: 600;
        }}
        QLabel#pillErr {{
            background-color: #fdecec;
            border: 1px solid #eebcbc;
            border-radius: 12px;
            padding: 5px 11px;
            color: #8c1e1e;
            font-size: 12px;
            font-weight: 600;
        }}
        QLabel#bannerOk {{
            background-color: #e6f5ed;
            border: 1px solid #b4dfc8;
            border-radius: 9px;
            padding: 9px 11px;
            color: #155835;
            font-size: 12px;
        }}
        QLabel#bannerWarn {{
            background-color: #fff5e3;
            border: 1px solid #edd097;
            border-radius: 9px;
            padding: 9px 11px;
            color: #824b00;
            font-size: 12px;
        }}
        QLabel#bannerErr {{
            background-color: #fdecec;
            border: 1px solid #eebcbc;
            border-radius: 9px;
            padding: 9px 11px;
            color: #8c1e1e;
            font-size: 12px;
        }}
        QLineEdit {{
            background-color: {input_bg};
            border: 1px solid {drop_border};
            border-radius: 8px;
            padding: 8px 10px;
            color: {ink};
            font-family: Menlo, Monaco, monospace;
            font-size: 13px;
        }}
        QLineEdit:focus {{
            border: 1px solid {accent};
        }}
        QLineEdit:disabled {{
            color: {muted};
        }}
        QPushButton {{
            background-color: {card};
            border: 1px solid {drop_border};
            border-radius: 8px;
            padding: 7px 14px;
            color: {ink};
            font-size: 13px;
            font-weight: 500;
        }}
        QPushButton:hover:enabled {{
            background-color: {subtle};
        }}
        QPushButton:disabled {{
            color: {muted};
            border-color: {border};
        }}
        QPushButton#primary {{
            background-color: {accent};
            border: 1px solid {accent};
            color: #ffffff;
            padding: 9px 18px;
            font-size: 13px;
            font-weight: 600;
        }}
        QPushButton#primary:hover:enabled {{
            background-color: {accent_hover};
        }}
        QPushButton#primary:disabled {{
            background-color: {border};
            border-color: {border};
            color: {muted};
        }}
        QPushButton#link {{
            background: transparent;
            border: none;
            color: {muted};
            padding: 4px 6px;
            font-size: 12px;
            font-weight: 600;
            text-align: left;
        }}
        QPushButton#link:hover {{
            color: {ink};
        }}
        QCheckBox {{
            color: {muted};
            font-size: 12px;
            spacing: 7px;
        }}
        QProgressBar {{
            background-color: {bar_bg};
            border: none;
            border-radius: 4px;
            height: 8px;
        }}
        QProgressBar::chunk {{
            background-color: {accent};
            border-radius: 4px;
        }}
        QProgressBar[dry="true"]::chunk {{
            background-color: #c97d18;
        }}
        QPlainTextEdit#logBox {{
            background-color: {log_bg};
            color: {log_fg};
            border: 1px solid {border};
            border-radius: 9px;
            padding: 8px;
            font-family: Menlo, Monaco, monospace;
            font-size: 11px;
        }}
    """


class ProbeWorker(QThread):
    log_line = Signal(str)
    finished_ok = Signal(dict)
    finished_err = Signal(str)

    def run(self) -> None:
        try:
            info = ep.probe_machine(on_log=self.log_line.emit)
            self.finished_ok.emit(info)
        except Exception as exc:  # noqa: BLE001
            self.log_line.emit(f"[PROBE GREŠKA] {exc}")
            self.finished_err.emit(str(exc))


class SendWorker(QThread):
    progress = Signal(str, int, str)
    log_line = Signal(str)
    finished_ok = Signal(dict)
    finished_err = Signal(str)

    def __init__(self, raw_data: bytes, remote_name: str, dry_run: bool) -> None:
        super().__init__()
        self._raw_data = raw_data
        self._remote_name = remote_name
        self._dry_run = dry_run

    def run(self) -> None:
        try:
            res = ep.send_bytes(
                self._raw_data,
                self._remote_name,
                dry_run=self._dry_run,
                on_progress=self.progress.emit,
                on_log=self.log_line.emit,
            )
            self.finished_ok.emit(res)
        except Exception as exc:  # noqa: BLE001
            self.log_line.emit(f"[GREŠKA] {exc}")
            self.finished_err.emit(str(exc))


class DropZone(QFrame):
    file_dropped = Signal(str)
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("dragging", False)
        self.setMinimumHeight(108)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(4)

        self.main_label = QLabel("Prevuci .jef+ ili .jef fajl ovde")
        self.main_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.sub_label = QLabel("ili klikni da izabereš dizajn sa Mac-a")
        self.sub_label.setObjectName("muted")
        self.sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.main_label)
        layout.addWidget(self.sub_label)

    def _set_drag(self, active: bool) -> None:
        self.setProperty("dragging", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_drag(True)
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._set_drag(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag(False)
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.file_dropped.emit(urls[0].toLocalFile())
            event.acceptProposedAction()


class ElnaApp(QApplication):
    file_opened = Signal(str)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.FileOpen:
            path = event.file()
            if path:
                self.file_opened.emit(path)
            return True
        return super().event(event)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Elna 830 Sender")
        self.setAcceptDrops(True)
        self.setMinimumWidth(620)
        self.resize(680, 650)

        self._file_path: Optional[pathlib.Path] = None
        self._file_bytes: Optional[bytes] = None
        self._probe_worker: Optional[ProbeWorker] = None
        self._send_worker: Optional[SendWorker] = None
        self._log_lines: list[str] = []

        icon_file = _asset_path("app_icon.png")
        self._icon_pixmap: Optional[QPixmap] = None
        if icon_file.exists():
            pm = QPixmap(str(icon_file))
            if not pm.isNull():
                self._icon_pixmap = pm
                self.setWindowIcon(QIcon(pm))

        self._build_menu()
        self._build_ui()

    def _build_menu(self) -> None:
        menubar = self.menuBar()
        file_menu = menubar.addMenu("Fajl")

        open_act = QAction("Otvori dizajn…", self)
        open_act.setShortcut(QKeySequence.StandardKey.Open)
        open_act.triggered.connect(self._pick_file)
        file_menu.addAction(open_act)

        probe_act = QAction("Proveri USB vezu", self)
        probe_act.setShortcut(QKeySequence("Ctrl+R"))
        probe_act.triggered.connect(self._run_probe)
        file_menu.addAction(probe_act)

        file_menu.addSeparator()
        save_log_act = QAction("Sačuvaj dnevnik…", self)
        save_log_act.triggered.connect(self._save_log)
        file_menu.addAction(save_log_act)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(13)

        header = QHBoxLayout()
        header.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(46, 46)
        if self._icon_pixmap is not None:
            icon_lbl.setPixmap(
                self._icon_pixmap.scaled(
                    46, 46, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        else:
            icon_lbl.setText("E8")
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_lbl.setStyleSheet(
                "background:#1d4e4f; color:#fff; font-weight:700; font-size:16px; border-radius:11px;"
            )
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_lbl = QLabel("Elna 830 Sender")
        title_lbl.setObjectName("title")
        sub_lbl = QLabel("Direktan USB prenos .jef / .jef+ • uređaj 0a77:0007")
        sub_lbl.setObjectName("muted")
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)
        header.addLayout(title_col, 1)

        self.conn_pill = QLabel("●  Nije provereno")
        self.conn_pill.setObjectName("pillNeutral")
        header.addWidget(self.conn_pill)
        outer.addLayout(header)

        # Card 1: Connection
        conn_card = QFrame()
        conn_card.setObjectName("card")
        conn_layout = QVBoxLayout(conn_card)
        conn_layout.setContentsMargins(16, 14, 16, 14)
        conn_layout.setSpacing(10)

        conn_top = QHBoxLayout()
        conn_text_col = QVBoxLayout()
        conn_text_col.setSpacing(2)
        c_title = QLabel("1. Provera USB veze")
        c_title.setObjectName("sectionTitle")
        c_hint = QLabel("Poveži uključenu Elna eXpressive 830 kablom preko USB adaptera, pa testiraj bez upisa.")
        c_hint.setObjectName("muted")
        c_hint.setWordWrap(True)
        conn_text_col.addWidget(c_title)
        conn_text_col.addWidget(c_hint)
        conn_top.addLayout(conn_text_col, 1)

        self.probe_btn = QPushButton("Proveri vezu")
        self.probe_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.probe_btn.clicked.connect(self._run_probe)
        conn_top.addWidget(self.probe_btn)
        conn_layout.addLayout(conn_top)

        self.probe_banner = self._make_banner()
        conn_layout.addWidget(self.probe_banner)
        outer.addWidget(conn_card)

        # Card 2: File & Send
        send_card = QFrame()
        send_card.setObjectName("card")
        send_layout = QVBoxLayout(send_card)
        send_layout.setContentsMargins(16, 14, 16, 14)
        send_layout.setSpacing(10)

        s_title = QLabel("2. Izbor i slanje dizajna")
        s_title.setObjectName("sectionTitle")
        s_hint = QLabel("Podržani fajlovi: .jef+ i .jef do 65.535 B (trenutni bezbedni limit iz snimka).")
        s_hint.setObjectName("muted")
        send_layout.addWidget(s_title)
        send_layout.addWidget(s_hint)

        self.drop_zone = DropZone()
        self.drop_zone.clicked.connect(self._pick_file)
        self.drop_zone.file_dropped.connect(self.load_file)
        send_layout.addWidget(self.drop_zone)

        self.meta_box = QFrame()
        self.meta_box.setObjectName("metaBox")
        self.meta_box.setVisible(False)
        meta_grid = QGridLayout(self.meta_box)
        meta_grid.setContentsMargins(12, 10, 12, 10)
        meta_grid.setHorizontalSpacing(14)
        meta_grid.setVerticalSpacing(6)

        self.meta_name = self._add_meta_cell(meta_grid, 0, 0, "FAJL")
        self.meta_size = self._add_meta_cell(meta_grid, 0, 1, "VELIČINA")
        self.meta_blocks = self._add_meta_cell(meta_grid, 0, 2, "USB BLOKOVI")
        self.meta_colors = self._add_meta_cell(meta_grid, 1, 0, "BOJE (IZ ZAGLAVLJA)")
        self.meta_dim = self._add_meta_cell(meta_grid, 1, 1, "DIMENZIJE (~MM)")
        self.meta_date = self._add_meta_cell(meta_grid, 1, 2, "DATUM FAJLA")
        send_layout.addWidget(self.meta_box)

        name_lbl = QLabel("Ime fajla na mašini")
        name_lbl.setStyleSheet("font-size: 12px; font-weight: 600; margin-top: 2px;")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("npr. TEST1.jef+")
        self.name_input.setEnabled(False)
        self.name_input.textChanged.connect(self._update_preview)
        self.path_preview = QLabel("Putanja za mašinu: \\\\EMB\\...")
        self.path_preview.setObjectName("muted")
        self.path_preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        send_layout.addWidget(name_lbl)
        send_layout.addWidget(self.name_input)
        send_layout.addWidget(self.path_preview)

        self.size_banner = self._make_banner()
        self.send_banner = self._make_banner()
        send_layout.addWidget(self.size_banner)
        send_layout.addWidget(self.send_banner)

        self.prog_wrap = QWidget()
        prog_col = QVBoxLayout(self.prog_wrap)
        prog_col.setContentsMargins(0, 2, 0, 0)
        prog_col.setSpacing(4)
        prog_top = QHBoxLayout()
        self.prog_msg = QLabel("Priprema...")
        self.prog_msg.setObjectName("muted")
        self.prog_pct = QLabel("0%")
        self.prog_pct.setObjectName("muted")
        prog_top.addWidget(self.prog_msg, 1)
        prog_top.addWidget(self.prog_pct)
        self.prog_bar = QProgressBar()
        self.prog_bar.setRange(0, 100)
        self.prog_bar.setValue(0)
        self.prog_bar.setTextVisible(False)
        self.prog_bar.setProperty("dry", False)
        prog_col.addLayout(prog_top)
        prog_col.addWidget(self.prog_bar)
        self.prog_wrap.setVisible(False)
        send_layout.addWidget(self.prog_wrap)

        actions = QHBoxLayout()
        self.dry_run_cb = QCheckBox("Simulacija (bez mašine)")
        self.dry_run_cb.setToolTip("Testira ceo proces prenosa bez slanja podataka pravoj mašini.")
        self.send_btn = QPushButton("Pošalji na Elnu 830")
        self.send_btn.setObjectName("primary")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setEnabled(False)
        self.send_btn.clicked.connect(self._run_send)
        actions.addWidget(self.dry_run_cb)
        actions.addStretch(1)
        actions.addWidget(self.send_btn)
        send_layout.addLayout(actions)
        outer.addWidget(send_card)

        # Card 3: Collapsible log
        log_card = QFrame()
        log_card.setObjectName("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(16, 10, 16, 10)
        log_layout.setSpacing(6)

        log_hdr = QHBoxLayout()
        self.log_toggle = QPushButton("▸  Tehnički dnevnik USB prenosa")
        self.log_toggle.setObjectName("link")
        self.log_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.log_toggle.clicked.connect(self._toggle_log)
        self.copy_log_btn = QPushButton("Kopiraj")
        self.copy_log_btn.setVisible(False)
        self.copy_log_btn.clicked.connect(self._copy_log)
        self.save_log_btn = QPushButton("Sačuvaj…")
        self.save_log_btn.setVisible(False)
        self.save_log_btn.clicked.connect(self._save_log)
        log_hdr.addWidget(self.log_toggle, 1)
        log_hdr.addWidget(self.copy_log_btn)
        log_hdr.addWidget(self.save_log_btn)
        log_layout.addLayout(log_hdr)

        self.log_box = QPlainTextEdit()
        self.log_box.setObjectName("logBox")
        self.log_box.setReadOnly(True)
        self.log_box.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.log_box.setMinimumHeight(140)
        self.log_box.setPlaceholderText("Još nema zabeleženih USB komandi.")
        self.log_box.setVisible(False)
        log_layout.addWidget(self.log_box)
        outer.addWidget(log_card)

        outer.addStretch(1)

    def _make_banner(self) -> QLabel:
        lbl = QLabel()
        lbl.setWordWrap(True)
        lbl.setVisible(False)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return lbl

    def _set_banner(self, lbl: QLabel, kind: str, text: str) -> None:
        if not text:
            lbl.setVisible(False)
            lbl.setText("")
            return
        name = {"ok": "bannerOk", "warn": "bannerWarn", "err": "bannerErr"}[kind]
        lbl.setObjectName(name)
        lbl.setText(text)
        lbl.style().unpolish(lbl)
        lbl.style().polish(lbl)
        lbl.setVisible(True)

    def _set_pill(self, kind: str, text: str) -> None:
        name = {"ok": "pillOk", "err": "pillErr", "neutral": "pillNeutral"}[kind]
        self.conn_pill.setObjectName(name)
        self.conn_pill.setText(text)
        self.conn_pill.style().unpolish(self.conn_pill)
        self.conn_pill.style().polish(self.conn_pill)

    def _add_meta_cell(self, grid: QGridLayout, row: int, col: int, key: str) -> QLabel:
        box = QVBoxLayout()
        box.setSpacing(1)
        k = QLabel(key)
        k.setObjectName("metaKey")
        v = QLabel("—")
        v.setObjectName("metaVal")
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        box.addWidget(k)
        box.addWidget(v)
        grid.addLayout(box, row, col)
        return v

    def _toggle_log(self, force_open: Optional[bool] = None) -> None:
        new_state = (not self.log_box.isVisible()) if force_open is None else force_open
        self.log_box.setVisible(new_state)
        self.copy_log_btn.setVisible(new_state)
        self.save_log_btn.setVisible(new_state)
        prefix = "▾" if new_state else "▸"
        self.log_toggle.setText(f"{prefix}  Tehnički dnevnik USB prenosa")

    def _append_log(self, line: str) -> None:
        self._log_lines.append(line)
        self.log_box.appendPlainText(line)

    def _copy_log(self) -> None:
        QApplication.clipboard().setText("\n".join(self._log_lines))
        self.copy_log_btn.setText("Kopirano")
        self.copy_log_btn.setEnabled(False)
        QTimer.singleShot(1400, self._restore_copy_btn)

    def _restore_copy_btn(self) -> None:
        self.copy_log_btn.setText("Kopiraj")
        self.copy_log_btn.setEnabled(True)

    def _save_log(self) -> None:
        if not self._log_lines:
            QMessageBox.information(self, "Dnevnik", "Nema još zabeleženih USB komandi.")
            return
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Sačuvaj USB dnevnik",
            str(pathlib.Path.home() / "Desktop" / "elna830_log.txt"),
            "Tekstualni fajl (*.txt)",
        )
        if dest:
            pathlib.Path(dest).write_text("\n".join(self._log_lines) + "\n", encoding="utf-8")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.load_file(urls[0].toLocalFile())
            event.acceptProposedAction()

    def _pick_file(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Izaberi .jef+ ili .jef dizajn",
            str(pathlib.Path.home()),
            "Elna/Janome fajlovi (*.jef+ *.jef *.JEF+ *.JEF);;Svi fajlovi (*)",
        )
        if chosen:
            self.load_file(chosen)

    def load_file(self, path_str: str) -> None:
        p = pathlib.Path(path_str)
        if not p.is_file():
            self._set_banner(self.size_banner, "err", f"Ne mogu da otvorim fajl: {p}")
            return

        self._set_banner(self.send_banner, "", "")
        self._set_banner(self.size_banner, "", "")
        self.prog_wrap.setVisible(False)

        try:
            raw = p.read_bytes()
        except OSError as exc:
            self._set_banner(self.size_banner, "err", f"Greška pri čitanju fajla: {exc}")
            return

        self._file_path = p
        self._file_bytes = raw

        low = p.name.lower()
        if not (low.endswith(".jef+") or low.endswith(".jef")):
            self._set_banner(
                self.size_banner,
                "warn",
                "Napomena: fajl nema ekstenziju .jef+ ili .jef — proveri da li je pravi dizajn za vez.",
            )

        size = len(raw)
        blocks = max(1, (size + ep.BLOCK_SIZE - 1) // ep.BLOCK_SIZE)
        self.meta_name.setText(p.name)
        self.meta_size.setText(f"{size:,} B ({size / 1024:.1f} KB)".replace(",", "."))
        self.meta_blocks.setText(f"{blocks} × 512 B")

        hdr = ep.inspect_jef_header(raw)
        self.meta_colors.setText(str(hdr["colors"]) if "colors" in hdr else "—")
        if "width_mm" in hdr and "height_mm" in hdr:
            self.meta_dim.setText(f"{hdr['width_mm']:.1f} × {hdr['height_mm']:.1f}")
        else:
            self.meta_dim.setText("—")
        self.meta_date.setText(hdr.get("date", "—"))
        self.meta_box.setVisible(True)

        self.name_input.setEnabled(True)
        self.name_input.setText(ep.sanitize_filename(p.name))

        if size == 0:
            self._set_banner(self.size_banner, "err", "Fajl je prazan (0 B).")
        elif size > ep.MAX_FILE_SIZE:
            self._set_banner(
                self.size_banner,
                "err",
                f"Fajl ima {size:,} B, što prelazi trenutni bezbedni limit od {ep.MAX_FILE_SIZE:,} B "
                "(16-bitna veličina iz snimka). Za veće dizajne je potreban još jedan Wireshark snimak prenosa preko 65 KB.".replace(",", "."),
            )

        self.drop_zone.main_label.setText(f"Izabran fajl: {p.name}")
        self.drop_zone.sub_label.setText("Prevuci drugi fajl ili klikni da zameniš")
        self._update_preview()

    def _update_preview(self) -> None:
        raw_name = self.name_input.text().strip()
        if not raw_name:
            self.path_preview.setText("Putanja za mašinu: \\\\EMB\\...")
            self.send_btn.setEnabled(False)
            return

        try:
            rpath, rbytes = ep.build_remote_path_bytes(raw_name)
        except ValueError as exc:
            self.path_preview.setText(str(exc))
            self.send_btn.setEnabled(False)
            return

        self.path_preview.setText(f"Putanja za mašinu: {rpath}  ({len(rbytes)} B sa \\0)")
        ok_size = self._file_bytes is not None and 0 < len(self._file_bytes) <= ep.MAX_FILE_SIZE
        busy = self._is_busy()
        self.send_btn.setEnabled(ok_size and not busy)

    def _is_busy(self) -> bool:
        return (self._probe_worker is not None and self._probe_worker.isRunning()) or (
            self._send_worker is not None and self._send_worker.isRunning()
        )

    def _set_controls_busy(self, busy: bool) -> None:
        self.probe_btn.setEnabled(not busy)
        self.dry_run_cb.setEnabled(not busy)
        self.name_input.setEnabled((not busy) and self._file_bytes is not None)
        if busy:
            self.send_btn.setEnabled(False)
        else:
            self._update_preview()

    def _run_probe(self) -> None:
        if self._is_busy():
            return
        self._log_lines.clear()
        self.log_box.clear()
        self._set_banner(self.probe_banner, "", "")
        self._set_pill("neutral", "●  Proveravam...")
        self._set_controls_busy(True)

        w = ProbeWorker()
        self._probe_worker = w
        w.log_line.connect(self._append_log)
        w.finished_ok.connect(self._on_probe_ok)
        w.finished_err.connect(self._on_probe_err)
        w.finished.connect(lambda: self._set_controls_busy(False))
        w.start()

    def _on_probe_ok(self, info: dict) -> None:
        self._set_pill("ok", f"●  Povezana ({info['vid_pid']})")
        self._set_banner(self.probe_banner, "ok", f"Veza radi! Status odgovor mašine: {info['status_hex']}")

    def _on_probe_err(self, err: str) -> None:
        self._set_pill("err", "●  Nije povezana")
        self._set_banner(self.probe_banner, "err", err)
        self._toggle_log(force_open=True)

    def _run_send(self) -> None:
        if self._is_busy() or self._file_bytes is None:
            return
        remote_name = self.name_input.text().strip()
        try:
            ep.build_remote_path_bytes(remote_name)
        except ValueError as exc:
            self._set_banner(self.send_banner, "err", str(exc))
            return

        dry_run = self.dry_run_cb.isChecked()
        self._log_lines.clear()
        self.log_box.clear()
        self._set_banner(self.send_banner, "", "")
        self.prog_wrap.setVisible(True)
        self.prog_bar.setProperty("dry", dry_run)
        self.prog_bar.style().unpolish(self.prog_bar)
        self.prog_bar.style().polish(self.prog_bar)
        self.prog_bar.setValue(2)
        self.prog_pct.setText("2%")
        self.prog_msg.setText("Pokrećem prenos...")
        self._set_controls_busy(True)

        w = SendWorker(self._file_bytes, remote_name, dry_run)
        self._send_worker = w
        w.progress.connect(self._on_send_progress)
        w.log_line.connect(self._append_log)
        w.finished_ok.connect(self._on_send_ok)
        w.finished_err.connect(self._on_send_err)
        w.finished.connect(lambda: self._set_controls_busy(False))
        w.start()

    def _on_send_progress(self, _stage: str, pct: int, msg: str) -> None:
        self.prog_bar.setValue(pct)
        self.prog_pct.setText(f"{pct}%")
        self.prog_msg.setText(msg)

    def _on_send_ok(self, res: dict) -> None:
        self.prog_bar.setValue(100)
        self.prog_pct.setText("100%")
        if res.get("dry_run"):
            self.prog_msg.setText("Simulacija uspešno završena.")
            self._set_banner(
                self.send_banner,
                "warn",
                f"[SIMULACIJA] Provereno {res['file_size']} B kao {res['remote_path']} "
                f"({res['blocks']} × 512 B). Nijedan bajt nije poslat pravoj mašini.",
            )
        else:
            self.prog_msg.setText("Uspešno poslato na mašinu.")
            self._set_banner(
                self.send_banner,
                "ok",
                f"Gotovo! Poslato {res['file_size']} B kao {res['remote_path']} "
                f"({res['blocks']} × 512 B). Proveri ekran Elna 830 mašine.",
            )

    def _on_send_err(self, err: str) -> None:
        self.prog_msg.setText("Prenos nije uspeo.")
        self._set_banner(self.send_banner, "err", err)
        self._toggle_log(force_open=True)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._send_worker is not None and self._send_worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Prenos je u toku",
                "Slanje dizajna na mašinu još traje. Da li stvarno želiš da zatvoriš aplikaciju?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        super().closeEvent(event)


def main() -> None:
    QCoreApplication.setApplicationName("Elna 830 Sender")
    QCoreApplication.setOrganizationName("OBAS Studio")

    app = ElnaApp(sys.argv)
    app.setStyleSheet(_build_stylesheet(_is_dark_mode(app)))
    win = MainWindow()
    app.file_opened.connect(win.load_file)
    win.show()
    win.raise_()
    win.activateWindow()

    for arg in sys.argv[1:]:
        if arg.startswith("-psn_"):
            continue
        p = pathlib.Path(arg)
        if p.is_file():
            win.load_file(str(p))
            break

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
