"""
MailShield – Scoped QSS for the security dashboard & ML panel.
Isolated from email content styles to prevent bleeding, theme-aware (dark/light).
"""

from theme import C


def analysis_panel_qss():
    """Return scoped style sheet for #SecurityPanel and #MLPanel."""
    surf = C("surface")
    bdr = C("border")
    txt = C("text")
    surfe = C("surface_elevated")
    return f"""
    QWidget#SecurityPanel {{
        background: {surf};
        border: 1px solid {bdr};
        border-radius: 14px;
        padding: 16px;
    }}
    QWidget#SecurityPanel QLabel {{
        color: {txt};
        background: transparent;
        border: none;
    }}
    QWidget#SecurityPanel QProgressBar {{
        background: {surfe};
        height: 6px;
        border-radius: 3px;
        border: none;
    }}
    QWidget#SecurityPanel QProgressBar::chunk {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {C('danger')},
            stop:1 {C('warning')}
        );
        border-radius: 3px;
    }}

    QWidget#MLPanel {{
        background: {surf};
        border: 1px solid {bdr};
        border-radius: 14px;
        padding: 16px;
    }}
    QWidget#MLPanel QLabel {{
        color: {txt};
        background: transparent;
        border: none;
    }}
    QWidget#MLPanel QProgressBar {{
        background: {surfe};
        height: 6px;
        border-radius: 3px;
        border: none;
    }}
    QWidget#MLPanel QProgressBar::chunk {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {C('danger')},
            stop:1 {C('warning')}
        );
        border-radius: 3px;
    }}
    """
