"""
MailShield – Premium Theme System (v11)
Scoped selectors, refined dark/light contrast, complete control styling,
and platform-aware shortcut labels.
"""

import sys
from pathlib import Path
from PyQt5.QtGui import QColor, QFont, QFontDatabase
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QObject, QSettings, pyqtSignal

APP_NAME = "MailShield"
ORG_NAME = "MailShield"
SETTINGS = QSettings(ORG_NAME, APP_NAME)
_ICONS_DIR = Path(__file__).parent / "icons"


class _ThemeBus(QObject):
    """Global signal bus fired whenever theme, accent, or background changes."""

    changed = pyqtSignal()


theme_bus = _ThemeBus()


def shortcut_hint(key: str) -> str:
    """Return a platform-appropriate shortcut label (e.g. '⌘N' on macOS, 'Ctrl+N' elsewhere)."""
    if sys.platform == "darwin":
        return f"⌘{key}"
    return f"Ctrl+{key}"


# ── Font Resolution ──────────────────────────────────────────────────
def _resolve_font() -> str:
    """
    Return the best available system font family name.
    Safe to call even before a QApplication exists – returns a
    generic fallback in that case so the module never aborts on import.
    """
    try:
        db = QFontDatabase()
        families = set(db.families())
        for name in ["SF Pro Text", "Segoe UI", "Helvetica Neue", "Ubuntu"]:
            if name in families:
                return name
        return QFontDatabase.systemFont(QFontDatabase.GeneralFont).family()
    except Exception:
        return "system-ui"


FONT_FAMILY_QT: str = "system-ui"
FONT_FAMILY_CSS: str = "'system-ui', system-ui, sans-serif"

# ── Design Tokens ────────────────────────────────────────────────────
_DARK = {
    "bg": "#0b1120",
    "surface": "#111a2e",
    "surface_elevated": "#18243d",
    "border": "#223252",
    "text": "#e2e8f0",
    "text_primary": "#f8fafc",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
    "success": "#22c55e",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    "card_hover": "#1b2844",
    "sidebar": "#070c17",
    "glass": "rgba(15, 23, 42, 0.80)",
    "glass_strong": "rgba(15, 23, 42, 0.92)",
}
_LIGHT = {
    "bg": "#f4f7fb",
    "surface": "#ffffff",
    "surface_elevated": "#eef2f7",
    "border": "#dce4ef",
    "text": "#1e293b",
    "text_primary": "#0f172a",
    "text_secondary": "#475569",
    "text_muted": "#64748b",
    "success": "#16a34a",
    "warning": "#d97706",
    "danger": "#dc2626",
    "card_hover": "#e9eff7",
    "sidebar": "#edf2f8",
    "glass": "rgba(255, 255, 255, 0.80)",
    "glass_strong": "rgba(255, 255, 255, 0.94)",
}

ACCENT_PRESETS = {
    "Ocean Blue": "#3b82f6",
    "Emerald": "#10b981",
    "Violet": "#8b5cf6",
    "Rose": "#f43f5e",
    "Amber": "#f59e0b",
    "Cyan": "#06b6d4",
}


class ThemeManager:
    @staticmethod
    def theme() -> str:
        val = SETTINGS.value("theme", "dark")
        return val if val in ("dark", "light") else "dark"

    @staticmethod
    def set_theme(t: str):
        if t in ("dark", "light"):
            SETTINGS.setValue("theme", t)

    @staticmethod
    def accent() -> str:
        return SETTINGS.value("accent_color", "#3b82f6")

    @staticmethod
    def set_accent(color: str):
        SETTINGS.setValue("accent_color", color)

    @staticmethod
    def palette():
        return _DARK if ThemeManager.theme() == "dark" else _LIGHT

    @staticmethod
    def C(key: str) -> str:
        if key == "accent":
            return ThemeManager.accent()
        if key == "accent_hover":
            return QColor(ThemeManager.accent()).darker(118).name()
        if key == "gradient_start":
            return ThemeManager.accent()
        if key == "gradient_end":
            c = QColor(ThemeManager.accent())
            h, s, v, _ = c.getHsvF()
            return QColor.fromHsvF((h + 0.08) % 1.0, s, min(v * 1.1, 1.0)).name()
        return ThemeManager.palette().get(key, "#000000")


