"""Temas visuales: paleta y QSS para toda la app."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Paleta:
    """Colores de un tema. Inmutable para no mutarla por accidente."""

    fondo: str
    panel: str
    superficie: str
    superficie2: str
    borde: str
    texto: str
    tenue: str
    apagado: str
    acento: str
    acento_claro: str
    dorado: str
    peligro: str
    exito: str


OSCURO = Paleta(
    fondo="#120E18",
    panel="#1B1522",
    superficie="#241B2E",
    superficie2="#322540",
    borde="#4A3A58",
    texto="#F7F3FA",
    tenue="#C3B8CC",
    apagado="#9A8CA6",
    acento="#8B6FD8",
    acento_claro="#BFAEE8",
    dorado="#E8C07A",
    peligro="#E0607A",
    exito="#7FB069",
)

CLARO = Paleta(
    fondo="#F6F4FA",
    panel="#FFFFFF",
    superficie="#EFEBF5",
    superficie2="#E2DBEE",
    borde="#C9BED6",
    texto="#1E1826",
    tenue="#4A4152",
    apagado="#6B6274",
    acento="#6B4FC4",
    acento_claro="#4B3699",
    dorado="#9A6B1E",
    peligro="#B03050",
    exito="#3F7A34",
)


def paleta(nombre: str) -> Paleta:
    """La paleta elegida; lo desconocido cae al claro."""
    return OSCURO if nombre == "oscuro" else CLARO


def qss(p: Paleta) -> str:
    """Genera la hoja de estilos completa para la paleta dada."""
    return f"""
QWidget {{
    background-color: transparent;
    color: {p.texto};
    font-family: "Noto Sans", "Open Sans", "DejaVu Sans", sans-serif;
    font-size: 13px;
}}
QMainWindow, QDialog {{ background-color: {p.fondo}; }}
QWidget#central {{ background-color: {p.fondo}; }}
QWidget#barra {{ background-color: {p.panel}; border-bottom: 1px solid {p.borde}; }}
QWidget#pomodoro {{ background-color: transparent; }}
QScrollArea {{ background-color: transparent; border: none; }}
QScrollArea QWidget {{ background-color: transparent; }}
QLabel {{ background-color: transparent; }}

QLabel[titulo="1"] {{ font-size: 19px; font-weight: 700; }}
QLabel[tenue="1"] {{ color: {p.tenue}; }}
QLabel[dorado="1"] {{ color: {p.dorado}; font-weight: 700; }}
QLabel[paso="1"] {{ font-size: 13px; font-weight: 700; letter-spacing: 1px; }}
QLabel[seccion_titulo="1"] {{ font-size: 14px; font-weight: 700; color: {p.texto}; }}

QFrame#tarjeta {{
    background-color: {p.superficie2};
    border: 1px solid {p.borde};
    border-bottom: 2px solid {p.borde};
    border-radius: 12px;
}}
QFrame#tarjeta[borde="0"] {{ border: none; background: transparent; }}
QFrame#tarjeta[clase="1"] {{
    background-color: {p.superficie2};
    border: 1px solid {p.acento};
    border-bottom: 3px solid {p.acento};
    border-radius: 14px;
}}
QFrame#tarjeta[seccion="1"] {{
    background-color: {p.panel};
    border: 1px solid {p.borde};
    border-left: 3px solid {p.acento};
    border-radius: 10px;
}}
QFrame#tarjeta[seccion="1"][color="dorado"] {{ border-left-color: {p.dorado}; }}
QFrame#tarjeta[seccion="1"][color="exito"] {{ border-left-color: {p.exito}; }}
QFrame#tarjeta[seccion="1"][color="peligro"] {{ border-left-color: {p.peligro}; }}
QFrame#linea_seccion {{ background-color: {p.borde}; }}

QFrame#barra {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: 8px;
}}

QLabel#numero_clase {{
    background-color: {p.acento};
    color: #FFFFFF;
    font-size: 20px;
    font-weight: 700;
    border-radius: 22px;
    padding: 10px 0;
    min-width: 44px;
    min-height: 44px;
    qproperty-alignment: AlignCenter;
}}
QLabel#numero_clase[dorado="1"] {{ background-color: {p.dorado}; color: {p.fondo}; }}

QFrame#barra {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: 8px;
}}

QPushButton {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: 8px;
    padding: 7px 14px;
    color: {p.texto};
}}
QPushButton:hover {{ background-color: {p.superficie2}; }}
QPushButton:pressed {{ background-color: {p.borde}; }}
QPushButton[acento="1"] {{
    background-color: {p.acento};
    border-color: {p.acento};
    color: #FFFFFF;
    font-weight: 700;
}}
QPushButton[acento="1"]:hover {{ background-color: {p.acento_claro}; }}
QPushButton[peligro="1"] {{ border-color: {p.peligro}; }}

QRadioButton {{
    background-color: transparent;
    color: {p.texto};
    padding: 6px 8px;
    border-radius: 6px;
}}
QRadioButton:hover {{ background-color: {p.superficie}; }}
QRadioButton:checked {{
    background-color: {p.superficie2};
    color: {p.dorado};
    font-weight: 700;
}}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {p.acento};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {p.acento};
}}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    selection-background-color: {p.acento};
}}

QScrollBar:vertical {{
    background: {p.fondo};
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {p.borde};
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

QProgressBar {{
    background-color: {p.superficie};
    border: none;
    border-radius: 4px;
    text-align: center;
    height: 8px;
}}
QProgressBar::chunk {{
    background-color: {p.acento};
    border-radius: 4px;
}}

QTabWidget::pane {{ border: 1px solid {p.borde}; border-radius: 8px; }}
QTabBar::tab {{
    background-color: {p.panel};
    border: 1px solid {p.borde};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 12px;
    margin-right: 2px;
    color: {p.tenue};
}}
QTabBar::tab:selected {{
    background-color: {p.superficie};
    color: {p.dorado};
    font-weight: 700;
}}

QToolTip {{
    background-color: {p.superficie2};
    color: {p.texto};
    border: 1px solid {p.borde};
    padding: 4px;
}}
"""
