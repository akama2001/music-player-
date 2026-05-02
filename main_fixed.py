"""
Р“Р»Р°РІРЅРѕРµ РїСЂРёР»РѕР¶РµРЅРёРµ СЂР°РґРёРѕ-РїР»РµРµСЂР°
"""
import sys
import os
import math
from pathlib import Path
from typing import Optional

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QSlider, QLabel, QListWidget, QListWidgetItem,
    QSystemTrayIcon, QMenu, QAction, QStyleFactory, QFrame,
    QSplitter, QScrollArea, QFileDialog, QLineEdit,
    QDialog, QFormLayout, QSpinBox, QDialogButtonBox, QColorDialog,
    QStyledItemDelegate, QStyle, QStyleOptionViewItem
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QSize, QPoint, QSettings, QRect
)
from PyQt5.QtGui import (
    QIcon, QPixmap, QFont, QColor, QPalette, QPainter, QBrush,
    QPen, QPainterPath, QFontDatabase, QLinearGradient, QBrush
)

import vlc
from radio import VLCPlayer, PlaybackState, TrackInfo
from playlist import M3UParser, RadioStation


# =============================================================================
# SCROLLING LABEL WIDGET
# =============================================================================

class ScrollingLabel(QLabel):
    """Р’РёРґР¶РµС‚ СЃ Р±РµРіСѓС‰РµР№ СЃС‚СЂРѕРєРѕР№ С‚РµРєСЃС‚Р°"""
    
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._full_text = text
        self._scroll_position = 0
        self._scroll_timer = QTimer(self)
        self._scroll_timer.timeout.connect(self._scroll_text)
        self._scroll_step = 1
        self._scroll_delay = 50  # РјСЃ РјРµР¶РґСѓ С€Р°РіР°РјРё
        self._pause_delay = 2000  # РїР°СѓР·Р° РІ РЅР°С‡Р°Р»Рµ Рё РєРѕРЅС†Рµ
        self._is_paused = False
        self._pause_timer = QTimer(self)
        self._pause_timer.setSingleShot(True)
        self._pause_timer.timeout.connect(self._resume_scrolling)
        self.setMinimumWidth(100)
        
    def setText(self, text):
        """РЈСЃС‚Р°РЅРѕРІРєР° С‚РµРєСЃС‚Р° СЃ Р°РІС‚РѕРјР°С‚РёС‡РµСЃРєРёРј РІРєР»СЋС‡РµРЅРёРµРј РїСЂРѕРєСЂСѓС‚РєРё РµСЃР»Рё РЅСѓР¶РЅРѕ"""
        self._full_text = text
        self._scroll_position = 0
        super().setText(text)
        
        # РџСЂРѕРІРµСЂСЏРµРј, РЅСѓР¶РЅР° Р»Рё РїСЂРѕРєСЂСѓС‚РєР°
        self._check_if_needs_scrolling()
    
    def _check_if_needs_scrolling(self):
        """РџСЂРѕРІРµСЂРєР°, РЅСѓР¶РЅР° Р»Рё РїСЂРѕРєСЂСѓС‚РєР° С‚РµРєСЃС‚Р°"""
        # РћСЃС‚Р°РЅР°РІР»РёРІР°РµРј РїСЂРµРґС‹РґСѓС‰СѓСЋ РїСЂРѕРєСЂСѓС‚РєСѓ
        self._scroll_timer.stop()
        
        # РџРѕР»СѓС‡Р°РµРј С€РёСЂРёРЅСѓ С‚РµРєСЃС‚Р°
        font_metrics = self.fontMetrics()
        text_width = font_metrics.width(self._full_text)
        
        # Р•СЃР»Рё С‚РµРєСЃС‚ С€РёСЂРµ РІРёРґР¶РµС‚Р°, Р·Р°РїСѓСЃРєР°РµРј РїСЂРѕРєСЂСѓС‚РєСѓ
        if text_width > self.width():
            self._start_scrolling()
        else:
            self._scroll_position = 0
            super().setText(self._full_text)
    
    def _start_scrolling(self):
        """Р—Р°РїСѓСЃРє РїСЂРѕРєСЂСѓС‚РєРё"""
        self._scroll_position = 0
        self._is_paused = False
        self._scroll_timer.start(self._scroll_delay)
    
    def _scroll_text(self):
        """РћР±СЂР°Р±РѕС‚РєР° С€Р°РіР° РїСЂРѕРєСЂСѓС‚РєРё"""
        font_metrics = self.fontMetrics()
        text_width = font_metrics.width(self._full_text)
        
        # Р•СЃР»Рё РґРѕСЃС‚РёРіР»Рё РєРѕРЅС†Р°, РґРµР»Р°РµРј РїР°СѓР·Сѓ
        if self._scroll_position > text_width + 50:
            self._scroll_timer.stop()
            self._is_paused = True
            self._pause_timer.start(self._pause_delay)
            return
        
        # РћР±СЂРµР·Р°РµРј С‚РµРєСЃС‚ РґР»СЏ РѕС‚РѕР±СЂР°Р¶РµРЅРёСЏ
        visible_text = self._full_text
        if self._scroll_position > 0:
            # РЎРѕР·РґР°РµРј С‚РµРєСЃС‚ СЃ РѕС‚СЃС‚СѓРїРѕРј СЃР»РµРІР°
            indent = " " * 20  # РћС‚СЃС‚СѓРї РїРµСЂРµРґ РїРѕРІС‚РѕСЂРѕРј
            scroll_text = indent + self._full_text
            visible_text = scroll_text[self._scroll_position // 10:] if self._scroll_position > 0 else scroll_text
        
        super().setText(visible_text)
        self._scroll_position += self._scroll_step
    
    def _resume_scrolling(self):
        """Р’РѕР·РѕР±РЅРѕРІР»РµРЅРёРµ РїСЂРѕРєСЂСѓС‚РєРё РїРѕСЃР»Рµ РїР°СѓР·С‹"""
        self._scroll_position = 0
        self._is_paused = False
        self._scroll_timer.start(self._scroll_delay)
    
    def resizeEvent(self, event):
        """РћР±СЂР°Р±РѕС‚РєР° РёР·РјРµРЅРµРЅРёСЏ СЂР°Р·РјРµСЂР°"""
        super().resizeEvent(event)
        self._check_if_needs_scrolling()


# =============================================================================
# GRADIENT TEXT DELEGATE FOR LIST WIDGET
# =============================================================================

class GradientTextDelegate(QStyledItemDelegate):
    """Р”РµР»РµРіР°С‚ РґР»СЏ РѕС‚СЂРёСЃРѕРІРєРё С‚РµРєСЃС‚Р° СЃ РіСЂР°РґРёРµРЅС‚РѕРј РІ QListWidget"""
    
    def __init__(self, parent=None, gradient_start="#ff0000", gradient_middle="#00ff00", gradient_end="#0000ff"):
        super().__init__(parent)
        self._gradient_start = self._validate_color(gradient_start, "#ff0000")
        self._gradient_middle = self._validate_color(gradient_middle, "#00ff00")
        self._gradient_end = self._validate_color(gradient_end, "#0000ff")
    
    def _validate_color(self, color_value, default_color):
        """Validate color value and return QColor"""
        if isinstance(color_value, str) and color_value.startswith('#') and len(color_value) in [4, 7]:
            return QColor(color_value)
        return QColor(default_color)
    
    def set_gradient_colors(self, start_color, middle_color, end_color):
        """РЈСЃС‚Р°РЅРѕРІРєР° С†РІРµС‚РѕРІ РіСЂР°РґРёРµРЅС‚Р°"""
        # Validate and convert colors to QColor
        self._gradient_start = self._validate_color(start_color, "#ff0000")
        self._gradient_middle = self._validate_color(middle_color, "#00ff00")
        self._gradient_end = self._validate_color(end_color, "#0000ff")
    
    def _validate_color(self, color_value, default_color):
        """Validate color value and return QColor"""
        if isinstance(color_value, str) and color_value.startswith('#') and len(color_value) in [4, 7]:
            return QColor(color_value)
        return QColor(default_color)
    
    def paint(self, painter, option, index):
        """РћС‚СЂРёСЃРѕРІРєР° СЌР»РµРјРµРЅС‚Р° СЃ РіСЂР°РґРёРµРЅС‚РЅС‹Рј С‚РµРєСЃС‚РѕРј"""
        painter.save()
        
        # Р¤РѕРЅ СЌР»РµРјРµРЅС‚Р°
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor("#0a84ff"))
        elif option.state & QStyle.State_MouseOver:
            painter.fillRect(option.rect, QColor("#2c2c2e") if option.widget and
                           option.widget.palette().color(QPalette.Window).lightness() < 128
                           else QColor("#e8e8ed"))
        else:
            painter.fillRect(option.rect, option.palette.color(QPalette.Base))
        
        # РўРµРєСЃС‚ СЃ РіСЂР°РґРёРµРЅС‚РѕРј
        text = index.data(Qt.DisplayRole)
        if text:
            # РЎРѕР·РґР°РµРј РіСЂР°РґРёРµРЅС‚
            gradient = QLinearGradient(
                option.rect.left(), 0,
                option.rect.right(), 0
            )
            gradient.setColorAt(0, self._gradient_start)
            gradient.setColorAt(0.5, self._gradient_middle)
            gradient.setColorAt(1, self._gradient_end)
            
            # РќР°СЃС‚СЂР°РёРІР°РµРј С€СЂРёС„С‚
            font = option.font
            painter.setFont(font)
            
            # РћС‚СЂРёСЃРѕРІС‹РІР°РµРј С‚РµРєСЃС‚ СЃ РіСЂР°РґРёРµРЅС‚РѕРј
            painter.setPen(QPen(QBrush(gradient), 1))
            text_rect = option.rect.adjusted(18, 0, -18, 0)  # РћС‚СЃС‚СѓРїС‹ РєР°Рє РІ СЃС‚РёР»Рµ
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
        
        painter.restore()


# =============================================================================
# OSCILLOGRAM WIDGET
# =============================================================================

