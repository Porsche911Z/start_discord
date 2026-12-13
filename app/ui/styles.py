MAIN_CONTAINER_STYLE = """
QFrame#MainContainer {
    background-color: #1A132E;
    border: 2px solid #0A0614;
    border-radius: 16px;
}
"""

HEADER_BTN_STYLE = """
QPushButton {
    background-color: #281E46;
    color: #D1C4E9;
    border: 1px solid #0A0614;
    border-radius: 8px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #453575;
    color: #FFFFFF;
}
"""

CLOSE_BTN_STYLE = """
QPushButton {
    background-color: #281E46;
    color: #D1C4E9;
    border: 1px solid #0A0614;
    border-radius: 8px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #C62828;
    color: #FFFFFF;
}
"""

KILL_DISCORD_BTN_STYLE = """
QPushButton {
    background-color: #281E46;
    color: #E1BEE7;
    border: 2px solid #0A0614;
    border-radius: 11px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton:hover {
    background-color: #3B2C63;
    color: #FFFFFF;
    border: 2px solid #7E57C2;
}
QPushButton:pressed {
    background-color: #C62828;
    color: #FFFFFF;
}
"""

STATUS_BOX_STYLE = """
QFrame {
    background-color: #281E46;
    border: 2px solid #0A0614;
    border-radius: 12px;
}
"""

BATS_LIST_STYLE = """
QListWidget {
    background-color: #1E1635;
    border: 1px solid #0A0614;
    border-radius: 8px;
    padding: 4px;
    color: #EDE7F6;
    font-size: 12px;
    font-weight: 600;
    outline: none;
}
QListWidget::item {
    padding: 6px 10px;
    border-radius: 6px;
    margin-bottom: 2px;
}
QListWidget::item:hover {
    background-color: #36295C;
}
QListWidget::item:selected {
    background-color: #673AB7;
    color: #FFFFFF;
}
QScrollBar:vertical {
    background: #1A132E;
    width: 8px;
    border-radius: 4px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #4A387A;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #7E57C2;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


def get_drop_zone_style(filled: bool, hover: bool = False) -> str:
    if filled:
        return """
        DropZoneWidget {
            background-color: #281E46;
            border: 2px solid #0B0714;
            border-radius: 12px;
        }
        QLabel {
            color: #F3E5F5;
            font-size: 13px;
            font-weight: 600;
            background: transparent;
            border: none;
        }
        QPushButton {
            background-color: #3B2C63;
            color: #E1BEE7;
            border: 1px solid #0B0714;
            border-radius: 8px;
            font-size: 13px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #D32F2F;
            color: #FFFFFF;
        }
        """

    bg = "#332757" if hover else "#281E46"
    border_color = "#9575CD" if hover else "#0B0714"
    return f"""
    DropZoneWidget {{
        background-color: {bg};
        border: 2px dashed {border_color};
        border-radius: 12px;
    }}
    QLabel {{
        color: #C5B3E6;
        font-size: 13px;
        font-weight: 500;
        background: transparent;
        border: none;
    }}
    """


def get_search_btn_style(mode: str) -> str:
    if mode == "scanning":
        return """
        QPushButton {
            background-color: #4A357A;
            color: #FFFFFF;
            border: 2px solid #0A0614;
            border-radius: 11px;
            font-size: 13px;
            font-weight: 700;
        }
        QPushButton:hover {
            background-color: #5E4399;
        }
        """
    if mode == "enabled":
        return """
        QPushButton {
            background-color: #673AB7;
            color: #FFFFFF;
            border: 2px solid #0A0614;
            border-radius: 11px;
            font-size: 13px;
            font-weight: 700;
        }
        QPushButton:hover {
            background-color: #7E57C2;
        }
        QPushButton:pressed {
            background-color: #512DA8;
        }
        """
    return """
    QPushButton {
        background-color: #2C2540;
        color: #6E6585;
        border: 2px solid #0A0614;
        border-radius: 11px;
        font-size: 13px;
        font-weight: 700;
    }
    """


def get_toggle_btn_style(state: str) -> str:
    if state == "stopped":
        return """
        QPushButton {
            background-color: #C62828;
            color: #FFFFFF;
            border: 2px solid #0A0614;
            border-radius: 11px;
            font-size: 13px;
            font-weight: 700;
        }
        QPushButton:hover {
            background-color: #E53935;
        }
        """
    if state == "running":
        return """
        QPushButton {
            background-color: #2E7D32;
            color: #FFFFFF;
            border: 2px solid #0A0614;
            border-radius: 11px;
            font-size: 13px;
            font-weight: 700;
        }
        QPushButton:hover {
            background-color: #388E3C;
        }
        """
    return """
    QPushButton {
        background-color: #3A3548;
        color: #7D768F;
        border: 2px solid #0A0614;
        border-radius: 11px;
        font-size: 13px;
        font-weight: 700;
    }
    """