def C(key: str) -> str:
    return ThemeManager.C(key)


def rgba(hex_color: str, alpha: float) -> str:
    """Convert a #RRGGBB hex string and 0.0-1.0 alpha into Qt-safe rgba(r,g,b,a)."""
    c = QColor(hex_color)
    if not c.isValid():
        return hex_color
    a = max(0, min(255, int(round(alpha * 255))))
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {a})"


def has_bg_image() -> bool:
    """Return True if a valid custom background image is currently active."""
    p = SETTINGS.value("bg_image", "")
    return bool(p and Path(str(p)).exists())


def panel_bg(token: str, glass_alpha: float = 0.84) -> str:
    """Return translucent glass background when a custom bg image is set, else solid token."""
    base = C(token)
    if has_bg_image():
        return rgba(base, glass_alpha)
    return base


def ensure_font_resolved():
    """
    Refresh the module-level font globals after QApplication has been created.
    """
    global FONT_FAMILY_QT, FONT_FAMILY_CSS
    resolved = _resolve_font()
    if resolved != "system-ui":
        FONT_FAMILY_QT = resolved
        FONT_FAMILY_CSS = f"'{FONT_FAMILY_QT}', system-ui, sans-serif"


def apply_theme(app: QApplication):
    global FONT_FAMILY_QT, FONT_FAMILY_CSS
    FONT_FAMILY_QT = _resolve_font()
    FONT_FAMILY_CSS = f"'{FONT_FAMILY_QT}', system-ui, sans-serif"

    font = QFont(FONT_FAMILY_QT, 13)
    app.setFont(font)

    acc = C("accent")
    acch = C("accent_hover")
    bg = C("bg")
    surf = C("surface")
    surfe = C("surface_elevated")
    bdr = C("border")
    txt = C("text")
    txtp = C("text_primary")
    muted = C("text_muted")
    hover = C("card_hover")
    danger = C("danger")
    glass = C("glass")

    app.setStyleSheet(
        f"""
    * {{ font-family: {FONT_FAMILY_CSS}; }}
    QMainWindow {{ background: {bg}; color: {txt}; }}
    QDialog {{ background: {bg}; color: {txt}; }}
    QMessageBox {{ background: {surf}; color: {txt}; }}
    QMessageBox QLabel {{ color: {txt}; background: transparent; border: none; }}

    QLabel {{ color: {txt}; background: transparent; border: none; }}

    /* ── Scoped panels ── */
    QFrame#GlassSidebar, QWidget#GlassSidebar {{
        background: {panel_bg('sidebar', 0.88)};
        border: none;
        border-right: 1px solid {bdr};
    }}

    QFrame#ListPanel, QWidget#ListPanel {{
        background: {panel_bg('surface', 0.86)};
        border: none;
        border-right: 1px solid {bdr};
    }}

    QFrame#DetailPanel, QWidget#DetailPanel {{
        background: {panel_bg('bg', 0.78)};
        border: none;
    }}

    /* ── General controls ── */
    QPushButton {{
        background: {acc}; color: #fff; border: none; border-radius: 8px;
        padding: 7px 16px; font-weight: 600; font-size: 13px;
    }}
    QPushButton:hover {{ background: {acch}; }}
    QPushButton:disabled {{ background: {surfe}; color: {muted}; }}

    QPushButton[class="secondary"] {{
        background: {surfe}; color: {txtp}; border: 1px solid {bdr};
    }}
    QPushButton[class="secondary"]:hover {{
        background: {hover}; border-color: {rgba(acc, 0.4)};
    }}
    QPushButton[class="ghost"] {{
        background: transparent; color: {txt}; border: none;
    }}
    QPushButton[class="ghost"]:hover {{ background: {hover}; }}
    QPushButton[class="danger-outline"] {{
        background: transparent; color: {danger}; border: 1px solid {danger};
    }}
    QPushButton[class="danger-outline"]:hover {{
        background: {danger}; color: #fff;
    }}

    /* Inputs */
    QLineEdit, QTextEdit, QComboBox {{
        background: {surfe}; border: 1px solid {bdr};
        border-radius: 8px; padding: 7px 12px; color: {txtp}; font-size: 13px;
        selection-background-color: {acc}; selection-color: #ffffff;
    }}
    QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
        border: 1.5px solid {acc}; background: {surf};
    }}
    QComboBox {{ min-height: 22px; padding-right: 28px; }}
    QComboBox::drop-down {{
        subcontrol-origin: padding; subcontrol-position: top right;
        width: 24px; border: none; background: transparent;
    }}
    QComboBox::down-arrow {{
        width: 0; height: 0;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {muted};
        margin-right: 6px;
    }}
    QComboBox QAbstractItemView {{
        background: {surf}; border: 1px solid {bdr};
        selection-background-color: {rgba(acc, 0.16)}; selection-color: {txtp};
        color: {txtp}; border-radius: 8px; padding: 4px; outline: none;
    }}

    /* Checkboxes */
    QCheckBox {{
        color: {txt}; spacing: 8px; background: transparent;
    }}
    QCheckBox::indicator {{
        width: 18px; height: 18px; border-radius: 5px;
        border: 1.5px solid {bdr}; background: {surfe};
    }}
    QCheckBox::indicator:hover {{ border-color: {acc}; }}
    QCheckBox::indicator:checked {{
        background: {acc}; border-color: {acc};
        image: url({(_ICONS_DIR / 'check.svg').as_posix()});
    }}

    /* Sliders */
    QSlider::groove:horizontal {{
        height: 6px; border-radius: 3px; background: {bdr};
    }}
    QSlider::sub-page:horizontal {{
        height: 6px; border-radius: 3px; background: {acc};
    }}
    QSlider::handle:horizontal {{
        width: 16px; height: 16px; margin: -5px 0;
        border-radius: 8px; background: {acc};
        border: 2px solid #ffffff;
    }}
    QSlider::handle:horizontal:hover {{ background: {acch}; }}

    /* List widget – email list only */
    QListWidget#EmailList {{
        background: transparent; border: none; outline: none;
    }}
    QListWidget#EmailList::item {{
        background: transparent; border-bottom: 1px solid {bdr}; padding: 0;
    }}
    QListWidget#EmailList::item:selected {{ background: {rgba(acc, 0.12)}; }}
    QListWidget#EmailList::item:hover {{ background: {hover}; }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: transparent; width: 8px; margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {bdr}; border-radius: 4px; min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {muted}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

    QScrollBar:horizontal {{
        background: transparent; height: 8px; margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {bdr}; border-radius: 4px; min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{ background: {muted}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

    /* Misc */
    QSplitter::handle {{ background: {bdr}; width: 1px; height: 1px; }}
    QToolTip {{
        background: {surfe}; color: {txtp}; border: 1px solid {bdr};
        border-radius: 6px; padding: 6px 10px; font-size: 12px;
    }}
    QToolButton {{
        background: transparent; border: none; border-radius: 8px;
        padding: 6px 12px; color: {txt};
    }}
    QToolButton:hover {{ background: {hover}; }}
    QToolButton:checked {{ background: {rgba(acc, 0.13)}; color: {acc}; font-weight: 700; }}
    QTabWidget::pane {{ border: 1px solid {bdr}; border-radius: 8px; margin-top: -1px; }}
    QTabBar::tab {{
        background: transparent; border: none; padding: 8px 16px;
        color: {muted}; font-size: 13px;
    }}
    QTabBar::tab:selected {{ color: {acc}; border-bottom: 2px solid {acc}; font-weight: 600; }}
    QTabBar::tab:hover {{ color: {txtp}; }}
    QGroupBox {{
        border: 1px solid {bdr}; border-radius: 10px;
        margin-top: 16px; padding-top: 12px; color: {txt};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin; subcontrol-position: top left;
        padding: 0 8px; color: {muted}; font-size: 11px;
        font-weight: 700; letter-spacing: 0.5px;
    }}
    """
    )
    theme_bus.changed.emit()