class OscillogramWidget(QWidget):
    """Р’РёРґР¶РµС‚ РґР»СЏ РѕС‚РѕР±СЂР°Р¶РµРЅРёСЏ РѕСЃС†РёР»РѕРіСЂР°РјРјС‹ Р°СѓРґРёРѕ РїРѕС‚РѕРєР°"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._bars = []
        self._target_bars = []
        self._is_playing = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_animation)
        self._bar_count = 32
        self._bar_width = 3
        self._bar_spacing = 2
        self._init_bars()
        
    def _init_bars(self):
        """РРЅРёС†РёР°Р»РёР·Р°С†РёСЏ РІС‹СЃРѕС‚С‹ СЃС‚РѕР»Р±С†РѕРІ"""
        import random
        self._bars = [random.uniform(0.1, 0.3) for _ in range(self._bar_count)]
        self._target_bars = [random.uniform(0.1, 0.3) for _ in range(self._bar_count)]
        
    def set_playing(self, playing: bool):
        """РЈСЃС‚Р°РЅРѕРІРєР° СЃРѕСЃС‚РѕСЏРЅРёСЏ РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёСЏ"""
        self._is_playing = playing
        if playing:
            if not self._timer.isActive():
                self._timer.start(60)  # ~60 FPS
        else:
            if self._timer.isActive():
                self._timer.stop()
            self._bars = [0.1] * self._bar_count
            self.update()
            
    def _update_animation(self):
        """РћР±РЅРѕРІР»РµРЅРёРµ Р°РЅРёРјР°С†РёРё РѕСЃС†РёР»РѕРіСЂР°РјРјС‹"""
        import random
        for i in range(self._bar_count):
            # РџР»Р°РІРЅРѕРµ РґРІРёР¶РµРЅРёРµ Рє С†РµР»РµРІРѕРјСѓ Р·РЅР°С‡РµРЅРёСЋ
            diff = self._target_bars[i] - self._bars[i]
            self._bars[i] += diff * 0.2
            
            # Р•СЃР»Рё Р±Р»РёР·РєРѕ Рє С†РµР»Рё, РіРµРЅРµСЂРёСЂСѓРµРј РЅРѕРІСѓСЋ С†РµР»СЊ
            if abs(diff) < 0.05:
                self._target_bars[i] = random.uniform(0.15, 1.0)
                
        self.update()
        
    def paintEvent(self, event):
        """РћС‚СЂРёСЃРѕРІРєР° РѕСЃС†РёР»РѕРіСЂР°РјРјС‹"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        if not self._is_playing:
            painter.setPen(QPen(QColor(142, 142, 147, 80), self._bar_width))
            painter.setBrush(Qt.NoBrush)
            # Р РёСЃСѓРµРј РїР»РѕСЃРєСѓСЋ Р»РёРЅРёСЋ РєРѕРіРґР° РЅРµ РёРіСЂР°РµС‚
            y = self.height() / 2
            painter.drawLine(0, int(y), self.width(), int(y))
            return
            
        # РћРїСЂРµРґРµР»СЏРµРј Р±Р°Р·РѕРІС‹Р№ С†РІРµС‚ РІ Р·Р°РІРёСЃРёРјРѕСЃС‚Рё РѕС‚ С‚РµРјС‹
        is_dark = self.palette().color(QPalette.Window).lightness() < 128
        
        total_width = self._bar_count * (self._bar_width + self._bar_spacing) - self._bar_spacing
        start_x = (self.width() - total_width) / 2
        
        for i, height_ratio in enumerate(self._bars):
            x = start_x + i * (self._bar_width + self._bar_spacing)
            bar_height = max(4, height_ratio * self.height() * 0.8)
            y = (self.height() - bar_height) / 2
            
            # РЎРѕР·РґР°РµРј СЂР°Р·РЅС‹Рµ С†РІРµС‚Р° РґР»СЏ РєР°Р¶РґРѕРіРѕ СЃС‚РѕР»Р±С†Р° (РіСЂР°РґРёРµРЅС‚ СЂР°РґСѓРіРё)
            import colorsys
            hue = int(360 * i / self._bar_count)
            r, g, b = colorsys.hsv_to_rgb(hue / 360.0, 0.8, 1.0 if is_dark else 0.8)
            bar_color = QColor(int(r * 255), int(g * 255), int(b * 255))
            
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(bar_color))
            
            # РЎРєСЂСѓРіР»РµРЅРЅС‹Рµ СЃС‚РѕР»Р±С†С‹
            painter.drawRoundedRect(
                int(x), int(y),
                self._bar_width, int(bar_height),
                self._bar_width // 2, self._bar_width // 2
            )
            
    def sizeHint(self):
        return QSize(300, 60)

# =============================================================================
# APPLE MUSIC STYLE ICON PAINTER
# =============================================================================

