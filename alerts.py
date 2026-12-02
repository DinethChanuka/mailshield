"""
MailShield – Alert System v5.2
Level 1 – Toast      : top-right stack, auto-dismiss, smooth restack below banners
Level 2 – Banner     : one-per-dedup_key strip, auto-dismiss
Level 3 – ErrorDialog: modal for auth failures with Fix / Retry

All levels react to live theme_bus.changed updates.
"""

from __future__ import annotations

import logging
from typing import List

from PyQt5.QtCore import (
    Qt,
    QTimer,
    QPropertyAnimation,
    QEasingCurve,
    QPoint,
    pyqtSignal,
)
from PyQt5.QtWidgets import (
    QWidget,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QGraphicsOpacityEffect,
)

from theme import C, rgba, theme_bus
from utils import make_shadow

log = logging.getLogger("mailshield")

_MARGIN = 16
_W = 356
_GAP = 8


def _fade(widget, start, end, duration=200, on_done=None):
    """Animate opacity safely across top-level windows and child widgets."""
    if widget.isWindow():
        widget.setWindowOpacity(start)
        anim = QPropertyAnimation(widget, b"windowOpacity", widget)
        anim.setDuration(duration)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        if on_done:
            anim.finished.connect(on_done)
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        return anim

    eff = widget.graphicsEffect()
    if not isinstance(eff, QGraphicsOpacityEffect):
        eff = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.OutCubic)

    def _finish():
        if end >= 0.99:
            try:
                widget.setGraphicsEffect(None)
            except RuntimeError:
                pass
        if on_done:
            on_done()

    anim.finished.connect(_finish)
    anim.start(QPropertyAnimation.DeleteWhenStopped)
    return anim


def fade_in_widget(widget, duration=180):
    _fade(widget, 0.0, 1.0, duration)


# ─── Toast ─────────────────────────────────────────────────────────────
class Toast(QWidget):
    closed = pyqtSignal(object)

    _K = {
        "success": ("#22c55e", "✓"),
        "error": ("#ef4444", "✕"),
        "warning": ("#f59e0b", "⚠"),
        "info": (None, "i"),
    }

    def __init__(self, parent, title, message="", kind="info", ms=3000):
        super().__init__(parent)
        self.setWindowFlags(Qt.SubWindow)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._ms = ms
        self._kind = kind
        self._card = None
        self._ic = None
        self._tl = None
        self._ml = None
        self._xb = None
        self._build(title, message, kind)
        theme_bus.changed.connect(self.refresh_theme)

    def _accent_color(self) -> str:
        acc, _ = self._K.get(self._kind, self._K["info"])
        return acc if acc is not None else C("accent")

    def _build(self, title, message, kind):
        acc, sym = self._K.get(kind, self._K["info"])
        if acc is None:
            acc = C("accent")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 6, 6)

        card = QFrame()
        card.setObjectName("ToastCard")
        card.setFixedWidth(_W)
        card.setAttribute(Qt.WA_StyledBackground, True)
        card.setGraphicsEffect(make_shadow(24, 6, 75))
        self._card = card
        outer.addWidget(card)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 12, 12)
        cl.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(10)

        ic = QLabel(sym)
        ic.setFixedSize(24, 24)
        ic.setAlignment(Qt.AlignCenter)
        self._ic = ic
        row.addWidget(ic)

        tl = QLabel(title)
        self._tl = tl
        row.addWidget(tl, 1)

        xb = QPushButton("×")
        xb.setFixedSize(22, 22)
        xb.setCursor(Qt.PointingHandCursor)
        xb.clicked.connect(self._dismiss)
        self._xb = xb
        row.addWidget(xb)
        cl.addLayout(row)

        if message:
            ml = QLabel(message)
            ml.setWordWrap(True)
            self._ml = ml
            cl.addWidget(ml)

        self.refresh_theme()

        self._tick = QTimer(self)
        self._tick.setSingleShot(True)
        self._tick.timeout.connect(self._dismiss)
        self._tick.start(self._ms)

    def refresh_theme(self):
        acc = self._accent_color()
        if self._card:
            self._card.setStyleSheet(
                f"QFrame#ToastCard{{"
                f"  background:{C('surface_elevated')};"
                f"  border-radius:12px;"
                f"  border:1px solid {C('border')};"
                f"  border-left:4px solid {acc};"
                f"}}"
            )
        if self._ic:
            self._ic.setStyleSheet(
                f"background:{acc};color:#fff;border-radius:12px;"
                f"font-size:11px;font-weight:900;border:none;"
            )
        if self._tl:
            self._tl.setStyleSheet(
                f"font-size:13px;font-weight:700;color:{C('text_primary')};"
                f"background:transparent;border:none;"
            )
        if self._xb:
            self._xb.setStyleSheet(
                f"QPushButton{{background:transparent;color:{C('text_muted')};"
                f"border:none;font-size:16px;padding:0;min-height:0;border-radius:11px;}}"
                f"QPushButton:hover{{color:{C('text_primary')};background:{C('surface')};}}"
            )
        if self._ml:
            self._ml.setStyleSheet(
                f"font-size:12px;color:{C('text_secondary')};padding-left:34px;"
                f"background:transparent;border:none;"
            )

    def _dismiss(self):
        self._tick.stop()
        self._done()

    def _done(self):
        self.closed.emit(self)
        self.deleteLater()


