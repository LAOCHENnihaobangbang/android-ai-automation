"""Jianying text style mapper — packaging styles → Jianying native text styles."""

STYLE_DEFAULT = {
    "font_id": "default",
    "font_size": 9.0,          # Jianying internal unit (~48px visual)
    "font_color": "#FFFFFF",
    "font_color_dark": "#FFFFFF",
    "background_color": "#00000000",
    "background_alpha": 0.0,
    "bold": False,
    "italic": False,
    "underline": False,
    "alignment": 1,            # center
    "position": "bottom",
    "y_offset": -0.15,         # safe area offset from bottom
    "stroke": {"width": 1.5, "color": "#000000"},
    "shadow": {"enabled": False},
}

STYLE_WARNING = {
    "font_id": "warning",
    "font_size": 11.0,         # larger ~52px
    "font_color": "#FF4444",
    "font_color_dark": "#FF4444",
    "background_color": "#88000044",
    "background_alpha": 0.3,
    "bold": True,
    "italic": False,
    "underline": False,
    "alignment": 1,
    "position": "center",      # center-screen for emphasis
    "y_offset": 0.0,
    "stroke": {"width": 2.0, "color": "#440000"},
    "shadow": {"enabled": True, "color": "#33000055", "offset_x": 2, "offset_y": 2},
}

STYLE_HIGHLIGHT = {
    "font_id": "highlight",
    "font_size": 10.0,
    "font_color": "#FFD700",   # gold
    "font_color_dark": "#FFD700",
    "background_color": "#00000000",
    "background_alpha": 0.0,
    "bold": True,
    "italic": False,
    "underline": True,
    "alignment": 1,
    "position": "bottom",
    "y_offset": -0.15,
    "stroke": {"width": 1.5, "color": "#8B7500"},
    "shadow": {"enabled": False},
}

STYLE_TEXT_CARD = {
    "font_id": "text_card",
    "font_size": 8.0,
    "font_color": "#FFFFFF",
    "font_color_dark": "#FFFFFF",
    "background_color": "#CC0000CC",
    "background_alpha": 0.8,
    "bold": True,
    "italic": False,
    "underline": False,
    "alignment": 1,
    "position": "center",
    "y_offset": 0.0,
    "stroke": {"width": 2.0, "color": "#660000"},
    "shadow": {"enabled": True, "color": "#99000066", "offset_x": 3, "offset_y": 3},
}


def get_style(style_name: str) -> dict:
    """Get a Jianying text style by name."""
    styles = {
        "default": STYLE_DEFAULT,
        "warning": STYLE_WARNING,
        "highlight": STYLE_HIGHLIGHT,
        "text_card": STYLE_TEXT_CARD,
    }
    return styles.get(style_name, STYLE_DEFAULT)


def get_style_for_block(is_warning: bool, is_highlighted: bool) -> dict:
    """Pick the right style based on block flags."""
    if is_warning:
        return STYLE_WARNING
    if is_highlighted:
        return STYLE_HIGHLIGHT
    return STYLE_DEFAULT