class AppleMusicIconPainter:
    """Р РёСЃСѓРµС‚ РёРєРѕРЅРєРё СѓРїСЂР°РІР»РµРЅРёСЏ РІ СЃС‚РёР»Рµ Apple Music (SF Symbols style)"""

    ICON_COLORS = {
        'dark': {
            'primary': QColor(255, 255, 255),
            'secondary': QColor(142, 142, 147),
            'play_bg': QColor(255, 255, 255),
            'play_fg': QColor(28, 28, 30),
        },
        'light': {
            'primary': QColor(29, 29, 31),
            'secondary': QColor(142, 142, 147),
            'play_bg': QColor(29, 29, 31),
            'play_fg': QColor(255, 255, 255),
        }
    }

    @classmethod
    def _get_colors(cls, theme: str):
        return cls.ICON_COLORS.get(theme, cls.ICON_COLORS['dark'])

    @classmethod
    def play_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """РўСЂРµСѓРіРѕР»СЊРЅРёРє Play РІ СЃС‚РёР»Рµ Apple Music (РЅР° РєСЂСѓРіР»РѕРј С„РѕРЅРµ)"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        # РљСЂСѓРіР»С‹Р№ С„РѕРЅ
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['play_bg']))
        painter.drawEllipse(1, 1, size - 2, size - 2)

        # РўСЂРµСѓРіРѕР»СЊРЅРёРє Play (SF Symbols style)
        path = QPainterPath()
        cx, cy = size / 2, size / 2
        tri_size = size * 0.32
        offset_x = size * 0.04  # РћРїС‚РёС‡РµСЃРєРѕРµ РІС‹СЂР°РІРЅРёРІР°РЅРёРµ РІРїСЂР°РІРѕ
        path.moveTo(cx - tri_size * 0.45 + offset_x, cy - tri_size * 0.55)
        path.lineTo(cx - tri_size * 0.45 + offset_x, cy + tri_size * 0.55)
        path.lineTo(cx + tri_size * 0.65 + offset_x, cy)
        path.closeSubpath()

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['play_fg']))
        painter.drawPath(path)
        painter.end()
        return pixmap

    @classmethod
    def pause_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """Р”РІРµ РІРµСЂС‚РёРєР°Р»СЊРЅС‹Рµ РїРѕР»РѕСЃРєРё Pause РІ СЃС‚РёР»Рµ Apple Music"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['primary']))

        bar_w = size * 0.22
        bar_h = size * 0.48
        gap = size * 0.18
        cx = size / 2

        # РЎРєСЂСѓРіР»С‘РЅРЅС‹Рµ РїСЂСЏРјРѕСѓРіРѕР»СЊРЅРёРєРё РєР°Рє РІ Apple Music
        path1 = QPainterPath()
        path1.addRoundedRect(
            cx - gap / 2 - bar_w, (size - bar_h) / 2,
            bar_w, bar_h, bar_w * 0.4, bar_w * 0.4
        )
        painter.drawPath(path1)

        path2 = QPainterPath()
        path2.addRoundedRect(
            cx + gap / 2, (size - bar_h) / 2,
            bar_w, bar_h, bar_w * 0.4, bar_w * 0.4
        )
        painter.drawPath(path2)
        painter.end()
        return pixmap

    @classmethod
    def stop_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """РљРІР°РґСЂР°С‚ Stop РІ СЃС‚РёР»Рµ Apple Music"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['primary']))

        sq_size = size * 0.42
        path = QPainterPath()
        path.addRoundedRect(
            (size - sq_size) / 2, (size - sq_size) / 2,
            sq_size, sq_size, sq_size * 0.2, sq_size * 0.2
        )
        painter.drawPath(path)
        painter.end()
        return pixmap

    @classmethod
    def skip_back_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """Р”РІР° С‚СЂРµСѓРіРѕР»СЊРЅРёРєР° РЅР°Р·Р°Рґ + РІРµСЂС‚РёРєР°Р»СЊРЅР°СЏ РїРѕР»РѕСЃРєР° (Apple Music style)"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['primary']))

        cx, cy = size / 2, size / 2
        tri_h = size * 0.28
        tri_w = size * 0.20
        gap = size * 0.06

        # Р’РµСЂС‚РёРєР°Р»СЊРЅР°СЏ РїРѕР»РѕСЃРєР° СЃР»РµРІР°
        bar_w = size * 0.08
        bar_path = QPainterPath()
        bar_path.addRoundedRect(
            cx - tri_w * 1.5 - gap - bar_w, (size - tri_h * 1.6) / 2,
            bar_w, tri_h * 1.6, bar_w * 0.3, bar_w * 0.3
        )
        painter.drawPath(bar_path)

        # РџРµСЂРІС‹Р№ С‚СЂРµСѓРіРѕР»СЊРЅРёРє (Р»РµРІС‹Р№)
        path1 = QPainterPath()
        path1.moveTo(cx - gap * 0.3, cy - tri_h * 0.55)
        path1.lineTo(cx - gap * 0.3, cy + tri_h * 0.55)
        path1.lineTo(cx - tri_w - gap * 0.3, cy)
        path1.closeSubpath()
        painter.drawPath(path1)

        # Р’С‚РѕСЂРѕР№ С‚СЂРµСѓРіРѕР»СЊРЅРёРє (РїСЂР°РІС‹Р№)
        path2 = QPainterPath()
        path2.moveTo(cx + tri_w + gap * 0.3, cy - tri_h * 0.55)
        path2.lineTo(cx + tri_w + gap * 0.3, cy + tri_h * 0.55)
        path2.lineTo(cx + gap * 0.3, cy)
        path2.closeSubpath()
        painter.drawPath(path2)

        painter.end()
        return pixmap

    @classmethod
    def skip_forward_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """Р”РІР° С‚СЂРµСѓРіРѕР»СЊРЅРёРєР° РІРїРµСЂС‘Рґ + РІРµСЂС‚РёРєР°Р»СЊРЅР°СЏ РїРѕР»РѕСЃРєР° (Apple Music style)"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['primary']))

        cx, cy = size / 2, size / 2
        tri_h = size * 0.28
        tri_w = size * 0.20
        gap = size * 0.06

        # РџРµСЂРІС‹Р№ С‚СЂРµСѓРіРѕР»СЊРЅРёРє (Р»РµРІС‹Р№)
        path1 = QPainterPath()
        path1.moveTo(cx - tri_w - gap * 0.3, cy - tri_h * 0.55)
        path1.lineTo(cx - tri_w - gap * 0.3, cy + tri_h * 0.55)
        path1.lineTo(cx - gap * 0.3, cy)
        path1.closeSubpath()
        painter.drawPath(path1)

        # Р’С‚РѕСЂРѕР№ С‚СЂРµСѓРіРѕР»СЊРЅРёРє (РїСЂР°РІС‹Р№)
        path2 = QPainterPath()
        path2.moveTo(cx + gap * 0.3, cy - tri_h * 0.55)
        path2.lineTo(cx + gap * 0.3, cy + tri_h * 0.55)
        path2.lineTo(cx + tri_w + gap * 0.3, cy)
        path2.closeSubpath()
        painter.drawPath(path2)

        # Р’РµСЂС‚РёРєР°Р»СЊРЅР°СЏ РїРѕР»РѕСЃРєР° СЃРїСЂР°РІР°
        bar_w = size * 0.08
        bar_path = QPainterPath()
        bar_path.addRoundedRect(
            cx + tri_w * 1.5 + gap - bar_w * 0.5, (size - tri_h * 1.6) / 2,
            bar_w, tri_h * 1.6, bar_w * 0.3, bar_w * 0.3
        )
        painter.drawPath(bar_path)

        painter.end()
        return pixmap

    @classmethod
    def settings_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """Gear/Settings icon in Apple Music style"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['primary']))

        # Draw a simple gear icon
        cx, cy = int(size / 2), int(size / 2)
        outer_r = int(size * 0.38)
        inner_r = int(size * 0.28)
        
        # Outer circle (gear body)
        painter.drawEllipse(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2)
        
        # Inner circle (cutout)
        painter.setBrush(QBrush(QColor(0, 0, 0, 0)))
        painter.setPen(QPen(colors['primary'], int(size * 0.08)))
        painter.drawEllipse(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2)

        painter.end()
        return pixmap

    @classmethod
    def theme_icon(cls, size: int, theme: str = 'dark') -> QPixmap:
        """Sun/Moon icon for theme toggle in Apple Music style"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['primary']))

        cx, cy = int(size / 2), int(size / 2)
        
        if theme == 'dark':
            # Sun icon for switching to light theme
            sun_r = int(size * 0.30)
            painter.drawEllipse(cx - sun_r, cy - sun_r, sun_r * 2, sun_r * 2)
            
            # Rays
            painter.setPen(QPen(colors['primary'], int(size * 0.06)))
            for i in range(8):
                angle = i * 45
                rad = math.radians(angle)
                x1 = int(cx + sun_r * 1.4 * math.cos(rad))
                y1 = int(cy + sun_r * 1.4 * math.sin(rad))
                x2 = int(cx + sun_r * 2.0 * math.cos(rad))
                y2 = int(cy + sun_r * 2.0 * math.sin(rad))
                painter.drawLine(x1, y1, x2, y2)
        else:
            # Moon icon for switching to dark theme
            moon_r = int(size * 0.32)
            painter.drawEllipse(cx - int(moon_r * 0.5), cy - moon_r, moon_r, moon_r)
            # Cutout to make crescent
            painter.setBrush(QBrush(QColor(245, 245, 247)))
            painter.drawEllipse(cx + int(moon_r * 0.1), cy - int(moon_r * 0.9), int(moon_r * 0.8), int(moon_r * 0.8))

        painter.end()
        return pixmap


# =============================================================================
# Р”РРђР›РћР“ РќРђРЎРўР РћР•Рљ
# =============================================================================

class SettingsDialog(QDialog):
    """Р”РёР°Р»РѕРі РЅР°СЃС‚СЂРѕРµРє СЂР°Р·РјРµСЂР° С€СЂРёС„С‚РѕРІ Рё РєРЅРѕРїРѕРє"""

    def __init__(self, font_sizes=None, current_button_size=36, current_opacity=85, pixel_font_family="Press Start 2P", gradient_start="#ffffff", gradient_middle="#808080", gradient_end="#000000", parent=None):
        super().__init__(parent)
        self.setWindowTitle("РќР°СЃС‚СЂРѕР№РєРё С€СЂРёС„С‚РѕРІ Рё РєРЅРѕРїРѕРє")
        self.setModal(True)
        self.setFixedSize(1000, 1400)
        self._pixel_font_family = pixel_font_family
        self._gradient_start = gradient_start
        self._gradient_middle = gradient_middle
        self._gradient_end = gradient_end

        if font_sizes is None:
            font_sizes = {
                'title': 22,
                'list_label': 14,
                'station_name': 15,
                'track_title': 12,
                'search_field': 14,
                'playlist_btn': 12,
                'status_label': 10,
                'stations_list': 14,
                'volume_label': 10
            }

        layout = QFormLayout(self)
        layout.setSpacing(30)
        layout.setContentsMargins(50, 50, 50, 50)

        # РЁСЂРёС„С‚ РґР»СЏ РјРµС‚РѕРє С„РѕСЂРјС‹
        label_font = QFont(self._pixel_font_family, 14)
        label_font.setPixelSize(14)

        # Р¤СѓРЅРєС†РёСЏ РґР»СЏ РЅР°СЃС‚СЂРѕР№РєРё СЃРїРёРЅР±РѕРєСЃРѕРІ
        def setup_spinbox(spinbox, value):
            spinbox.setFont(label_font)
            spinbox.setMinimumHeight(70)
            spinbox.setValue(value)
            spinbox.setSuffix(" px")
            return spinbox

        # Р—Р°РіРѕР»РѕРІРѕРє РѕРєРЅР°
        self._title_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('title', 22))
        self._title_spinbox.setRange(8, 32)
        layout.addRow("Р—Р°РіРѕР»РѕРІРѕРє РѕРєРЅР°:", self._title_spinbox)

        # РЎРїРёСЃРѕРє СЃС‚Р°РЅС†РёР№ (Р·Р°РіРѕР»РѕРІРѕРє)
        self._list_label_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('list_label', 14))
        self._list_label_spinbox.setRange(8, 24)
        layout.addRow("Р—Р°РіРѕР»РѕРІРѕРє СЃРїРёСЃРєР° СЃС‚Р°РЅС†РёР№:", self._list_label_spinbox)

        # РќР°Р·РІР°РЅРёРµ СЃС‚Р°РЅС†РёРё
        self._station_name_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('station_name', 15))
        self._station_name_spinbox.setRange(8, 24)
        layout.addRow("РќР°Р·РІР°РЅРёРµ СЃС‚Р°РЅС†РёРё:", self._station_name_spinbox)

        # РќР°Р·РІР°РЅРёРµ С‚СЂРµРєР°
        self._track_title_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('track_title', 12))
        self._track_title_spinbox.setRange(8, 24)
        layout.addRow("РќР°Р·РІР°РЅРёРµ С‚СЂРµРєР°:", self._track_title_spinbox)

        # РџРѕР»Рµ РїРѕРёСЃРєР°
        self._search_field_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('search_field', 14))
        self._search_field_spinbox.setRange(8, 24)
        layout.addRow("РџРѕР»Рµ РїРѕРёСЃРєР°:", self._search_field_spinbox)

        # РљРЅРѕРїРєР° Р·Р°РіСЂСѓР·РєРё РїР»РµР№Р»РёСЃС‚Р°
        self._playlist_btn_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('playlist_btn', 12))
        self._playlist_btn_spinbox.setRange(10, 24)
        layout.addRow("РљРЅРѕРїРєР° РїР»РµР№Р»РёСЃС‚Р°:", self._playlist_btn_spinbox)

        # РЎС‚Р°С‚СѓСЃРЅР°СЏ СЃС‚СЂРѕРєР°
        self._status_label_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('status_label', 10))
        self._status_label_spinbox.setRange(6, 20)
        layout.addRow("РЎС‚Р°С‚СѓСЃРЅР°СЏ СЃС‚СЂРѕРєР°:", self._status_label_spinbox)

        # РњРµС‚РєР° РіСЂРѕРјРєРѕСЃС‚Рё
        self._volume_label_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('volume_label', 10))
        self._volume_label_spinbox.setRange(6, 20)
        layout.addRow("РњРµС‚РєР° РіСЂРѕРјРєРѕСЃС‚Рё:", self._volume_label_spinbox)

        # РЎРїРёСЃРѕРє СЃС‚Р°РЅС†РёР№
        self._stations_list_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('stations_list', 14))
        self._stations_list_spinbox.setRange(8, 24)
        layout.addRow("РЎРїРёСЃРѕРє СЃС‚Р°РЅС†РёР№:", self._stations_list_spinbox)

        # РќР°СЃС‚СЂРѕР№РєР° СЂР°Р·РјРµСЂР° РєРЅРѕРїРѕРє
        self._button_spinbox = setup_spinbox(QSpinBox(), current_button_size)
        self._button_spinbox.setRange(24, 72)
        layout.addRow("Р Р°Р·РјРµСЂ РєРЅРѕРїРѕРє:", self._button_spinbox)

        # РќР°СЃС‚СЂРѕР№РєР° РїСЂРѕР·СЂР°С‡РЅРѕСЃС‚Рё РѕРєРЅР°
        self._opacity_slider = QSlider(Qt.Horizontal)
        self._opacity_slider.setRange(20, 100)
        self._opacity_slider.setValue(current_opacity)
        self._opacity_slider.setMinimumWidth(200)
        self._opacity_label = QLabel(f"{current_opacity}%")
        self._opacity_slider.valueChanged.connect(
            lambda v: self._opacity_label.setText(f"{v}%")
        )
        
        opacity_layout = QHBoxLayout()
        opacity_layout.addWidget(self._opacity_slider)
        opacity_layout.addWidget(self._opacity_label)
        layout.addRow("РџСЂРѕР·СЂР°С‡РЅРѕСЃС‚СЊ РѕРєРЅР°:", opacity_layout)

        # РќР°СЃС‚СЂРѕР№РєР° РіСЂР°РґРёРµРЅС‚Р° С‚РµРєСЃС‚Р°
        # Р¦РІРµС‚ РЅР°С‡Р°Р»Р° РіСЂР°РґРёРµРЅС‚Р°
        self._gradient_start_btn = QPushButton()
        self._gradient_start_btn.setFixedSize(100, 60)
        self._gradient_start_btn.setStyleSheet(f"background-color: {self._gradient_start}; border: 2px solid #ccc;")
        self._gradient_start_btn.clicked.connect(self._choose_gradient_start)
        layout.addRow("Р¦РІРµС‚ РЅР°С‡Р°Р»Р° РіСЂР°РґРёРµРЅС‚Р°:", self._gradient_start_btn)

        # Р¦РІРµС‚ РєРѕРЅС†Р° РіСЂР°РґРёРµРЅС‚Р°
        self._gradient_end_btn = QPushButton()
        self._gradient_end_btn.setFixedSize(100, 60)
        self._gradient_end_btn.setStyleSheet(f"background-color: {self._gradient_end}; border: 2px solid #ccc;")
        self._gradient_end_btn.clicked.connect(self._choose_gradient_end)
        layout.addRow("Р¦РІРµС‚ РєРѕРЅС†Р° РіСЂР°РґРёРµРЅС‚Р°:", self._gradient_end_btn)
        
        # Р¦РІРµС‚ СЃРµСЂРµРґРёРЅС‹ РіСЂР°РґРёРµРЅС‚Р°
        self._gradient_middle_btn = QPushButton()
        self._gradient_middle_btn.setFixedSize(100, 60)
        self._gradient_middle_btn.setStyleSheet(f"background-color: {self._gradient_middle}; border: 2px solid #ccc;")
        self._gradient_middle_btn.clicked.connect(self._choose_gradient_middle)
        layout.addRow("Р¦РІРµС‚ СЃРµСЂРµРґРёРЅС‹ РіСЂР°РґРёРµРЅС‚Р°:", self._gradient_middle_btn)

        # РљРЅРѕРїРєРё OK/РћС‚РјРµРЅР°
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        button_box.setFont(label_font)
        button_box.button(QDialogButtonBox.Ok).setMinimumHeight(90)
        button_box.button(QDialogButtonBox.Cancel).setMinimumHeight(90)
        button_box.button(QDialogButtonBox.Ok).setMinimumWidth(200)
        button_box.button(QDialogButtonBox.Cancel).setMinimumWidth(200)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addRow(button_box)

        # РџСЂРёРјРµРЅСЏРµРј СЃС‚РёР»Рё Рє РґРёР°Р»РѕРіСѓ РґР»СЏ С€СЂРёС„С‚РѕРІ РјРµС‚РѕРє
        self.setStyleSheet("""
            QDialog {
                font-size: 20px;
            }
            QLabel {
                font-size: 20px;
                padding: 10px;
            }
            QSpinBox {
                font-size: 20px;
                padding: 10px;
                min-height: 70px;
                min-width: 200px;
            }
            QPushButton {
                font-size: 20px;
                padding: 16px;
                min-height: 80px;
            }
        """)

    def get_values(self):
        """Р’РѕР·РІСЂР°С‰Р°РµС‚ РІС‹Р±СЂР°РЅРЅС‹Рµ Р·РЅР°С‡РµРЅРёСЏ (СЃР»РѕРІР°СЂСЊ СЂР°Р·РјРµСЂРѕРІ С€СЂРёС„С‚РѕРІ, СЂР°Р·РјРµСЂ РєРЅРѕРїРѕРє, РїСЂРѕР·СЂР°С‡РЅРѕСЃС‚СЊ, С†РІРµС‚Р° РіСЂР°РґРёРµРЅС‚Р°)"""
        font_sizes = {
            'title': self._title_spinbox.value(),
            'list_label': self._list_label_spinbox.value(),
            'station_name': self._station_name_spinbox.value(),
            'track_title': self._track_title_spinbox.value(),
            'search_field': self._search_field_spinbox.value(),
            'playlist_btn': self._playlist_btn_spinbox.value(),
            'status_label': self._status_label_spinbox.value(),
            'stations_list': self._stations_list_spinbox.value(),
            'volume_label': self._volume_label_spinbox.value()
        }
        return font_sizes, self._button_spinbox.value(), self._opacity_slider.value(), self._gradient_start, self._gradient_middle, self._gradient_end

    def _choose_gradient_start(self):
        """Р’С‹Р±РѕСЂ С†РІРµС‚Р° РЅР°С‡Р°Р»Р° РіСЂР°РґРёРµРЅС‚Р°"""
        # Ensure we have a valid color string
        start_color = self._gradient_start if isinstance(self._gradient_start, str) else "#ffffff"
        color = QColorDialog.getColor(QColor(start_color), self, "Р’С‹Р±РµСЂРёС‚Рµ С†РІРµС‚ РЅР°С‡Р°Р»Р° РіСЂР°РґРёРµРЅС‚Р°")
        if color.isValid():
            self._gradient_start = color.name()
            self._gradient_start_btn.setStyleSheet(f"background-color: {self._gradient_start}; border: 2px solid #ccc;")

    def _choose_gradient_end(self):
        """Р’С‹Р±РѕСЂ С†РІРµС‚Р° РєРѕРЅС†Р° РіСЂР°РґРёРµРЅС‚Р°"""
        # Ensure we have a valid color string
        end_color = self._gradient_end if isinstance(self._gradient_end, str) else "#000000"
        color = QColorDialog.getColor(QColor(end_color), self, "Р’С‹Р±РµСЂРёС‚Рµ С†РІРµС‚ РєРѕРЅС†Р° РіСЂР°РґРёРµРЅС‚Р°")
        if color.isValid():
            self._gradient_end = color.name()
            self._gradient_end_btn.setStyleSheet(f"background-color: {self._gradient_end}; border: 2px solid #ccc;")
    
    def _choose_gradient_middle(self):
        """Р’С‹Р±РѕСЂ С†РІРµС‚Р° СЃРµСЂРµРґРёРЅС‹ РіСЂР°РґРёРµРЅС‚Р°"""
        # Ensure we have a valid color string
        middle_color = self._gradient_middle if isinstance(self._gradient_middle, str) else "#808080"
        color = QColorDialog.getColor(QColor(middle_color), self, "Р’С‹Р±РµСЂРёС‚Рµ С†РІРµС‚ СЃРµСЂРµРґРёРЅС‹ РіСЂР°РґРёРµРЅС‚Р°")
        if color.isValid():
            self._gradient_middle = color.name()
            self._gradient_middle_btn.setStyleSheet(f"background-color: {self._gradient_middle}; border: 2px solid #ccc;")


# =============================================================================
# РЎРўРР›Р APPLE MUSIC (DARK / LIGHT)
# =============================================================================

APPLE_MUSIC_DARK_STYLE = """
/* ===== Apple Music Dark Theme ===== */
QMainWindow, QWidget {
    background-color: #1c1c1e;
    color: #ffffff;
    font-family: -apple-system, 'SF Pro Display', 'Helvetica Neue', 'Segoe UI', Arial, sans-serif;
}

