"""
MailShield – Shared UI Components
CardWidget · PasswordField · EmailListItem · EmptyState
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt5.QtCore import Qt, QSize, QByteArray, QEvent
from PyQt5.QtGui import QColor, QPixmap, QPainter, QIcon
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import (
    QFrame,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QSizePolicy,
)

from theme import C, rgba, theme_bus
from utils import ago, make_avatar

if TYPE_CHECKING:
    try:
        from engine import EmailMsg
    except ImportError:
        pass

try:
    from engine import EmailMsg  # type: ignore[assignment]
except ImportError:
    EmailMsg = object  # type: ignore[assignment,misc]

_ICONS_DIR = Path(__file__).parent / "icons"

_ATTACHMENT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
  fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66
           l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48"/>
</svg>"""


def _tinted_svg_pixmap(name: str, size: int, color: str) -> QPixmap:
    """Load an SVG from icons/ and tint it to `color`."""
    path = _ICONS_DIR / f"{name}.svg"
    if not path.exists():
        return QPixmap()
    try:
        content = path.read_text(encoding="utf-8")
        for old in (
            "#000000", "#000", "black", "#1a1a1a", "#333333",
            "#333", "#222222", "#222", "#111111", "#111", "#0f0f0f", "currentColor",
        ):
            content = content.replace(old, color)
        renderer = QSvgRenderer(QByteArray(content.encode("utf-8")))
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        renderer.render(p)
        p.end()
        return pm
    except Exception:
        return QPixmap()


def _attachment_pixmap(size: int = 13, color: str = "#64748b") -> QPixmap:
    svg_data = _ATTACHMENT_SVG.format(color=color).encode()
    renderer = QSvgRenderer(QByteArray(svg_data))
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter)
    painter.end()
    return pm


# ── Card ──────────────────────────────────────────────────────────────
class CardWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CardWidget")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.refresh_theme()
        theme_bus.changed.connect(self.refresh_theme)

    def refresh_theme(self):
        self.setStyleSheet(
            f"""
            QFrame#CardWidget {{
                background: {C('surface')};
                border: 1px solid {C('border')};
                border-radius: 12px;
            }}
        """
        )