class ToastManager(QWidget):
    """Stacks toasts top-right below toolbar and active banners."""

    MAX = 5

    def __init__(self, parent):
        super().__init__(parent)
        self.hide()
        self._q: List[Toast] = []

    def success(self, t, m=""):
        self._add(t, m, "success", 3000)

    def error(self, t, m=""):
        self._add(t, m, "error", 5000)

    def warning(self, t, m=""):
        self._add(t, m, "warning", 3000)

    def info(self, t, m=""):
        self._add(t, m, "info", 3000)

    def _add(self, title, msg, kind, ms):
        self._prune()
        if len(self._q) >= self.MAX:
            try:
                self._q[0]._dismiss()
            except RuntimeError:
                pass
            self._prune()
        t = Toast(self.parent(), title, msg, kind, ms)
        t.adjustSize()
        t.closed.connect(self._on_closed)
        self._q.append(t)
        t.show()
        t.raise_()
        self._restack()

    def _on_closed(self, t):
        try:
            self._q.remove(t)
        except ValueError:
            pass
        self._prune()
        self._restack(animate=True)

    def _prune(self):
        live = []
        for t in self._q:
            try:
                if t.isVisible():
                    live.append(t)
            except RuntimeError:
                pass
        self._q = live

    def _restack(self, animate=False):
        p = self.parent()
        if not p:
            return
        x = max(_MARGIN, p.width() - _W - _MARGIN)
        y = _MARGIN + 64
        bc = getattr(p, "_banner_container", None)
        if bc is not None:
            try:
                bh = max(bc.height(), bc.sizeHint().height())
                if bh > 0 and bc.isVisible():
                    banner_bottom = bc.mapTo(p, QPoint(0, 0)).y() + bh
                    y = max(y, banner_bottom + 10)
            except RuntimeError:
                pass
        for t in self._q:
            try:
                if t.isVisible():
                    if animate:
                        a = QPropertyAnimation(t, b"pos", t)
                        a.setDuration(160)
                        a.setStartValue(t.pos())
                        a.setEndValue(QPoint(x, y))
                        a.setEasingCurve(QEasingCurve.OutCubic)
                        a.start(QPropertyAnimation.DeleteWhenStopped)
                    else:
                        t.move(x, y)
                    t.raise_()
                    y += t.height() + _GAP
            except RuntimeError:
                pass