QListWidget {
    background-color: #1c1c1e;
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 8px;
    outline: none;
    font-size: 14px;
}

QListWidget::item {
    padding: 14px 18px;
    border-radius: 8px;
    margin: 2px 4px;
}

QListWidget::item:hover {
    background-color: #2c2c2e;
}

QListWidget::item:selected {
    background-color: #0a84ff;
    color: #ffffff;
}

QPushButton {
    background-color: transparent;
    border: none;
    padding: 6px;
    min-width: 36px;
    min-height: 36px;
    font-size: 12px;
}

QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.08);
    border-radius: 18px;
}

QPushButton:pressed {
    background-color: rgba(255, 255, 255, 0.12);
    border-radius: 18px;
}

QSlider::groove:horizontal {
    height: 4px;
    background-color: #3a3a3c;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background-color: #ffffff;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QSlider::handle:horizontal:hover {
    background-color: #0a84ff;
    width: 18px;
    height: 18px;
    margin: -7px 0;
    border-radius: 9px;
}

QSlider::sub-page:horizontal {
    background-color: #ffffff;
    border-radius: 2px;
}

QLabel {
    color: #ffffff;
    background-color: transparent;
}

QFrame#trackInfoFrame {
    background-color: #2c2c2e;
    border-radius: 12px;
    padding: 16px;
}

QFrame#controlsFrame {
    background-color: transparent;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background-color: #1c1c1e;
    width: 6px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #3a3a3c;
    border-radius: 3px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #48484a;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
"""

APPLE_MUSIC_LIGHT_STYLE = """
/* ===== Apple Music Light Theme ===== */
QMainWindow, QWidget {
    background-color: #f5f5f7;
    color: #1d1d1f;
    font-family: -apple-system, 'SF Pro Display', 'Helvetica Neue', 'Segoe UI', Arial, sans-serif;
}

QListWidget {
    background-color: #f5f5f7;
    color: #1d1d1f;
    border: none;
    border-radius: 10px;
    padding: 8px;
    outline: none;
    font-size: 14px;
}

QListWidget::item {
    padding: 14px 18px;
    border-radius: 8px;
    margin: 2px 4px;
}

QListWidget::item:hover {
    background-color: #e8e8ed;
}

QListWidget::item:selected {
    background-color: #0a84ff;
    color: #ffffff;
}

QPushButton {
    background-color: transparent;
    border: none;
    padding: 6px;
    min-width: 36px;
    min-height: 36px;
    font-size: 12px;
}

QPushButton:hover {
    background-color: rgba(0, 0, 0, 0.06);
    border-radius: 18px;
}

QPushButton:pressed {
    background-color: rgba(0, 0, 0, 0.1);
    border-radius: 18px;
}

QSlider::groove:horizontal {
    height: 4px;
    background-color: #d1d1d6;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background-color: #1d1d1f;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QSlider::handle:horizontal:hover {
    background-color: #0a84ff;
    width: 18px;
    height: 18px;
    margin: -7px 0;
    border-radius: 9px;
}

QSlider::sub-page:horizontal {
    background-color: #1d1d1f;
    border-radius: 2px;
}

QLabel {
    color: #1d1d1f;
    background-color: transparent;
}

QFrame#trackInfoFrame {
    background-color: #ffffff;
    border-radius: 12px;
    padding: 16px;
}

QFrame#controlsFrame {
    background-color: transparent;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background-color: #f5f5f7;
    width: 6px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #c7c7cc;
    border-radius: 3px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #a8a8ad;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