# ── PasswordField ──────────────────────────────────────────────────────
class PasswordField(QWidget):
    def __init__(self, placeholder: str = "Password", parent=None):
        super().__init__(parent)
        self._focused = False
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._box = QFrame()
        self._box.setObjectName("PasswordBox")
        self._box.setAttribute(Qt.WA_StyledBackground, True)
        ly = QHBoxLayout(self._box)
        ly.setSpacing(0)
        ly.setContentsMargins(0, 0, 4, 0)

        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setEchoMode(QLineEdit.Password)
        self.edit.setMinimumHeight(40)
        self.edit.installEventFilter(self)
        ly.addWidget(self.edit, 1)

        self._eye = QPushButton()
        self._eye.setFixedSize(32, 32)
        self._eye.setCheckable(True)
        self._eye.setCursor(Qt.PointingHandCursor)
        self._eye.setIconSize(QSize(16, 16))
        self._eye.toggled.connect(self._on_toggle)
        ly.addWidget(self._eye)

        outer.addWidget(self._box)
        self.refresh_theme()
        theme_bus.changed.connect(self.refresh_theme)

    def eventFilter(self, obj, ev):
        if obj is self.edit:
            if ev.type() == QEvent.FocusIn:
                self._focused = True
                self._apply_box_style()
            elif ev.type() == QEvent.FocusOut:
                self._focused = False
                self._apply_box_style()
        return super().eventFilter(obj, ev)

    def _on_toggle(self, on: bool):
        self.edit.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
        self._update_eye_icon()

    def _update_eye_icon(self):
        on = self._eye.isChecked()
        icon_name = "eye" if on else "eye-closed"
        col = C("accent") if on else C("text_muted")
        pm = _tinted_svg_pixmap(icon_name, 16, col)
        if not pm.isNull():
            self._eye.setIcon(QIcon(pm))
            self._eye.setText("")
        else:
            self._eye.setText("◉")

    def _apply_box_style(self):
        bdr = C("accent") if self._focused else C("border")
        bw = "1.5px" if self._focused else "1px"
        bg = C("surface") if self._focused else C("surface_elevated")
        self._box.setStyleSheet(
            f"QFrame#PasswordBox {{ background: {bg}; border: {bw} solid {bdr}; border-radius: 10px; }}"
        )

    def refresh_theme(self):
        self._apply_box_style()
        self.edit.setStyleSheet(
            f"""
            QLineEdit {{
                border: none;
                background: transparent;
                color: {C('text_primary')};
                padding: 8px 10px 8px 12px;
                font-size: 13px;
            }}
            QLineEdit:focus {{ border: none; background: transparent; }}
        """
        )
        self._eye.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0;
                min-height: 0;
            }}
            QPushButton:hover {{ background: {C('card_hover')}; }}
        """
        )
        self._update_eye_icon()

    def text(self) -> str:
        return self.edit.text()

    def setText(self, t: str):
        self.edit.setText(t)

    @property
    def returnPressed(self):
        return self.edit.returnPressed


def _clean_snippet(raw: str) -> str:
    """Strip noisy email artifacts like '[image: Logo]' and collapse whitespace."""
    if not raw:
        return ""
    import re as _re

    cleaned = _re.sub(r"\[image:[^\]]*\]", " ", raw, flags=_re.IGNORECASE)
    cleaned = _re.sub(r"https?://\S+", " ", cleaned)
    cleaned = " ".join(cleaned.replace("\u200c", " ").replace("\u200b", " ").split())
    return cleaned[:150]


# ── EmailListItem ──────────────────────────────────────────────────────
class EmailListItem(QWidget):
    """
    Outlook-inspired email list card:
    Unread accent stripe · Avatar · Sender/Icons/Time · Full-width Subject · 2-line Preview + Risk pill
    """

    def __init__(self, email: "EmailMsg", parent=None):
        super().__init__(parent)
        self.email = email
        self._stripe = None
        self._sender = None
        self._star_lbl = None
        self._att_lbl = None
        self._ts = None
        self._subj = None
        self._badge = None
        self._snip = None
        self._build()
        self.refresh_theme()

    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Unread indicator bar
        self._stripe = QFrame()
        self._stripe.setFixedWidth(3)
        root.addWidget(self._stripe)

        inner = QHBoxLayout()
        inner.setContentsMargins(12, 10, 14, 10)
        inner.setSpacing(11)

        # Avatar
        av = make_avatar(self.email.from_name or self.email.from_email or "?", 34)
        inner.addWidget(av, 0, Qt.AlignTop)

        # Text stack
        txt = QVBoxLayout()
        txt.setSpacing(3)
        txt.setContentsMargins(0, 0, 0, 0)

        # Row 1: Sender + Star + Attachment + Timestamp
        r1 = QHBoxLayout()
        r1.setSpacing(5)
        self._sender = QLabel(self.email.from_name or self.email.from_email or "Unknown")
        self._sender.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._sender.setMinimumWidth(80)
        r1.addWidget(self._sender, 1)

        if getattr(self.email, "is_starred", False):
            self._star_lbl = QLabel()
            self._star_lbl.setFixedSize(13, 13)
            self._star_lbl.setStyleSheet("background: transparent; border: none;")
            self._star_lbl.setToolTip("Starred")
            r1.addWidget(self._star_lbl)

        if getattr(self.email, "has_attachments", False):
            self._att_lbl = QLabel()
            self._att_lbl.setFixedSize(13, 13)
            self._att_lbl.setStyleSheet("background: transparent; border: none;")
            self._att_lbl.setToolTip("Has attachments")
            r1.addWidget(self._att_lbl)

        self._ts = QLabel(ago(self.email.date_sent))
        r1.addWidget(self._ts)
        txt.addLayout(r1)

        # Row 2: Full-width Subject
        self._subj = QLabel(self.email.subject or "(No Subject)")
        self._subj.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._subj.setMinimumWidth(80)
        txt.addWidget(self._subj)

        # Row 3: Rich preview snippet + compact risk pill
        r3 = QHBoxLayout()
        r3.setSpacing(8)
        snip = _clean_snippet(self.email.snippet or "")
        self._snip = QLabel(snip or "No message preview")
        self._snip.setWordWrap(True)
        self._snip.setMaximumHeight(32)
        self._snip.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        r3.addWidget(self._snip, 1, Qt.AlignTop)

        self._badge = QLabel()
        self._badge.setAlignment(Qt.AlignCenter)
        self._badge.setFixedWidth(40)
        self._badge.setFixedHeight(17)
        r3.addWidget(self._badge, 0, Qt.AlignTop)
        txt.addLayout(r3)

        inner.addLayout(txt, 1)

        wrap = QFrame()
        wrap.setObjectName("EmailRowWrap")
        wrap.setLayout(inner)
        wrap.setStyleSheet("QFrame#EmailRowWrap { background: transparent; border: none; }")
        root.addWidget(wrap, 1)

    def refresh_theme(self):
        unread = not self.email.is_read
        risk = self.email.security_risk or "unknown"

        self._stripe.setStyleSheet(
            f"background: {C('accent') if unread else 'transparent'}; border: none;"
        )
        self._sender.setStyleSheet(
            f"color: {C('text_primary')}; font-size: 13px; "
            f"font-weight: {'700' if unread else '500'};"
            f"background: transparent; border: none;"
        )
        if self._star_lbl is not None:
            pm = _tinted_svg_pixmap("star-fill", 12, "#f59e0b")
            if not pm.isNull():
                self._star_lbl.setPixmap(pm)
        if self._att_lbl is not None:
            self._att_lbl.setPixmap(_attachment_pixmap(12, C("text_muted")))
        self._ts.setStyleSheet(
            f"color: {C('accent') if unread else C('text_muted')}; "
            f"font-size: 11px; font-weight: {'700' if unread else '500'};"
            f"background: transparent; border: none;"
        )
        self._subj.setStyleSheet(
            f"color: {C('text_primary') if unread else C('text_secondary')}; "
            f"font-size: 12px; font-weight: {'600' if unread else '400'};"
            f"background: transparent; border: none;"
        )
        _risk = {
            "safe": (C("success"), "SAFE"),
            "suspicious": (C("warning"), "WARN"),
            "dangerous": (C("danger"), "RISK"),
            "unknown": (C("text_muted"), "—"),
        }
        rc, rl = _risk.get(risk, (C("text_muted"), "—"))
        self._badge.setText(rl)
        self._badge.setStyleSheet(
            f"background: {rgba(rc, 0.12)}; color: {rc}; border: 1px solid {rgba(rc, 0.28)}; "
            f"border-radius: 9px; padding: 0; font-size: 9px; font-weight: 800; letter-spacing: 0.4px;"
        )
        if self._snip is not None:
            self._snip.setStyleSheet(
                f"color: {C('text_muted')}; font-size: 11px; line-height: 1.3; "
                f"background: transparent; border: none;"
            )

    def sizeHint(self):
        return QSize(340, 84)


# ── Empty state ────────────────────────────────────────────────────────
class EmptyState(QWidget):
    def __init__(
        self,
        icon: str,
        title: str,
        subtitle: str = "",
        parent=None,
        icon_name: str = "inbox",
    ):
        super().__init__(parent)
        self._icon_fallback = icon
        self._icon_name = icon_name
        self.setStyleSheet("background: transparent;")
        ly = QVBoxLayout(self)
        ly.setAlignment(Qt.AlignCenter)
        ly.setSpacing(12)

        self._ic = QLabel()
        self._ic.setFixedSize(68, 68)
        self._ic.setAlignment(Qt.AlignCenter)
        ly.addWidget(self._ic, 0, Qt.AlignHCenter)

        self._t = QLabel(title)
        self._t.setAlignment(Qt.AlignCenter)
        ly.addWidget(self._t)

        self._s = None
        if subtitle:
            self._s = QLabel(subtitle)
            self._s.setAlignment(Qt.AlignCenter)
            self._s.setWordWrap(True)
            ly.addWidget(self._s)

        self.refresh_theme()

    def refresh_theme(self):
        pm = _tinted_svg_pixmap(self._icon_name, 28, C("accent"))
        if not pm.isNull():
            self._ic.setPixmap(pm)
            self._ic.setText("")
        else:
            self._ic.setText(self._icon_fallback)
        self._ic.setStyleSheet(
            f"background: {rgba(C('accent'), 0.10)}; color: {C('accent')}; "
            f"border: 1px solid {rgba(C('accent'), 0.22)}; border-radius: 34px; font-size: 26px;"
        )
        self._t.setStyleSheet(
            f"color: {C('text_primary')}; font-size: 15px; font-weight: 700; "
            f"background: transparent; border: none;"
        )
        if self._s is not None:
            self._s.setStyleSheet(
                f"color: {C('text_muted')}; font-size: 12px; "
                f"background: transparent; border: none;"
            )