# ─── Alert Banner ──────────────────────────────────────────────────────
class AlertBanner(QFrame):
    dismissed = pyqtSignal()

    _C = {
        "warning": ("#f59e0b", "rgba(245, 158, 11, 22)"),
        "error": ("#ef4444", "rgba(239, 68, 68, 22)"),
        "info": ("#3b82f6", "rgba(59, 130, 246, 22)"),
        "success": ("#22c55e", "rgba(34, 197, 94, 22)"),
    }
    _ICON = {"warning": "⚠", "error": "✕", "info": "i", "success": "✓"}

    def __init__(
        self,
        parent,
        title,
        detail="",
        kind="warning",
        action_label="",
        action_callback=None,
        auto_dismiss_ms=3_000,
        dedup_key="",
    ):
        super().__init__(parent)
        self.setObjectName("AlertBanner")
        self.dedup_key = dedup_key
        self._kind = kind
        self._title = title
        self._detail = detail
        fg, bg = self._C.get(kind, self._C["warning"])
        self._fg = fg
        self._bg = bg
        self.setStyleSheet(
            f"QFrame#AlertBanner{{background:{bg};border:none;border-bottom:1px solid {rgba(fg, 0.28)};"
            f"border-top:1px solid {rgba(fg, 0.14)};}}"
        )
        self.setFixedHeight(42)
        self._build(fg, title, detail, action_label, action_callback, kind)
        fade_in_widget(self, 160)
        theme_bus.changed.connect(self.refresh_theme)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._close)
        if auto_dismiss_ms > 0:
            self._timer.start(auto_dismiss_ms)

    def _build(self, fg, title, detail, action_label, action_callback, kind="warning"):
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 12, 0)
        row.setSpacing(8)

        sym = self._ICON.get(kind, "●")
        ic = QLabel(sym)
        ic.setFixedSize(20, 20)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet(
            f"color:#fff;background:{fg};border-radius:10px;"
            f"font-size:10px;font-weight:900;border:none;"
        )
        row.addWidget(ic)

        self._lbl = QLabel(
            f"<b>{title}</b>"
            + (
                f"  <span style='font-weight:400;opacity:0.85'>{detail}</span>"
                if detail
                else ""
            )
        )
        self._lbl.setStyleSheet(
            f"color:{C('text_primary')};font-size:12px;background:transparent;border:none;"
        )
        row.addWidget(self._lbl, 1)

        if action_label and action_callback:
            ab = QPushButton(action_label)
            ab.setCursor(Qt.PointingHandCursor)
            ab.setStyleSheet(
                f"QPushButton{{background:{fg};color:#fff;border:none;border-radius:6px;"
                f"padding:4px 14px;font-size:11px;font-weight:700;min-height:0;}}"
                f"QPushButton:hover{{background:{rgba(fg, 0.82)};}}"
            )
            ab.clicked.connect(action_callback)
            row.addWidget(ab)

        xb = QPushButton("×")
        xb.setFixedSize(22, 22)
        xb.setCursor(Qt.PointingHandCursor)
        self._xb = xb
        xb.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C('text_muted')};border:none;"
            f"font-size:15px;padding:0;min-height:0;border-radius:11px;}}"
            f"QPushButton:hover{{background:{rgba(fg, 0.20)};color:{fg};}}"
        )
        xb.clicked.connect(self._close)
        row.addWidget(xb)

    def refresh_theme(self):
        if hasattr(self, "_lbl"):
            self._lbl.setStyleSheet(
                f"color:{C('text_primary')};font-size:12px;background:transparent;border:none;"
            )
        if hasattr(self, "_xb"):
            fg = self._fg
            self._xb.setStyleSheet(
                f"QPushButton{{background:transparent;color:{C('text_muted')};border:none;"
                f"font-size:15px;padding:0;min-height:0;border-radius:11px;}}"
                f"QPushButton:hover{{background:{rgba(fg, 0.20)};color:{fg};}}"
            )

    def _close(self):
        self._timer.stop()
        _fade(self, 1.0, 0.0, 140, on_done=self._done)

    def _done(self):
        self.dismissed.emit()
        self.hide()