"""


# =============================================================================
# РћРЎРќРћР’РќРћР• РћРљРќРћ Р РђР”РРћ-РџР›Р•Р•Р Рђ
# =============================================================================

class RadioPlayer(QMainWindow):
    """Р“Р»Р°РІРЅРѕРµ РѕРєРЅРѕ СЂР°РґРёРѕ-РїР»РµРµСЂР° РІ СЃС‚РёР»Рµ Apple Music"""

    def __init__(self):
        super().__init__()
        self._dark_theme = True
        # Individual font sizes for each UI element

        # Загрузка шрифта в стиле macOS с поддержкой кириллицы
        available_families = QFontDatabase().families()
        
        # macOS-style font stack с поддержкой кириллицы
        preferred_fonts = [
            "Segoe UI",           # Windows системный шрифт (похож на San Francisco)
            "Helvetica Neue",     # Классический macOS шрифт
            "Arial",              # Универсальный с кириллицей
            "Verdana",            # Читаемый шрифт с кириллицей
            "Tahoma",             # Четкий шрифт с кириллицей
        ]
        
        self._pixel_font_family = None
        for preferred in preferred_fonts:
            for family in available_families:
                if preferred.lower() in family.lower():
                    self._pixel_font_family = family
                    print(f"Using font: {self._pixel_font_family}")
                    break
            if self._pixel_font_family:
                break
        
        if not self._pixel_font_family:
            self._pixel_font_family = "Arial"
            print("Using fallback font: Arial")
        
        # РћРїСЂРµРґРµР»СЏРµРј РјР°СЃС€С‚Р°Р±РёСЂРѕРІР°РЅРёРµ РЅР° РѕСЃРЅРѕРІРµ СЂР°Р·СЂРµС€РµРЅРёСЏ СЌРєСЂР°РЅР°
        self._scale_factor = self._get_screen_scale_factor()
        print(f"Screen scale factor: {self._scale_factor}")
        
        # Р‘Р°Р·РѕРІС‹Рµ СЂР°Р·РјРµСЂС‹ С€СЂРёС„С‚РѕРІ (РґР»СЏ Full HD)
        base_font_sizes = {
            'title': 14,
            'list_label': 12,
            'station_name': 12,
            'track_title': 12,
            'search_field': 12,
            'playlist_btn': 12,
            'status_label': 10,
            'stations_list': 16,
            'volume_label': 10
        }
        # РџСЂРёРјРµРЅСЏРµРј РјР°СЃС€С‚Р°Р±РёСЂРѕРІР°РЅРёРµ
        self._font_sizes = {k: int(v * self._scale_factor) for k, v in base_font_sizes.items()}
        self._button_size = int(100 * self._scale_factor)
        print(f"Scaled font sizes: {self._font_sizes}, button size: {self._button_size}")
        self._player = VLCPlayer()
        self._parser = M3UParser()
        self._stations: list[RadioStation] = []
        self._current_station: Optional[RadioStation] = None
        self._settings = QSettings("RadioPlayer", "AppleMusicRadio")
        
        # РРЅРёС†РёР°Р»РёР·Р°С†РёСЏ С†РІРµС‚РѕРІ РіСЂР°РґРёРµРЅС‚Р°
        self._gradient_start = "#ffffff"
        self._gradient_middle = "#808080"
        self._gradient_end = "#000000"
        
        # РЎРѕСЃС‚РѕСЏРЅРёРµ Р·РІСѓРєР°
        self._is_muted = False
        self._saved_volume = 70

        self._init_ui()
        self._connect_signals()
        self._load_settings()
        self._apply_ui_settings()
        self._load_playlist()
        self._apply_theme()
        # Apply opacity AFTER theme to ensure it sticks
        opacity = self._settings.value("window_opacity", 85, type=int)
        self.setWindowOpacity(opacity / 100.0)
        
        # РЎРѕР·РґР°РµРј РёРєРѕРЅРєСѓ РїСЂРёР»РѕР¶РµРЅРёСЏ
        self._create_application_icon()
        
        # РќР°СЃС‚СЂРѕР№РєР° СЃРёСЃС‚РµРјРЅРѕРіРѕ С‚СЂРµСЏ
        self._setup_tray()


    def _get_pixel_font(self, size=12):
        """Р’РѕР·РІСЂР°С‰Р°РµС‚ РїРёРєСЃРµР»СЊРЅС‹Р№ С€СЂРёС„С‚ Р·Р°РґР°РЅРЅРѕРіРѕ СЂР°Р·РјРµСЂР°"""
        font = QFont(self._pixel_font_family, size)
        font.setPixelSize(size)
        return font

    def _get_screen_scale_factor(self):
        """РћРїСЂРµРґРµР»СЏРµС‚ РєРѕСЌС„С„РёС†РёРµРЅС‚ РјР°СЃС€С‚Р°Р±РёСЂРѕРІР°РЅРёСЏ РЅР° РѕСЃРЅРѕРІРµ СЂР°Р·СЂРµС€РµРЅРёСЏ СЌРєСЂР°РЅР°"""
        screen = QApplication.primaryScreen()
        if not screen:
            return 1.0
        geometry = screen.geometry()
        height = geometry.height()
        # 4K (2160p), 2K (1440p), Full HD (1080p)
        if height >= 2160:
            return 2.0
        elif height >= 1440:
            return 1.5
        else:
            return 1.0
        
    def _init_ui(self):
        """РРЅРёС†РёР°Р»РёР·Р°С†РёСЏ РїРѕР»СЊР·РѕРІР°С‚РµР»СЊСЃРєРѕРіРѕ РёРЅС‚РµСЂС„РµР№СЃР°"""
        self.setWindowTitle("Radio Player")
        
        # РњР°СЃС€С‚Р°Р±РёСЂСѓРµРј СЂР°Р·РјРµСЂС‹ РѕРєРЅР°
        min_width = int(480 * self._scale_factor)
        min_height = int(640 * self._scale_factor)
        self.setMinimumSize(min_width, min_height)
        self.resize(int(480 * self._scale_factor), int(720 * self._scale_factor))
        self.setWindowOpacity(0.85)
        
        # Р’РєР»СЋС‡Р°РµРј РїРѕРґРґРµСЂР¶РєСѓ drag & drop
        self.setAcceptDrops(True)

        # Р’РѕСЃСЃС‚Р°РЅР°РІР»РёРІР°РµРј РіРµРѕРјРµС‚СЂРёСЋ РѕРєРЅР°
        geometry = self._settings.value("window_geometry")
        if geometry:
            self.restoreGeometry(geometry)
        else:
            self.move(
                QApplication.primaryScreen().geometry().center() - self.rect().center()
            )

        # Р¦РµРЅС‚СЂР°Р»СЊРЅС‹Р№ РІРёРґР¶РµС‚
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # --- Р’РµСЂС…РЅСЏСЏ РїР°РЅРµР»СЊ: Р·Р°РіРѕР»РѕРІРѕРє + РєРЅРѕРїРєРё РЅР°СЃС‚СЂРѕРµРє Рё С‚РµРјС‹ ---
        top_bar = QWidget()
        top_bar_layout = QHBoxLayout(top_bar)
        top_bar_layout.setContentsMargins(0, 0, 0, 0)

        self._title_label = ScrollingLabel("Р Р°РґРёРѕ")
        title_font = self._get_pixel_font(16)
        title_font.setBold(True)
        self._title_label.setFont(title_font)
        top_bar_layout.addWidget(self._title_label)
        top_bar_layout.addStretch()

        # РљРЅРѕРїРєР° РЅР°СЃС‚СЂРѕРµРє
        self._settings_btn = QPushButton()
        self._settings_btn.setToolTip("РќР°СЃС‚СЂРѕР№РєРё")
        self._settings_btn.clicked.connect(self._open_settings)
        top_bar_layout.addWidget(self._settings_btn)

        # РљРЅРѕРїРєР° РїРµСЂРµРєР»СЋС‡РµРЅРёСЏ С‚РµРјС‹
        self._theme_btn = QPushButton()
        self._theme_btn.setToolTip("РџРµСЂРµРєР»СЋС‡РёС‚СЊ С‚РµРјСѓ")
        self._theme_btn.clicked.connect(self._toggle_theme)
        top_bar_layout.addWidget(self._theme_btn)

        main_layout.addWidget(top_bar)

        # --- РРЅС„РѕСЂРјР°С†РёСЏ Рѕ С‚РµРєСѓС‰РµРј С‚СЂРµРєРµ ---
        self._track_frame = QFrame()
        self._track_frame.setObjectName("trackInfoFrame")
        self._track_frame.setFixedHeight(100)
        track_layout = QVBoxLayout(self._track_frame)
        track_layout.setContentsMargins(16, 12, 16, 12)
        track_layout.setSpacing(4)

        # Р—Р°РјРµРЅСЏРµРј РЅР°Р·РІР°РЅРёРµ СЃС‚Р°РЅС†РёРё РЅР° РѕСЃС†РёР»РѕРіСЂР°РјРјСѓ
        self._oscillogram = OscillogramWidget()
        self._oscillogram.setMinimumHeight(60)
        self._oscillogram.setMaximumHeight(80)
        track_layout.addWidget(self._oscillogram)

        self._track_title_label = QLabel("РќР°Р¶РјРёС‚Рµ Play, С‡С‚РѕР±С‹ РЅР°С‡Р°С‚СЊ")
        track_font = self._get_pixel_font(10)
        # track_font.setPointSize(12)
        self._track_title_label.setFont(track_font)
        self._track_title_label.setStyleSheet("color: #8e8e93;")
        track_layout.addWidget(self._track_title_label)

        main_layout.addWidget(self._track_frame)

        # --- РџР°РЅРµР»СЊ СѓРїСЂР°РІР»РµРЅРёСЏ ---
        controls_frame = QFrame()
        controls_frame.setObjectName("controlsFrame")
        controls_layout = QHBoxLayout(controls_frame)
        controls_layout.setContentsMargins(0, 8, 0, 8)
        controls_layout.setAlignment(Qt.AlignCenter)
        controls_layout.setSpacing(8)

        self._prev_btn = QPushButton()
        self._prev_btn.setFixedSize(56, 56)
        self._prev_btn.setToolTip("РџСЂРµРґС‹РґСѓС‰Р°СЏ СЃС‚Р°РЅС†РёСЏ")
        self._prev_btn.clicked.connect(self._prev_station)
        controls_layout.addWidget(self._prev_btn)

        self._play_btn = QPushButton()
        self._play_btn.setFixedSize(72, 72)
        self._play_btn.setToolTip("Р’РѕСЃРїСЂРѕРёР·РІРµСЃС‚Рё / РџР°СѓР·Р°")
        self._play_btn.clicked.connect(self._toggle_play)
        controls_layout.addWidget(self._play_btn)

        self._next_btn = QPushButton()
        self._next_btn.setFixedSize(56, 56)
        self._next_btn.setToolTip("РЎР»РµРґСѓСЋС‰Р°СЏ СЃС‚Р°РЅС†РёСЏ")
        self._next_btn.clicked.connect(self._next_station)
        controls_layout.addWidget(self._next_btn)

        main_layout.addWidget(controls_frame)

        # --- РџРѕР»Р·СѓРЅРѕРє РіСЂРѕРјРєРѕСЃС‚Рё ---
        volume_layout = QHBoxLayout()
        volume_layout.setContentsMargins(0, 0, 0, 0)
        volume_layout.setSpacing(8)

        vol_icon = QLabel("рџ”Љ")
        vol_icon.setFixedWidth(20)
        volume_layout.addWidget(vol_icon)

        self._volume_slider = QSlider(Qt.Horizontal)
        self._volume_slider.setRange(0, 100)
        self._volume_slider.setValue(self._player.volume)
        self._volume_slider.setFixedHeight(20)
        self._volume_slider.valueChanged.connect(self._on_volume_changed)
        volume_layout.addWidget(self._volume_slider)

        self._volume_label = QLabel(f"{self._player.volume}%")
        self._volume_label.setFixedWidth(36)
        self._volume_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        volume_layout.addWidget(self._volume_label)

        main_layout.addLayout(volume_layout)

        # --- РЎРїРёСЃРѕРє СЃС‚Р°РЅС†РёР№ ---
        stations_header = QWidget()
        stations_header_layout = QHBoxLayout(stations_header)
        stations_header_layout.setContentsMargins(0, 0, 0, 0)

        # РџРѕР»Рµ РїРѕРёСЃРєР° (РїРµСЂРµРјРµС‰РµРЅРѕ РІР»РµРІРѕ)
        self._search_field = QLineEdit()
        self._search_field.setPlaceholderText("РџРѕРёСЃРє СЃС‚Р°РЅС†РёР№...")
        self._search_field.setMaximumWidth(200)
        self._search_field.textChanged.connect(self._filter_stations)
        stations_header_layout.addWidget(self._search_field)

        self._list_label = QLabel("РЎС‚Р°РЅС†РёРё")
        list_font = self._get_pixel_font(12)
        # list_font = self._get_pixel_font(12)
        # font.setPointSize(14)
        # list_font.setBold(True)
        self._list_label.setFont(list_font)
        stations_header_layout.addWidget(self._list_label)
        stations_header_layout.addStretch()

        self._load_playlist_btn = QPushButton("Р—Р°РіСЂСѓР·РёС‚СЊ РїР»РµР№Р»РёСЃС‚")
        self._load_playlist_btn.setToolTip("Р—Р°РіСЂСѓР·РёС‚СЊ M3U РїР»РµР№Р»РёСЃС‚ (РёР»Рё РїРµСЂРµС‚Р°С‰РёС‚Рµ С„Р°Р№Р» СЃСЋРґР°)")
        # РњР°СЃС€С‚Р°Р±РёСЂСѓРµРј СЂР°Р·РјРµСЂ РєРЅРѕРїРєРё
        btn_width = int(400 * self._scale_factor)
        btn_height = int(88 * self._scale_factor)
        self._load_playlist_btn.setMinimumSize(btn_width, btn_height)
        font = QFont()
        font = self._get_pixel_font(self._font_sizes['playlist_btn'])
        # font.setPointSize(14)
        self._load_playlist_btn.setFont(font)
        self._load_playlist_btn.clicked.connect(self._load_playlist_from_file)
        stations_header_layout.addWidget(self._load_playlist_btn)

        main_layout.addWidget(stations_header)

        self._stations_list = QListWidget()
        self._stations_list.setAlternatingRowColors(False)
        self._stations_list.setSpacing(2)
        # РЎРѕР·РґР°РµРј РґРµР»РµРіР°С‚ РґР»СЏ РіСЂР°РґРёРµРЅС‚РЅРѕРіРѕ С‚РµРєСЃС‚Р°
        self._gradient_delegate = GradientTextDelegate(self)
        self._stations_list.setItemDelegate(self._gradient_delegate)
        self._stations_list.itemDoubleClicked.connect(self._on_station_double_click)
        self._stations_list.currentRowChanged.connect(self._on_station_selected)
        main_layout.addWidget(self._stations_list, stretch=1)

        # РҐСЂР°РЅРёРј РІСЃРµ СЃС‚Р°РЅС†РёРё РґР»СЏ С„РёР»СЊС‚СЂР°С†РёРё
        self._all_stations: list[RadioStation] = []

        # --- РЎС‚Р°С‚СѓСЃ Р±Р°СЂ ---
        self._status_label = QLabel("Р“РѕС‚РѕРІ")
        status_font = self._get_pixel_font(self._font_sizes['status_label'])
        # status_font.setPointSize(10)
        self._status_label.setFont(status_font)
        self._status_label.setStyleSheet("color: #8e8e93; padding: 4px 0;")
        main_layout.addWidget(self._status_label)

    def _apply_theme(self):
        """РџСЂРёРјРµРЅРµРЅРёРµ С‚РµРєСѓС‰РµР№ С‚РµРјС‹"""
        if self._dark_theme:
            self.setStyleSheet(APPLE_MUSIC_DARK_STYLE)
            theme = 'dark'
        else:
            self.setStyleSheet(APPLE_MUSIC_LIGHT_STYLE)
            theme = 'light'

    
        # РЈСЃС‚Р°РЅР°РІР»РёРІР°РµРј С†РІРµС‚ Р·Р°РіРѕР»РѕРІРєР° РІ Р·Р°РІРёСЃРёРјРѕСЃС‚Рё РѕС‚ С‚РµРјС‹
        title_color = '#ffffff' if self._dark_theme else '#000000'
        self._title_label.setStyleSheet(f'color: {title_color};')
        # РћР±РЅРѕРІР»СЏРµРј РёРєРѕРЅРєРё СЃ СЂР°Р·РјРµСЂР°РјРё РїРѕРґ СѓРІРµР»РёС‡РµРЅРЅС‹Рµ РєРЅРѕРїРєРё
        button_size = self._button_size
        large_size = int(button_size * 2)
        medium_size = int(button_size * 1.5)
        
        self._play_btn.setIcon(QIcon(AppleMusicIconPainter.play_icon(large_size, theme)))
        self._settings_btn.setIcon(QIcon(AppleMusicIconPainter.settings_icon(large_size, theme)))
        self._theme_btn.setIcon(QIcon(AppleMusicIconPainter.theme_icon(large_size, theme)))
        self._prev_btn.setIcon(QIcon(AppleMusicIconPainter.skip_back_icon(medium_size, theme)))
        self._next_btn.setIcon(QIcon(AppleMusicIconPainter.skip_forward_icon(medium_size, theme)))
        
        # РњР°СЃС€С‚Р°Р±РёСЂСѓРµРј СЂР°Р·РјРµСЂС‹ РєРЅРѕРїРѕРє СѓРїСЂР°РІР»РµРЅРёСЏ
        control_button_size = int(self._button_size * 0.8)
        for btn in [self._prev_btn, self._play_btn, self._next_btn, self._settings_btn, self._theme_btn]:
            btn.setMinimumSize(control_button_size, control_button_size)
            btn.setMaximumSize(control_button_size, control_button_size)
        
        # РџСЂРёРјРµРЅСЏРµРј РіСЂР°РґРёРµРЅС‚ С‚РµРєСЃС‚Р° РїРѕСЃР»Рµ РїСЂРёРјРµРЅРµРЅРёСЏ С‚РµРјС‹
        self._apply_gradient()

    def _apply_gradient(self):
        """РџСЂРёРјРµРЅРµРЅРёРµ РіСЂР°РґРёРµРЅС‚Р° Рє С‚РµРєСЃС‚РѕРІС‹Рј СЌР»РµРјРµРЅС‚Р°Рј"""
        # РџСЂРёРјРµРЅСЏРµРј РіСЂР°РґРёРµРЅС‚ Рє Р·Р°РіРѕР»РѕРІРєСѓ
        self._title_label.setStyleSheet(f'color: {self._gradient_start};')
        self._list_label.setStyleSheet(f'color: {self._gradient_start};')
        self._track_title_label.setStyleSheet(f'color: {self._gradient_start};')
        self._status_label.setStyleSheet(f"color: {self._gradient_start}; padding: 4px 0;")
        self._volume_label.setStyleSheet(f'color: {self._gradient_start};')
        
        # РћР±РЅРѕРІР»СЏРµРј С†РІРµС‚Р° РіСЂР°РґРёРµРЅС‚Р° РІ РґРµР»РµРіР°С‚Рµ СЃРїРёСЃРєР°
        if hasattr(self, '_gradient_delegate'):
            self._gradient_delegate.set_gradient_colors(
                self._gradient_start,
                self._gradient_middle,
                self._gradient_end
            )
            # РћР±РЅРѕРІР»СЏРµРј РѕС‚РѕР±СЂР°Р¶РµРЅРёРµ СЃРїРёСЃРєР°
            self._stations_list.viewport().update()
        
        # РџСЂРёРјРµРЅСЏРµРј СЃС‚РёР»СЊ Рє РєРЅРѕРїРєРµ СЃ РіСЂР°РґРёРµРЅС‚РѕРј С‚РµРєСЃС‚Р° С‡РµСЂРµР· stylesheet
        self._load_playlist_btn.setStyleSheet(f'''
            QPushButton {{
                color: {self._gradient_start};
                background: transparent;
                border: 1px solid {self._gradient_start};
                border-radius: 8px;
                padding: 8px;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.05);
            }}
        ''')

    def _connect_signals(self):
        """РџРѕРґРєР»СЋС‡РµРЅРёРµ СЃРёРіРЅР°Р»РѕРІ VLC РїР»РµРµСЂР°"""
        self._player.on_state_change(self._on_player_state_changed)
        self._player.on_metadata_change(self._on_player_metadata_changed)

    def _open_settings(self):
        """РћС‚РєСЂС‹С‚РёРµ РґРёР°Р»РѕРіР° РЅР°СЃС‚СЂРѕРµРє"""
        current_opacity = int(self.windowOpacity() * 100)
        dialog = SettingsDialog(self._font_sizes, self._button_size, current_opacity,
                              self._pixel_font_family, self._gradient_start, self._gradient_end, self)
        if dialog.exec_() == QDialog.Accepted:
            new_font_sizes, new_button_size, new_opacity, new_gradient_start, new_gradient_middle, new_gradient_end = dialog.get_values()
            changed = False
            
            # РџСЂРёРјРµРЅСЏРµРј РЅР°СЃС‚СЂРѕР№РєРё С€СЂРёС„С‚РѕРІ Рё РєРЅРѕРїРѕРє
            if new_font_sizes != self._font_sizes or new_button_size != self._button_size:
                self._font_sizes = new_font_sizes
                self._button_size = new_button_size
                self._apply_ui_settings()
                changed = True
            
            # РџСЂРёРјРµРЅСЏРµРј РіСЂР°РґРёРµРЅС‚ С‚РµРєСЃС‚Р°
            if new_gradient_start != self._gradient_start or new_gradient_middle != self._gradient_middle or new_gradient_end != self._gradient_end:
                self._gradient_start = new_gradient_start
                self._gradient_middle = new_gradient_middle
                self._gradient_end = new_gradient_end
                self._apply_gradient()
                changed = True
            
            # РџСЂРёРјРµРЅСЏРµРј РїСЂРѕР·СЂР°С‡РЅРѕСЃС‚СЊ (РІСЃРµРіРґР° РїСЂРёРјРµРЅСЏРµРј РїРѕСЃР»Рµ _apply_ui_settings,
            # С‚Р°Рє РєР°Рє СЃРјРµРЅР° С‚РµРјС‹ РјРѕР¶РµС‚ СЃР±СЂРѕСЃРёС‚СЊ РїСЂРѕР·СЂР°С‡РЅРѕСЃС‚СЊ)
            self.setWindowOpacity(new_opacity / 100.0)
            if new_opacity != current_opacity:
                changed = True
            
            # РЎРѕС…СЂР°РЅСЏРµРј РЅР°СЃС‚СЂРѕР№РєРё РµСЃР»Рё Р±С‹Р»Рё РёР·РјРµРЅРµРЅРёСЏ
            if changed:
                self._save_settings()

    def _apply_ui_settings(self):
        """РџСЂРёРјРµРЅРµРЅРёРµ РЅР°СЃС‚СЂРѕРµРє СЂР°Р·РјРµСЂР° С€СЂРёС„С‚РѕРІ Рё РєРЅРѕРїРѕРє"""
        font_sizes = self._font_sizes

        # Р—Р°РіРѕР»РѕРІРѕРє РѕРєРЅР°
        title_font = self._title_label.font()
        title_font = self._get_pixel_font(font_sizes["title"])
        self._title_label.setFont(title_font)

        # РЎРїРёСЃРѕРє СЃС‚Р°РЅС†РёР№ Р·Р°РіРѕР»РѕРІРѕРє
        list_font = self._list_label.font()
        list_font = self._get_pixel_font(font_sizes["list_label"])
        # list_font.setBold(True)
        self._list_label.setFont(list_font)

        # РРЅС„РѕСЂРјР°С†РёСЏ Рѕ СЃС‚Р°РЅС†РёРё - РѕР±РЅРѕРІР»СЏРµРј СЂР°Р·РјРµСЂ РѕСЃС†РёР»РѕРіСЂР°РјРјС‹
        pass  # РћСЃС†РёР»РѕРіСЂР°РјРјР° РЅРµ РёСЃРїРѕР»СЊР·СѓРµС‚ С€СЂРёС„С‚С‹

        track_font = self._track_title_label.font()
        track_font = self._get_pixel_font(font_sizes["track_title"])
        self._track_title_label.setFont(track_font)

        # РџРѕР»Рµ РїРѕРёСЃРєР°
        search_font = self._get_pixel_font(font_sizes['search_field'])
        self._search_field.setFont(search_font)

        # РљРЅРѕРїРєР° Р·Р°РіСЂСѓР·РєРё РїР»РµР№Р»РёСЃС‚Р°
        playlist_btn_font = self._get_pixel_font(font_sizes['playlist_btn'])
        self._load_playlist_btn.setFont(playlist_btn_font)

        # РЎС‚Р°С‚СѓСЃ Р±Р°СЂ
        status_font = self._get_pixel_font(font_sizes['status_label'])
        self._status_label.setFont(status_font)

        # РњРµС‚РєР° РіСЂРѕРјРєРѕСЃС‚Рё
        volume_font = self._get_pixel_font(font_sizes['volume_label'])
        self._volume_label.setFont(volume_font)

        # РЎРїРёСЃРѕРє СЃС‚Р°РЅС†РёР№
        stations_list_font = self._get_pixel_font(font_sizes['stations_list'])
        self._stations_list.setFont(stations_list_font)

        # РљРЅРѕРїРєРё СѓРїСЂР°РІР»РµРЅРёСЏ - РїСЂРёРјРµРЅСЏРµРј РїРёРєСЃРµР»СЊРЅС‹Р№ С€СЂРёС„С‚
        control_btn_font = self._get_pixel_font(10)
        self._settings_btn.setFont(control_btn_font)
        self._theme_btn.setFont(control_btn_font)
        self._prev_btn.setFont(control_btn_font)
        self._play_btn.setFont(control_btn_font)
        self._next_btn.setFont(control_btn_font)

        # Р Р°Р·РјРµСЂС‹ РєРЅРѕРїРѕРє - СѓРІРµР»РёС‡РёРІР°РµРј РЅР°СЃС‚СЂРѕР№РєРё Рё С‚РµРјСѓ
        button_size = self._button_size
        
        # Р”РµР»Р°РµРј РєРЅРѕРїРєРё РЅР°СЃС‚СЂРѕРµРє Рё С‚РµРјС‹ Р±РѕР»СЊС€РёРјРё (РєР°Рє play button)
        large_button_size = int(button_size * 2)
        self._settings_btn.setFixedSize(large_button_size, large_button_size)
        self._theme_btn.setFixedSize(large_button_size, large_button_size)
        self._play_btn.setFixedSize(large_button_size, large_button_size)

        medium_button_size = int(button_size * 1.5)
        self._prev_btn.setFixedSize(medium_button_size, medium_button_size)
        self._next_btn.setFixedSize(medium_button_size, medium_button_size)

        # РћР±РЅРѕРІР»СЏРµРј РёРєРѕРЅРєРё СЃ СѓРІРµР»РёС‡РµРЅРЅС‹Рј СЂР°Р·РјРµСЂРѕРј
        self._apply_theme()

    def _toggle_theme(self):
        """РџРµСЂРµРєР»СЋС‡РµРЅРёРµ РјРµР¶РґСѓ С‚РµРјРЅРѕР№ Рё СЃРІРµС‚Р»РѕР№ С‚РµРјРѕР№"""
        self._dark_theme = not self._dark_theme
        self._apply_theme()
        # Re-apply opacity after theme change (stylesheet can reset it)
        opacity = self._settings.value("window_opacity", 85, type=int)
        self.setWindowOpacity(opacity / 100.0)
        self._save_settings()

    def _toggle_play(self):
        """Р’РѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРµ / РџР°СѓР·Р°"""
        if self._player.state == PlaybackState.PLAYING:
            self._player.pause()
        elif self._player.state == PlaybackState.PAUSED:
            self._player.resume()
        else:
            # РќР°С‡РёРЅР°РµРј РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРµ РІС‹Р±СЂР°РЅРЅРѕР№ СЃС‚Р°РЅС†РёРё
            if self._current_station:
                self._play_station(self._current_station)
            elif self._stations:
                self._stations_list.setCurrentRow(0)
                self._play_station(self._stations[0])

    def _play_station(self, station: RadioStation):
        """Р’РѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРµ СѓРєР°Р·Р°РЅРЅРѕР№ СЃС‚Р°РЅС†РёРё"""
        self._current_station = station
        # Р—Р°РїСѓСЃРєР°РµРј Р°РЅРёРјР°С†РёСЋ РѕСЃС†РёР»РѕРіСЂР°РјРјС‹ РїСЂРё РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРё
        self._oscillogram.set_playing(True)
        self._status_label.setText(f"РџРѕРґРєР»СЋС‡РµРЅРёРµ Рє {station.name}...")
        self._player.play(station.url)

    def _prev_station(self):
        """РџРµСЂРµРєР»СЋС‡РµРЅРёРµ РЅР° РїСЂРµРґС‹РґСѓС‰СѓСЋ СЃС‚Р°РЅС†РёСЋ"""
        if not self._stations:
            return
        current_row = self._stations_list.currentRow()
        if current_row <= 0:
            new_row = len(self._stations) - 1
        else:
            new_row = current_row - 1
        self._stations_list.setCurrentRow(new_row)

    def _next_station(self):
        """РџРµСЂРµРєР»СЋС‡РµРЅРёРµ РЅР° СЃР»РµРґСѓСЋС‰СѓСЋ СЃС‚Р°РЅС†РёСЋ"""
        if not self._stations:
            return
        current_row = self._stations_list.currentRow()
        if current_row >= len(self._stations) - 1:
            new_row = 0
        else:
            new_row = current_row + 1
        self._stations_list.setCurrentRow(new_row)

    def _on_station_selected(self, row: int):
        """РћР±СЂР°Р±РѕС‚РєР° РІС‹Р±РѕСЂР° СЃС‚Р°РЅС†РёРё РІ СЃРїРёСЃРєРµ"""
        if row >= 0 and row < len(self._stations):
            self._current_station = self._stations[row]

    def _on_station_double_click(self, item: QListWidgetItem):
        """РћР±СЂР°Р±РѕС‚РєР° РґРІРѕР№РЅРѕРіРѕ РєР»РёРєР° РїРѕ СЃС‚Р°РЅС†РёРё (РЅР°С‡Р°С‚СЊ РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРµ)"""
        row = self._stations_list.row(item)
        if row >= 0 and row < len(self._stations):
            self._play_station(self._stations[row])

    def _on_volume_changed(self, value: int):
        """РћР±СЂР°Р±РѕС‚РєР° РёР·РјРµРЅРµРЅРёСЏ РіСЂРѕРјРєРѕСЃС‚Рё"""
        self._player.set_volume(value)
        self._volume_label.setText(f"{value}%")

    def _on_player_state_changed(self, state: PlaybackState):
        """РћР±СЂР°Р±РѕС‚РєР° РёР·РјРµРЅРµРЅРёСЏ СЃРѕСЃС‚РѕСЏРЅРёСЏ РїР»РµРµСЂР°"""
        if state == PlaybackState.PLAYING:
            self._status_label.setText(f"РРіСЂР°РµС‚: {self._current_station.name if self._current_station else ''}")
            self._oscillogram.set_playing(True)
        elif state == PlaybackState.PAUSED:
            self._status_label.setText("РџР°СѓР·Р°")
            self._oscillogram.set_playing(False)
        else:
            self._status_label.setText("РћСЃС‚Р°РЅРѕРІР»РµРЅРѕ")
            self._oscillogram.set_playing(False)

        self._update_play_button()

    def _on_player_metadata_changed(self, track_info: TrackInfo):
        """РћР±СЂР°Р±РѕС‚РєР° РёР·РјРµРЅРµРЅРёСЏ РјРµС‚Р°РґР°РЅРЅС‹С… С‚СЂРµРєР°"""
        if track_info.title:
            text = track_info.title
            if track_info.artist:
                text = f"{track_info.artist} - {text}"
            self._track_title_label.setText(text)
            # РћР±РЅРѕРІР»СЏРµРј Р±РµРіСѓС‰СѓСЋ СЃС‚СЂРѕРєСѓ СЃ РёРЅС„РѕСЂРјР°С†РёРµР№ Рѕ С‚СЂРµРєРµ
            self._title_label.setText(f"рџЋµ {text}")
            
            # РџРѕРєР°Р·С‹РІР°РµРј СѓРІРµРґРѕРјР»РµРЅРёРµ РІ С‚СЂРµРµ Рѕ СЃРјРµРЅРµ С‚СЂРµРєР°
            if hasattr(self, '_tray_icon') and self._tray_icon:
                self._tray_icon.showMessage(
                    "РЎРµР№С‡Р°СЃ РёРіСЂР°РµС‚",
                    text,
                    QSystemTrayIcon.Information,
                    3000
                )
        else:
            self._track_title_label.setText("РќРµРёР·РІРµСЃС‚РЅС‹Р№ С‚СЂРµРє")
            self._title_label.setText("Р Р°РґРёРѕ")

    def _update_play_button(self):
        """РћР±РЅРѕРІР»РµРЅРёРµ РёРєРѕРЅРєРё РєРЅРѕРїРєРё Play/Pause"""
        theme = 'dark' if self._dark_theme else 'light'
        if self._player.state == PlaybackState.PLAYING:
            icon = AppleMusicIconPainter.pause_icon(36, theme)
        else:
            icon = AppleMusicIconPainter.play_icon(36, theme)
        self._play_btn.setIcon(QIcon(icon))

    def _load_playlist(self):
        """Р—Р°РіСЂСѓР·РєР° РїР»РµР№Р»РёСЃС‚Р°"""
        # РЎРЅР°С‡Р°Р»Р° РїСЂРѕРІРµСЂСЏРµРј, РµСЃС‚СЊ Р»Рё СЃРѕС…СЂР°РЅРµРЅРЅС‹Р№ РїСѓС‚СЊ Рє РїРѕСЃР»РµРґРЅРµРјСѓ РїР»РµР№Р»РёСЃС‚Сѓ
        last_playlist_path = self._settings.value("last_playlist_path", "")
        
        if last_playlist_path and os.path.exists(last_playlist_path):
            # Р—Р°РіСЂСѓР¶Р°РµРј РїРѕСЃР»РµРґРЅРёР№ РїР»РµР№Р»РёСЃС‚
            try:
                self._all_stations = self._parser.parse(last_playlist_path)
                self._stations = self._all_stations.copy()
                self._update_stations_list()
                self._status_label.setText(f"Р—Р°РіСЂСѓР¶РµРЅ РїРѕСЃР»РµРґРЅРёР№ РїР»РµР№Р»РёСЃС‚: {len(self._stations)} СЃС‚Р°РЅС†РёР№")
                return
            except Exception as e:
                self._status_label.setText(f"РћС€РёР±РєР° Р·Р°РіСЂСѓР·РєРё РїРѕСЃР»РµРґРЅРµРіРѕ РїР»РµР№Р»РёСЃС‚Р°: {e}")
                # РџСЂРѕРґРѕР»Р¶Р°РµРј РїРѕРёСЃРє РїР»РµР№Р»РёСЃС‚Р° РІ С‚РµРєСѓС‰РµР№ РґРёСЂРµРєС‚РѕСЂРёРё
        
        # РС‰РµРј РїР»РµР№Р»РёСЃС‚ РІ С‚РµРєСѓС‰РµР№ РґРёСЂРµРєС‚РѕСЂРёРё
        playlist_path = None
        possible_names = ["playlist.m3u", "stations.m3u", "radio.m3u"]

        for name in possible_names:
            path = os.path.join(os.path.dirname(__file__), name)
            if os.path.exists(path):
                playlist_path = path
                break

        if not playlist_path:
            self._status_label.setText("РџР»РµР№Р»РёСЃС‚ РЅРµ РЅР°Р№РґРµРЅ. РЎРѕР·РґР°Р№С‚Рµ playlist.m3u")
            return

        try:
            self._all_stations = self._parser.parse(playlist_path)
            self._stations = self._all_stations.copy()
            self._update_stations_list()
            self._status_label.setText(f"Р—Р°РіСЂСѓР¶РµРЅРѕ СЃС‚Р°РЅС†РёР№: {len(self._stations)}")
        except Exception as e:
            self._status_label.setText(f"РћС€РёР±РєР° Р·Р°РіСЂСѓР·РєРё РїР»РµР№Р»РёСЃС‚Р°: {e}")

    def _load_playlist_from_file(self):
        """Р—Р°РіСЂСѓР·РєР° РїР»РµР№Р»РёСЃС‚Р° С‡РµСЂРµР· РґРёР°Р»РѕРі РІС‹Р±РѕСЂР° С„Р°Р№Р»Р°"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Р’С‹Р±РµСЂРёС‚Рµ M3U РїР»РµР№Р»РёСЃС‚",
            "",
            "M3U Playlist (*.m3u *.m3u8);;All Files (*.*)"
        )

        if file_path:
            self._load_playlist_from_path(file_path)

    def _update_stations_list(self):
        """РћР±РЅРѕРІР»РµРЅРёРµ СЃРїРёСЃРєР° СЃС‚Р°РЅС†РёР№ РІ РёРЅС‚РµСЂС„РµР№СЃРµ"""
        self._stations_list.clear()
        for station in self._stations:
            self._stations_list.addItem(station.name)
        self._status_label.setText(f"РЎС‚Р°РЅС†РёР№: {len(self._stations)}")

    def _filter_stations(self, text: str):
        """Р¤РёР»СЊС‚СЂР°С†РёСЏ СЃС‚Р°РЅС†РёР№ РїРѕ РїРѕРёСЃРєРѕРІРѕРјСѓ Р·Р°РїСЂРѕСЃСѓ"""
        search_text = text.lower().strip()
        if not search_text:
            self._stations = self._all_stations.copy()
        else:
            self._stations = [
                station for station in self._all_stations
                if search_text in station.name.lower() or
                (station.group and search_text in station.group.lower()) or
                (station.genre and search_text in station.genre.lower())
            ]
        self._update_stations_list()

    def dragEnterEvent(self, event):
        """РћР±СЂР°Р±РѕС‚РєР° СЃРѕР±С‹С‚РёСЏ РїРµСЂРµС‚Р°СЃРєРёРІР°РЅРёСЏ С„Р°Р№Р»Р° РІ РѕРєРЅРѕ"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        """РћР±СЂР°Р±РѕС‚РєР° СЃРѕР±С‹С‚РёСЏ РѕС‚РїСѓСЃРєР°РЅРёСЏ С„Р°Р№Р»Р° РІ РѕРєРЅРѕ"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path.lower().endswith(('.m3u', '.m3u8')):
                self._load_playlist_from_path(file_path)
            else:
                self._status_label.setText("РџРѕРґРґРµСЂР¶РёРІР°СЋС‚СЃСЏ С‚РѕР»СЊРєРѕ С„Р°Р№Р»С‹ .m3u Рё .m3u8")

    def _load_playlist_from_path(self, file_path):
        """Р—Р°РіСЂСѓР·РєР° РїР»РµР№Р»РёСЃС‚Р° РёР· СѓРєР°Р·Р°РЅРЅРѕРіРѕ РїСѓС‚Рё"""
        try:
            self._all_stations = self._parser.parse(file_path)
            self._stations = self._all_stations.copy()
            self._update_stations_list()
            self._status_label.setText(f"Р—Р°РіСЂСѓР¶РµРЅРѕ СЃС‚Р°РЅС†РёР№: {len(self._stations)}")
            # РЎР±СЂР°СЃС‹РІР°РµРј С‚РµРєСѓС‰СѓСЋ СЃС‚Р°РЅС†РёСЋ
            self._current_station = None
            # РћСЃС‚Р°РЅР°РІР»РёРІР°РµРј Р°РЅРёРјР°С†РёСЋ РѕСЃС†РёР»РѕРіСЂР°РјРјС‹
            self._oscillogram.set_playing(False)
            self._track_title_label.setText("РќР°Р¶РјРёС‚Рµ Play, С‡С‚РѕР±С‹ РЅР°С‡Р°С‚СЊ")
            # РЎРѕС…СЂР°РЅСЏРµРј РїСѓС‚СЊ Рє РїРѕСЃР»РµРґРЅРµРјСѓ РїР»РµР№Р»РёСЃС‚Сѓ
            self._settings.setValue("last_playlist_path", file_path)
        except Exception as e:
            self._status_label.setText(f"РћС€РёР±РєР° Р·Р°РіСЂСѓР·РєРё РїР»РµР№Р»РёСЃС‚Р°: {e}")

    def _load_settings(self):
        """Р—Р°РіСЂСѓР·РєР° РЅР°СЃС‚СЂРѕРµРє"""
        self._dark_theme = self._settings.value("dark_theme", True, type=bool)
        
        # Load individual font sizes
        self._font_sizes = {
            'title': self._settings.value("font_title", 22, type=int),
            'list_label': self._settings.value("font_list_label", 14, type=int),
            'station_name': self._settings.value("font_station_name", 15, type=int),
            'track_title': self._settings.value("font_track_title", 12, type=int),
            'search_field': self._settings.value("font_search_field", 14, type=int),
            'playlist_btn': self._settings.value("font_playlist_btn", 12, type=int),
            'status_label': self._settings.value("font_status_label", 10, type=int),
            'stations_list': self._settings.value("font_stations_list", 14, type=int),
            'volume_label': self._settings.value("font_volume_label", 10, type=int)
        }
        
        self._button_size = self._settings.value("button_size", 36, type=int)
        opacity = self._settings.value("window_opacity", 30, type=int)
        self.setWindowOpacity(opacity / 100.0)
        volume = self._settings.value("volume", 70, type=int)
        self._player.set_volume(volume)
        self._volume_slider.setValue(volume)
        
        # Load gradient colors with validation
        gradient_start = self._settings.value("gradient_start", "#ffffff")
        gradient_middle = self._settings.value("gradient_middle", "#808080")
        gradient_end = self._settings.value("gradient_end", "#000000")
        
        # Ensure gradient colors are valid strings (reset to defaults if corrupted)
        if isinstance(gradient_start, str) and gradient_start.startswith('#') and len(gradient_start) in [4, 7]:
            self._gradient_start = gradient_start
        else:
            self._gradient_start = "#ffffff"
            
        if isinstance(gradient_middle, str) and gradient_middle.startswith('#') and len(gradient_middle) in [4, 7]:
            self._gradient_middle = gradient_middle
        else:
            self._gradient_middle = "#808080"
            
        if isinstance(gradient_end, str) and gradient_end.startswith('#') and len(gradient_end) in [4, 7]:
            self._gradient_end = gradient_end
        else:
            self._gradient_end = "#000000"
        
        # Apply gradient
        self._apply_gradient()
        
        # Apply opacity AFTER all other settings (theme might reset it)
        opacity = self._settings.value("window_opacity", 30, type=int)
        self.setWindowOpacity(opacity / 100.0)

    def _save_settings(self):
        """РЎРѕС…СЂР°РЅРµРЅРёРµ РЅР°СЃС‚СЂРѕРµРє"""
        self._settings.setValue("dark_theme", self._dark_theme)
        
        # Save individual font sizes
        self._settings.setValue("font_title", self._font_sizes['title'])
        self._settings.setValue("font_list_label", self._font_sizes['list_label'])
        self._settings.setValue("font_station_name", self._font_sizes['station_name'])
        self._settings.setValue("font_track_title", self._font_sizes['track_title'])
        self._settings.setValue("font_search_field", self._font_sizes['search_field'])
        self._settings.setValue("font_playlist_btn", self._font_sizes['playlist_btn'])
        self._settings.setValue("font_status_label", self._font_sizes['status_label'])
        self._settings.setValue("font_stations_list", self._font_sizes['stations_list'])
        self._settings.setValue("font_volume_label", self._font_sizes['volume_label'])
        
        # Save gradient colors (ensure they are strings)
        self._settings.setValue("gradient_start", str(self._gradient_start))
        self._settings.setValue("gradient_middle", str(self._gradient_middle))
        self._settings.setValue("gradient_end", str(self._gradient_end))
        
        self._settings.setValue("button_size", self._button_size)
        self._settings.setValue("window_opacity", int(self.windowOpacity() * 100))
        self._settings.setValue("volume", self._player.volume)
        self._settings.setValue("window_geometry", self.saveGeometry())

    def closeEvent(self, event):
        """РћР±СЂР°Р±РѕС‚РєР° Р·Р°РєСЂС‹С‚РёСЏ РѕРєРЅР° - Р·Р°РІРµСЂС€Р°РµРј РїСЂРёР»РѕР¶РµРЅРёРµ"""
        # РЎРєСЂС‹РІР°РµРј С‚СЂРµР№ РїРµСЂРµРґ РІС‹С…РѕРґРѕРј
        if hasattr(self, '_tray_icon') and self._tray_icon:
            self._tray_icon.hide()
        event.accept()
    
    def changeEvent(self, event):
        """РћР±СЂР°Р±РѕС‚РєР° РёР·РјРµРЅРµРЅРёСЏ СЃРѕСЃС‚РѕСЏРЅРёСЏ РѕРєРЅР° - СЃРІРѕСЂР°С‡РёРІР°РµРј РІ С‚СЂРµР№ РїСЂРё РјРёРЅРёРјРёР·Р°С†РёРё"""
        from PyQt5.QtCore import QEvent
        if event.type() == QEvent.WindowStateChange:
            if self.windowState() & Qt.WindowMinimized:
                event.ignore()
                self.hide()
                if hasattr(self, '_tray_icon') and self._tray_icon:
                    self._tray_icon.showMessage(
                        "Radio Player",
                        "РџСЂРёР»РѕР¶РµРЅРёРµ СЃРІРµСЂРЅСѓС‚Рѕ РІ С‚СЂРµР№. РљР»РёРєРЅРёС‚Рµ РїРѕ РёРєРѕРЅРєРµ РґР»СЏ РІРѕСЃСЃС‚Р°РЅРѕРІР»РµРЅРёСЏ.",
                        QSystemTrayIcon.Information,
                        2000
                    )
                return
        super().changeEvent(event)
    
    def _create_application_icon(self):
        """РЎРѕР·РґР°РЅРёРµ РёРєРѕРЅРєРё РїСЂРёР»РѕР¶РµРЅРёСЏ"""
        # РЎРѕР·РґР°РµРј РїСЂРѕСЃС‚СѓСЋ РёРєРѕРЅРєСѓ РїСЂРѕРіСЂР°РјРјРЅРѕ
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        # Р РёСЃСѓРµРј РєСЂСѓРі СЃ РјСѓР·С‹РєР°Р»СЊРЅРѕР№ РЅРѕС‚РѕР№
        painter.setBrush(QBrush(QColor("#0a84ff")))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(2, 2, 28, 28)
        painter.setPen(QPen(Qt.white, 2))
        # РџСЂРѕСЃС‚Р°СЏ РЅРѕС‚Р° (РєСЂСѓРі Рё Р»РёРЅРёСЏ)
        painter.drawEllipse(10, 18, 8, 6)
        painter.drawLine(18, 21, 18, 8)
        painter.drawLine(18, 8, 24, 10)
        painter.end()
        icon = QIcon(pixmap)
        self.setWindowIcon(icon)
        return icon
    
    def _setup_tray(self):
        """РќР°СЃС‚СЂРѕР№РєР° СЃРёСЃС‚РµРјРЅРѕРіРѕ С‚СЂРµСЏ СЃ СѓРїСЂР°РІР»РµРЅРёРµРј РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРµРј"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        
        # РЎРѕР·РґР°РµРј РјРµРЅСЋ С‚СЂРµСЏ
        tray_menu = QMenu()
        
        # РЈРїСЂР°РІР»РµРЅРёРµ РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёРµРј
        play_pause_action = QAction("в–¶пёЏ Play/Pause", self)
        play_pause_action.triggered.connect(self._toggle_play)
        tray_menu.addAction(play_pause_action)
        
        stop_action = QAction("вЏ№пёЏ РЎС‚РѕРї", self)
        stop_action.triggered.connect(self._stop_playback)
        tray_menu.addAction(stop_action)
        
        # Mute toggle
        self._mute_action = QAction("рџ”‡ Р’С‹РєР»СЋС‡РёС‚СЊ Р·РІСѓРє", self)
        self._mute_action.triggered.connect(self._toggle_mute)
        tray_menu.addAction(self._mute_action)
        
        tray_menu.addSeparator()
        
        # РќР°РІРёРіР°С†РёСЏ РїРѕ СЃС‚Р°РЅС†РёСЏРј
        prev_action = QAction("вЏ®пёЏ РџСЂРµРґС‹РґСѓС‰Р°СЏ СЃС‚Р°РЅС†РёСЏ", self)
        prev_action.triggered.connect(self._prev_station)
        tray_menu.addAction(prev_action)
        
        next_action = QAction("вЏ­пёЏ РЎР»РµРґСѓСЋС‰Р°СЏ СЃС‚Р°РЅС†РёСЏ", self)
        next_action.triggered.connect(self._next_station)
        tray_menu.addAction(next_action)
        
        tray_menu.addSeparator()
        
        show_action = QAction("рџ—— РџРѕРєР°Р·Р°С‚СЊ РѕРєРЅРѕ", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)
        
        tray_menu.addSeparator()
        
        quit_action = QAction("вќЊ Р’С‹С…РѕРґ", self)
        quit_action.triggered.connect(self._quit_from_tray)
        tray_menu.addAction(quit_action)
        
        # РЎРѕР·РґР°РµРј РёРєРѕРЅРєСѓ С‚СЂРµСЏ
        self._tray_icon = QSystemTrayIcon(self)
        self._tray_icon.setIcon(self.windowIcon())
        self._tray_icon.setContextMenu(tray_menu)
        self._tray_icon.activated.connect(self._on_tray_activated)
        self._tray_icon.show()
    
    def _stop_playback(self):
        """РЎС‚РѕРї РІРѕСЃРїСЂРѕРёР·РІРµРґРµРЅРёСЏ РёР· С‚СЂРµСЏ"""
        if self._player:
            self._player.stop()
    
    def _toggle_mute(self):
        """Р’РєР»СЋС‡РµРЅРёРµ/РІС‹РєР»СЋС‡РµРЅРёРµ Р·РІСѓРєР° РёР· С‚СЂРµСЏ"""
        if not self._player:
            return
        
        if self._is_muted:
            # Р’РѕСЃСЃС‚Р°РЅР°РІР»РёРІР°РµРј РіСЂРѕРјРєРѕСЃС‚СЊ
            self._player.set_volume(self._saved_volume)
            self._volume_slider.setValue(self._saved_volume)
            self._is_muted = False
        else:
            # РЎРѕС…СЂР°РЅСЏРµРј С‚РµРєСѓС‰СѓСЋ РіСЂРѕРјРєРѕСЃС‚СЊ Рё РІС‹РєР»СЋС‡Р°РµРј Р·РІСѓРє
            self._saved_volume = self._player.volume
            self._player.set_volume(0)
            self._volume_slider.setValue(0)
            self._is_muted = True
        
        # РћР±РЅРѕРІР»СЏРµРј С‚РµРєСЃС‚ РґРµР№СЃС‚РІРёСЏ РІ С‚СЂРµРµ
        if hasattr(self, '_mute_action'):
            self._mute_action.setText("рџ”Љ Р’РєР»СЋС‡РёС‚СЊ Р·РІСѓРє" if self._is_muted else "рџ”‡ Р’С‹РєР»СЋС‡РёС‚СЊ Р·РІСѓРє")
    
    def _next_station(self):
        """РЎР»РµРґСѓСЋС‰Р°СЏ СЃС‚Р°РЅС†РёСЏ РёР· С‚СЂРµСЏ"""
        current_row = self._stations_list.currentRow()
        if current_row < self._stations_list.count() - 1:
            self._stations_list.setCurrentRow(current_row + 1)
            self._on_station_double_click(self._stations_list.item(current_row + 1))
    
    def _quit_from_tray(self):
        """Р’С‹С…РѕРґ РёР· РїСЂРёР»РѕР¶РµРЅРёСЏ РёР· С‚СЂРµСЏ"""
        self._save_settings()
        self._player.cleanup()
        QApplication.quit()
    
    def _on_tray_activated(self, reason):
        """РћР±СЂР°Р±РѕС‚РєР° Р°РєС‚РёРІР°С†РёРё РёРєРѕРЅРєРё С‚СЂРµСЏ"""
        if reason == QSystemTrayIcon.DoubleClick:
            # Р”РІРѕР№РЅРѕР№ РєР»РёРє - РїРѕРєР°Р·Р°С‚СЊ/СЃРєСЂС‹С‚СЊ РѕРєРЅРѕ
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.activateWindow()
        elif reason == QSystemTrayIcon.Trigger:
            # РћРґРёРЅРѕС‡РЅС‹Р№ РєР»РёРє - Play/Pause
            self._toggle_play()


# =============================================================================
# РўРћР§РљРђ Р’РҐРћР”Рђ
# =============================================================================

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Radio Player")
    app.setOrganizationName("RadioPlayer")
    app.setQuitOnLastWindowClosed(False)  # РќРµ РІС‹С…РѕРґРёС‚СЊ РїСЂРё Р·Р°РєСЂС‹С‚РёРё РїРѕСЃР»РµРґРЅРµРіРѕ РѕРєРЅР° (РґР»СЏ СЂР°Р±РѕС‚С‹ С‚СЂРµСЏ)

    window = RadioPlayer()
    window.show()

    sys.exit(app.exec_())