# ─── Error Dialog ──────────────────────────────────────────────────────
class ErrorDialog(QWidget):
    fix_account = pyqtSignal(str)
    retry = pyqtSignal(str)

    def __init__(self, parent, account_email, account_id, title, detail):
        super().__init__(parent)
        self._id = account_id
        self.setObjectName("ErrorDialog")
        self.setWindowFlags(Qt.SubWindow)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setGraphicsEffect(make_shadow(40, 10, 110))
        self._build(account_email, title, detail)
        self.refresh_theme()
        theme_bus.changed.connect(self.refresh_theme)
        self.setFixedWidth(420)
        self.adjustSize()
        self._centre()
        self.show()

    def _build(self, email, title, detail):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 24, 26, 24)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        hdr.setSpacing(14)

        self._ic_wrap = QFrame()
        self._ic_wrap.setObjectName("ErrorIconWrap")
        self._ic_wrap.setFixedSize(48, 48)
        ic_l = QVBoxLayout(self._ic_wrap)
        ic_l.setContentsMargins(0, 0, 0, 0)
        self._ic = QLabel("!")
        self._ic.setAlignment(Qt.AlignCenter)
        ic_l.addWidget(self._ic)
        hdr.addWidget(self._ic_wrap)

        info = QVBoxLayout()
        info.setSpacing(3)
        self._t_lbl = QLabel(title)
        info.addWidget(self._t_lbl)
        self._e_lbl = QLabel(email)
        info.addWidget(self._e_lbl)
        hdr.addLayout(info, 1)

        self._xb = QPushButton("×")
        self._xb.setFixedSize(28, 28)
        self._xb.setCursor(Qt.PointingHandCursor)
        self._xb.clicked.connect(self._dismiss)
        hdr.addWidget(self._xb)
        lay.addLayout(hdr)

        self._sep = QFrame()
        self._sep.setFixedHeight(1)
        lay.addWidget(self._sep)

        self._dl = QLabel(detail)
        self._dl.setWordWrap(True)
        lay.addWidget(self._dl)

        br = QHBoxLayout()
        br.setSpacing(10)

        self._rb = QPushButton("Retry")
        self._rb.setFixedHeight(40)
        self._rb.setCursor(Qt.PointingHandCursor)
        self._rb.clicked.connect(lambda: (self.retry.emit(self._id), self._dismiss()))
        br.addWidget(self._rb)

        self._fb = QPushButton("Fix Account Settings")
        self._fb.setFixedHeight(40)
        self._fb.setCursor(Qt.PointingHandCursor)
        self._fb.clicked.connect(lambda: (self.fix_account.emit(self._id), self._dismiss()))
        br.addWidget(self._fb)
        lay.addLayout(br)

    def refresh_theme(self):
        self.setStyleSheet(
            f"QWidget#ErrorDialog{{background:{C('surface_elevated')};"
            f"border:1px solid {rgba(C('danger'), 0.35)};border-radius:16px;}}"
        )
        self._ic_wrap.setStyleSheet(
            f"QFrame#ErrorIconWrap{{background:{rgba(C('danger'), 0.12)};border-radius:24px;border:none;}}"
        )
        self._ic.setStyleSheet(
            f"color:{C('danger')};font-size:24px;font-weight:900;background:transparent;border:none;"
        )
        self._t_lbl.setStyleSheet(
            f"font-size:15px;font-weight:700;color:{C('text_primary')};background:transparent;border:none;"
        )
        self._e_lbl.setStyleSheet(
            f"font-size:12px;color:{C('text_muted')};background:transparent;border:none;"
        )
        self._xb.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C('text_muted')};border:none;"
            f"font-size:16px;padding:0;min-height:0;border-radius:14px;}}"
            f"QPushButton:hover{{background:{C('surface')};color:{C('text_primary')};}}"
        )
        self._sep.setStyleSheet(f"background:{C('border')};border:none;")
        self._dl.setStyleSheet(
            f"font-size:12px;color:{C('text_secondary')};line-height:1.6;background:transparent;border:none;"
        )
        self._rb.setStyleSheet(
            f"QPushButton{{background:{C('surface')};color:{C('text')};border:1px solid {C('border')};"
            f"border-radius:10px;font-weight:600;font-size:13px;min-height:0;}}"
            f"QPushButton:hover{{background:{C('card_hover')};border-color:{rgba(C('accent'), 0.35)};}}"
        )
        self._fb.setStyleSheet(
            f"QPushButton{{background:{C('danger')};color:#fff;border:none;border-radius:10px;"
            f"font-weight:600;font-size:13px;min-height:0;}}"
            f"QPushButton:hover{{background:{rgba(C('danger'), 0.82)};}}"
        )

    def _dismiss(self):
        self.deleteLater()

    def _centre(self):
        p = self.parent()
        if p:
            self.move(
                (p.width() - self.width()) // 2, (p.height() - self.height()) // 2
            )
