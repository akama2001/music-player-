"""
Главное приложение радио-плеера
"""
import sys
import os
import math
from pathlib import Path
from typing import Optional

# Windows DWM API для настройки заголовка окна
if sys.platform == 'win32':
    import ctypes
    from ctypes import wintypes
    
    # Константы DWM
    DWMWA_CAPTION_COLOR = 35
    DWMWA_TEXT_COLOR = 36
    
    class DWMCOLORIZATIONPARAMS(ctypes.Structure):
        _fields_ = [
            ("clrColor", ctypes.c_ulong),
            ("clrAfterGlow", ctypes.c_ulong),
            ("nIntensity", ctypes.c_uint),
            ("clrAfterGlowBalance", ctypes.c_uint),
            ("clrBlurBalance", ctypes.c_uint),
            ("clrGlassReflectionIntensity", ctypes.c_uint),
            ("fOpaque", ctypes.c_bool)
        ]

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
from category_dialog import CategoryDialog


# =============================================================================
# SCROLLING LABEL WIDGET
# =============================================================================

class ScrollingLabel(QLabel):
    """Виджет с бегущей строкой текста"""
    
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._full_text = text
        self._scroll_position = 0
        self._scroll_timer = QTimer(self)
        self._scroll_timer.timeout.connect(self._scroll_text)
        self._scroll_step = 1
        self._scroll_delay = 50  # мс между шагами
        self._pause_delay = 2000  # пауза в начале и конце
        self._is_paused = False
        self._pause_timer = QTimer(self)
        self._pause_timer.setSingleShot(True)
        self._pause_timer.timeout.connect(self._resume_scrolling)
        self.setMinimumWidth(100)
        
    def setText(self, text):
        """Установка текста с автоматическим включением прокрутки если нужно"""
        self._full_text = text
        self._scroll_position = 0
        super().setText(text)
        
        # Проверяем, нужна ли прокрутка
        self._check_if_needs_scrolling()
    
    def _check_if_needs_scrolling(self):
        """Проверка, нужна ли прокрутка текста"""
        # Останавливаем предыдущую прокрутку
        self._scroll_timer.stop()
        
        # Получаем ширину текста
        font_metrics = self.fontMetrics()
        text_width = font_metrics.width(self._full_text)
        
        # Если текст шире виджета, запускаем прокрутку
        if text_width > self.width():
            self._start_scrolling()
        else:
            self._scroll_position = 0
            super().setText(self._full_text)
    
    def _start_scrolling(self):
        """Запуск прокрутки"""
        self._scroll_position = 0
        self._is_paused = False
        self._scroll_timer.start(self._scroll_delay)
    
    def _scroll_text(self):
        """Обработка шага прокрутки"""
        font_metrics = self.fontMetrics()
        text_width = font_metrics.width(self._full_text)
        
        # Если достигли конца, делаем паузу
        if self._scroll_position > text_width + 50:
            self._scroll_timer.stop()
            self._is_paused = True
            self._pause_timer.start(self._pause_delay)
            return
        
        # Обрезаем текст для отображения
        visible_text = self._full_text
        if self._scroll_position > 0:
            # Создаем текст с отступом слева
            indent = " " * 20  # Отступ перед повтором
            scroll_text = indent + self._full_text
            visible_text = scroll_text[self._scroll_position // 10:] if self._scroll_position > 0 else scroll_text
        
        super().setText(visible_text)
        self._scroll_position += self._scroll_step
    
    def _resume_scrolling(self):
        """Возобновление прокрутки после паузы"""
        self._scroll_position = 0
        self._is_paused = False
        self._scroll_timer.start(self._scroll_delay)
    
    def resizeEvent(self, event):
        """Обработка изменения размера"""
        super().resizeEvent(event)
        self._check_if_needs_scrolling()


# =============================================================================
# GRADIENT TEXT DELEGATE FOR LIST WIDGET
# =============================================================================

class GradientTextDelegate(QStyledItemDelegate):
    """Делегат для отрисовки текста с градиентом в QListWidget"""
    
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
        """Установка цветов градиента"""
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
        """Отрисовка элемента с градиентным текстом"""
        painter.save()
        
        # Фон элемента
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor("#0a84ff"))
        elif option.state & QStyle.State_MouseOver:
            painter.fillRect(option.rect, QColor("#2c2c2e") if option.widget and
                           option.widget.palette().color(QPalette.Window).lightness() < 128
                           else QColor("#e8e8ed"))
        else:
            painter.fillRect(option.rect, option.palette.color(QPalette.Base))
        
        # Текст с градиентом
        text = index.data(Qt.DisplayRole)
        if text:
            # Создаем градиент
            gradient = QLinearGradient(
                option.rect.left(), 0,
                option.rect.right(), 0
            )
            gradient.setColorAt(0, self._gradient_start)
            gradient.setColorAt(0.5, self._gradient_middle)
            gradient.setColorAt(1, self._gradient_end)
            
            # Настраиваем шрифт
            font = option.font
            painter.setFont(font)
            
            # Отрисовываем текст с градиентом
            painter.setPen(QPen(QBrush(gradient), 1))
            text_rect = option.rect.adjusted(18, 0, -18, 0)  # Отступы как в стиле
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
        
        painter.restore()


# =============================================================================
# OSCILLOGRAM WIDGET
# =============================================================================

class OscillogramWidget(QWidget):
    """Виджет для отображения осцилограммы аудио потока"""
    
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
        """�?нициализация высоты столбцов"""
        import random
        self._bars = [random.uniform(0.1, 0.3) for _ in range(self._bar_count)]
        self._target_bars = [random.uniform(0.1, 0.3) for _ in range(self._bar_count)]
        
    def set_playing(self, playing: bool):
        """Установка состояния воспроизведения"""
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
        """Обновление анимации осцилограммы"""
        import random
        for i in range(self._bar_count):
            # Плавное движение к целевому значению
            diff = self._target_bars[i] - self._bars[i]
            self._bars[i] += diff * 0.2
            
            # Если близко к цели, генерируем новую цель
            if abs(diff) < 0.05:
                self._target_bars[i] = random.uniform(0.15, 1.0)
                
        self.update()
        
    def paintEvent(self, event):
        """Отрисовка осцилограммы"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        if not self._is_playing:
            painter.setPen(QPen(QColor(142, 142, 147, 80), self._bar_width))
            painter.setBrush(Qt.NoBrush)
            # Рисуем плоскую линию когда не играет
            y = self.height() / 2
            painter.drawLine(0, int(y), self.width(), int(y))
            return
            
        # Определяем базовый цвет в зависимости от темы
        is_dark = self.palette().color(QPalette.Window).lightness() < 128
        
        total_width = self._bar_count * (self._bar_width + self._bar_spacing) - self._bar_spacing
        start_x = (self.width() - total_width) / 2
        
        for i, height_ratio in enumerate(self._bars):
            x = start_x + i * (self._bar_width + self._bar_spacing)
            bar_height = max(4, height_ratio * self.height() * 0.8)
            y = (self.height() - bar_height) / 2
            
            # Создаем разные цвета для каждого столбца (градиент радуги)
            import colorsys
            hue = int(360 * i / self._bar_count)
            r, g, b = colorsys.hsv_to_rgb(hue / 360.0, 0.8, 1.0 if is_dark else 0.8)
            bar_color = QColor(int(r * 255), int(g * 255), int(b * 255))
            
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(bar_color))
            
            # Скругленные столбцы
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
    """Рисует иконки управления в стиле Apple Music (SF Symbols style)"""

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
        """Треугольник Play в стиле Apple Music (на круглом фоне)"""
        colors = cls._get_colors(theme)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        # Круглый фон
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(colors['play_bg']))
        painter.drawEllipse(1, 1, size - 2, size - 2)

        # Треугольник Play (SF Symbols style)
        path = QPainterPath()
        cx, cy = size / 2, size / 2
        tri_size = size * 0.32
        offset_x = size * 0.04  # Оптическое выравнивание вправо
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
        """Две вертикальные полоски Pause в стиле Apple Music"""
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

        # Скруглённые прямоугольники как в Apple Music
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
        """Квадрат Stop в стиле Apple Music"""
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
        """Два треугольника назад + вертикальная полоска (Apple Music style)"""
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

        # Вертикальная полоска слева
        bar_w = size * 0.08
        bar_path = QPainterPath()
        bar_path.addRoundedRect(
            cx - tri_w * 1.5 - gap - bar_w, (size - tri_h * 1.6) / 2,
            bar_w, tri_h * 1.6, bar_w * 0.3, bar_w * 0.3
        )
        painter.drawPath(bar_path)

        # Первый треугольник (левый)
        path1 = QPainterPath()
        path1.moveTo(cx - gap * 0.3, cy - tri_h * 0.55)
        path1.lineTo(cx - gap * 0.3, cy + tri_h * 0.55)
        path1.lineTo(cx - tri_w - gap * 0.3, cy)
        path1.closeSubpath()
        painter.drawPath(path1)

        # Второй треугольник (правый)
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
        """Два треугольника вперёд + вертикальная полоска (Apple Music style)"""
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

        # Первый треугольник (левый)
        path1 = QPainterPath()
        path1.moveTo(cx - tri_w - gap * 0.3, cy - tri_h * 0.55)
        path1.lineTo(cx - tri_w - gap * 0.3, cy + tri_h * 0.55)
        path1.lineTo(cx - gap * 0.3, cy)
        path1.closeSubpath()
        painter.drawPath(path1)

        # Второй треугольник (правый)
        path2 = QPainterPath()
        path2.moveTo(cx + gap * 0.3, cy - tri_h * 0.55)
        path2.lineTo(cx + gap * 0.3, cy + tri_h * 0.55)
        path2.lineTo(cx + tri_w + gap * 0.3, cy)
        path2.closeSubpath()
        painter.drawPath(path2)

        # Вертикальная полоска справа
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
        """Load settings icon from PNG file"""
        png_path = ".venv/static/settingstoolswheel-115840_115789.png"
        
        if os.path.exists(png_path):
            pixmap = QPixmap(png_path)
            if not pixmap.isNull():
                return pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        
        # Fallback: draw a simple gear icon if PNG not found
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
# Д�?АЛОГ НАСТРОЕК
# =============================================================================

class SettingsDialog(QDialog):
    """Диалог настроек размера шрифтов и кнопок"""

    def __init__(self, font_sizes=None, current_button_size=36, current_opacity=85, pixel_font_family="Press Start 2P", gradient_start="#ffffff", gradient_middle="#808080", gradient_end="#000000", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройки шрифтов и кнопок")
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

        # Шрифт для меток формы
        label_font = QFont(self._pixel_font_family, 14)
        label_font.setPixelSize(14)

        # Функция для настройки спинбоксов
        def setup_spinbox(spinbox, value):
            spinbox.setFont(label_font)
            spinbox.setMinimumHeight(70)
            spinbox.setValue(value)
            spinbox.setSuffix(" px")
            return spinbox

        # Заголовок окна
        self._title_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('title', 22))
        self._title_spinbox.setRange(8, 32)
        layout.addRow("Заголовок окна:", self._title_spinbox)

        # Список станций (заголовок)
        self._list_label_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('list_label', 14))
        self._list_label_spinbox.setRange(8, 24)
        layout.addRow("Заголовок списка станций:", self._list_label_spinbox)

        # Название станции
        self._station_name_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('station_name', 15))
        self._station_name_spinbox.setRange(8, 24)
        layout.addRow("Название станции:", self._station_name_spinbox)

        # Название трека
        self._track_title_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('track_title', 12))
        self._track_title_spinbox.setRange(8, 24)
        layout.addRow("Название трека:", self._track_title_spinbox)

        # Поле поиска
        self._search_field_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('search_field', 14))
        self._search_field_spinbox.setRange(8, 24)
        layout.addRow("Поле поиска:", self._search_field_spinbox)

        # Кнопка загрузки плейлиста
        self._playlist_btn_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('playlist_btn', 12))
        self._playlist_btn_spinbox.setRange(10, 24)
        layout.addRow("Кнопка плейлиста:", self._playlist_btn_spinbox)

        # Статусная строка
        self._status_label_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('status_label', 10))
        self._status_label_spinbox.setRange(6, 20)
        layout.addRow("Статусная строка:", self._status_label_spinbox)

        # Метка громкости
        self._volume_label_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('volume_label', 10))
        self._volume_label_spinbox.setRange(6, 20)
        layout.addRow("Метка громкости:", self._volume_label_spinbox)

        # Список станций
        self._stations_list_spinbox = setup_spinbox(QSpinBox(), font_sizes.get('stations_list', 14))
        self._stations_list_spinbox.setRange(8, 24)
        layout.addRow("Список станций:", self._stations_list_spinbox)

        # Настройка размера кнопок
        self._button_spinbox = setup_spinbox(QSpinBox(), current_button_size)
        self._button_spinbox.setRange(24, 72)
        layout.addRow("Размер кнопок:", self._button_spinbox)

        # Настройка прозрачности окна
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
        layout.addRow("Прозрачность окна:", opacity_layout)

        # Настройка градиента текста
        # Цвет начала градиента
        self._gradient_start_btn = QPushButton()
        self._gradient_start_btn.setFixedSize(100, 60)
        self._gradient_start_btn.setStyleSheet(f"background-color: {self._gradient_start}; border: 2px solid #ccc;")
        self._gradient_start_btn.clicked.connect(self._choose_gradient_start)
        layout.addRow("Цвет начала градиента:", self._gradient_start_btn)

        # Цвет конца градиента
        self._gradient_end_btn = QPushButton()
        self._gradient_end_btn.setFixedSize(100, 60)
        self._gradient_end_btn.setStyleSheet(f"background-color: {self._gradient_end}; border: 2px solid #ccc;")
        self._gradient_end_btn.clicked.connect(self._choose_gradient_end)
        layout.addRow("Цвет конца градиента:", self._gradient_end_btn)
        
        # Цвет середины градиента
        self._gradient_middle_btn = QPushButton()
        self._gradient_middle_btn.setFixedSize(100, 60)
        self._gradient_middle_btn.setStyleSheet(f"background-color: {self._gradient_middle}; border: 2px solid #ccc;")
        self._gradient_middle_btn.clicked.connect(self._choose_gradient_middle)
        layout.addRow("Цвет середины градиента:", self._gradient_middle_btn)

        # Кнопки OK/Отмена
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

        # Применяем стили к диалогу для шрифтов меток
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
        """Возвращает выбранные значения (словарь размеров шрифтов, размер кнопок, прозрачность, цвета градиента)"""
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
        """Выбор цвета начала градиента"""
        # Ensure we have a valid color string
        start_color = self._gradient_start if isinstance(self._gradient_start, str) else "#ffffff"
        color = QColorDialog.getColor(QColor(start_color), self, "Выберите цвет начала градиента")
        if color.isValid():
            self._gradient_start = color.name()
            self._gradient_start_btn.setStyleSheet(f"background-color: {self._gradient_start}; border: 2px solid #ccc;")

    def _choose_gradient_end(self):
        """Выбор цвета конца градиента"""
        # Ensure we have a valid color string
        end_color = self._gradient_end if isinstance(self._gradient_end, str) else "#000000"
        color = QColorDialog.getColor(QColor(end_color), self, "Выберите цвет конца градиента")
        if color.isValid():
            self._gradient_end = color.name()
            self._gradient_end_btn.setStyleSheet(f"background-color: {self._gradient_end}; border: 2px solid #ccc;")
    
    def _choose_gradient_middle(self):
        """Выбор цвета середины градиента"""
        # Ensure we have a valid color string
        middle_color = self._gradient_middle if isinstance(self._gradient_middle, str) else "#808080"
        color = QColorDialog.getColor(QColor(middle_color), self, "Выберите цвет середины градиента")
        if color.isValid():
            self._gradient_middle = color.name()
            self._gradient_middle_btn.setStyleSheet(f"background-color: {self._gradient_middle}; border: 2px solid #ccc;")


# =============================================================================
# СТ�?Л�? APPLE MUSIC (DARK / LIGHT)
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
# ОСНОВНОЕ ОКНО РАД�?О-ПЛЕЕРА
# =============================================================================

class RadioPlayer(QMainWindow):
    """Главное окно радио-плеера в стиле Apple Music"""

    def __init__(self):
        super().__init__()
        self._dark_theme = True
        # Individual font sizes for each UI element

        # Загрузка пиксельного шрифта
        font_path = os.path.join(os.path.dirname(__file__), 'fonts', 'PressStart2P-Regular.ttf')
        if os.path.exists(font_path):
            font_id = QFontDatabase.addApplicationFont(font_path)
            if font_id != -1:
                font_families = QFontDatabase.applicationFontFamilies(font_id)
                if font_families:
                    self._pixel_font_family = font_families[0]
                    print(f"Loaded pixel font: {self._pixel_font_family}")
                else:
                    self._pixel_font_family = "Press Start 2P"
            else:
                self._pixel_font_family = "Press Start 2P"
                print("Failed to load pixel font")
        else:
            self._pixel_font_family = "Press Start 2P"
            print("Pixel font file not found")
        
        # Определяем масштабирование на основе разрешения экрана
        self._scale_factor = self._get_screen_scale_factor()
        print(f"Screen scale factor: {self._scale_factor}")
        
        # Базовые размеры шрифтов (для Full HD)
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
        # Применяем масштабирование
        self._font_sizes = {k: int(v * self._scale_factor) for k, v in base_font_sizes.items()}
        self._button_size = int(100 * self._scale_factor)
        print(f"Scaled font sizes: {self._font_sizes}, button size: {self._button_size}")
        self._player = VLCPlayer()
        self._parser = M3UParser()
        self._stations: list[RadioStation] = []
        self._current_station: Optional[RadioStation] = None
        self._settings = QSettings("RadioPlayer", "AppleMusicRadio")
        
        # �?нициализация цветов градиента
        self._gradient_start = "#ffffff"
        self._gradient_middle = "#808080"
        self._gradient_end = "#000000"
        
        # Состояние звука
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
        
        # Создаем иконку приложения
        self._create_application_icon()
        
        # Настройка системного трея
        self._setup_tray()


    def _get_pixel_font(self, size=12):
        """Возвращает пиксельный шрифт заданного размера"""
        font = QFont(self._pixel_font_family, size)
        font.setPixelSize(size)
        return font

    def _get_screen_scale_factor(self):
        """Определяет коэффициент масштабирования на основе разрешения экрана"""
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
        """�?нициализация пользовательского интерфейса"""
        self.setWindowTitle("Radio Player")
        
        # Масштабируем размеры окна
        min_width = int(480 * self._scale_factor)
        min_height = int(640 * self._scale_factor)
        self.setMinimumSize(min_width, min_height)
        self.resize(int(480 * self._scale_factor), int(720 * self._scale_factor))
        self.setWindowOpacity(0.85)
        
        # Включаем поддержку drag & drop
        self.setAcceptDrops(True)

        # Восстанавливаем геометрию окна
        geometry = self._settings.value("window_geometry")
        if geometry:
            self.restoreGeometry(geometry)
        else:
            self.move(
                QApplication.primaryScreen().geometry().center() - self.rect().center()
            )

        # Центральный виджет
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # --- Верхняя панель: заголовок + кнопки настроек и темы ---
        top_bar = QWidget()
        top_bar_layout = QHBoxLayout(top_bar)
        top_bar_layout.setContentsMargins(0, 0, 0, 0)

        self._title_label = ScrollingLabel("Радио")
        title_font = self._get_pixel_font(16)
        title_font.setBold(True)
        self._title_label.setFont(title_font)
        top_bar_layout.addWidget(self._title_label)
        top_bar_layout.addStretch()

        # Кнопка настроек
        self._settings_btn = QPushButton()
        self._settings_btn.setToolTip("Настройки")
        self._settings_btn.clicked.connect(self._open_settings)
        top_bar_layout.addWidget(self._settings_btn)

        # Кнопка переключения темы
        self._theme_btn = QPushButton()
        self._theme_btn.setToolTip("Переключить тему")
        self._theme_btn.clicked.connect(self._toggle_theme)
        top_bar_layout.addWidget(self._theme_btn)

        main_layout.addWidget(top_bar)

        # --- �?нформация о текущем треке ---
        self._track_frame = QFrame()
        self._track_frame.setObjectName("trackInfoFrame")
        self._track_frame.setFixedHeight(100)
        track_layout = QVBoxLayout(self._track_frame)
        track_layout.setContentsMargins(16, 12, 16, 12)
        track_layout.setSpacing(4)

        # Заменяем название станции на осцилограмму
        self._oscillogram = OscillogramWidget()
        self._oscillogram.setMinimumHeight(60)
        self._oscillogram.setMaximumHeight(80)
        track_layout.addWidget(self._oscillogram)

        self._track_title_label = QLabel("Нажмите Play, чтобы начать")
        track_font = self._get_pixel_font(10)
        # track_font.setPointSize(12)
        self._track_title_label.setFont(track_font)
        self._track_title_label.setStyleSheet("color: #8e8e93;")
        track_layout.addWidget(self._track_title_label)

        main_layout.addWidget(self._track_frame)

        # --- Панель управления ---
        controls_frame = QFrame()
        controls_frame.setObjectName("controlsFrame")
        controls_layout = QHBoxLayout(controls_frame)
        controls_layout.setContentsMargins(0, 8, 0, 8)
        controls_layout.setAlignment(Qt.AlignCenter)
        controls_layout.setSpacing(8)

        self._prev_btn = QPushButton()
        self._prev_btn.setFixedSize(56, 56)
        self._prev_btn.setToolTip("Предыдущая станция")
        self._prev_btn.clicked.connect(self._prev_station)
        controls_layout.addWidget(self._prev_btn)

        self._play_btn = QPushButton()
        self._play_btn.setFixedSize(72, 72)
        self._play_btn.setToolTip("Воспроизвести / Пауза")
        self._play_btn.clicked.connect(self._toggle_play)
        controls_layout.addWidget(self._play_btn)

        self._next_btn = QPushButton()
        self._next_btn.setFixedSize(56, 56)
        self._next_btn.setToolTip("Следующая станция")
        self._next_btn.clicked.connect(self._next_station)
        controls_layout.addWidget(self._next_btn)

        main_layout.addWidget(controls_frame)

        # --- Ползунок громкости ---
        volume_layout = QHBoxLayout()
        volume_layout.setContentsMargins(0, 0, 0, 0)
        volume_layout.setSpacing(8)

        vol_icon = QLabel("🔊")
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

        # --- Список станций ---
        stations_header = QWidget()
        stations_header_layout = QHBoxLayout(stations_header)
        stations_header_layout.setContentsMargins(0, 0, 0, 0)

        # Поле поиска (перемещено влево)
        self._search_field = QLineEdit()
        self._search_field.setPlaceholderText("Поиск станций...")
        self._search_field.setMaximumWidth(200)
        self._search_field.textChanged.connect(self._filter_stations)
        stations_header_layout.addWidget(self._search_field)

        self._list_label = QLabel("Станции")
        list_font = self._get_pixel_font(12)
        # list_font = self._get_pixel_font(12)
        # font.setPointSize(14)
        # list_font.setBold(True)
        self._list_label.setFont(list_font)
        stations_header_layout.addWidget(self._list_label)
        stations_header_layout.addStretch()

        self._load_playlist_btn = QPushButton("Загрузить плейлист")
        self._load_playlist_btn.setToolTip("Загрузить M3U плейлист (или перетащите файл сюда)")
        # Масштабируем размер кнопки
        btn_width = int(400 * self._scale_factor)
        btn_height = int(88 * self._scale_factor)
        self._load_playlist_btn.setMinimumSize(btn_width, btn_height)
        font = QFont()
        font = self._get_pixel_font(self._font_sizes['playlist_btn'])
        # font.setPointSize(14)
        self._load_playlist_btn.setFont(font)
        self._load_playlist_btn.clicked.connect(self._load_playlist_from_file)
        stations_header_layout.addWidget(self._load_playlist_btn)
        
        # Кнопка загрузки из интернета
        self._load_internet_btn = QPushButton("Загрузить из интернета")
        self._load_internet_btn.setToolTip("Загрузить радиостанции из интернета по категориям")
        self._load_internet_btn.setMinimumSize(btn_width, btn_height)
        self._load_internet_btn.setFont(font)
        self._load_internet_btn.clicked.connect(self._load_from_internet)
        stations_header_layout.addWidget(self._load_internet_btn)

        main_layout.addWidget(stations_header)

        self._stations_list = QListWidget()
        self._stations_list.setAlternatingRowColors(False)
        self._stations_list.setSpacing(2)
        # Создаем делегат для градиентного текста
        self._gradient_delegate = GradientTextDelegate(self)
        self._stations_list.setItemDelegate(self._gradient_delegate)
        self._stations_list.itemDoubleClicked.connect(self._on_station_double_click)
        self._stations_list.currentRowChanged.connect(self._on_station_selected)
        main_layout.addWidget(self._stations_list, stretch=1)

        # Храним все станции для фильтрации
        self._all_stations: list[RadioStation] = []

        # --- Статус бар ---
        self._status_label = QLabel("Готов")
        status_font = self._get_pixel_font(self._font_sizes['status_label'])
        # status_font.setPointSize(10)
        self._status_label.setFont(status_font)
        self._status_label.setStyleSheet("color: #8e8e93; padding: 4px 0;")
        main_layout.addWidget(self._status_label)

    def _apply_theme(self):
        """Применение текущей темы"""
        if self._dark_theme:
            self.setStyleSheet(APPLE_MUSIC_DARK_STYLE)
            theme = 'dark'
        else:
            self.setStyleSheet(APPLE_MUSIC_LIGHT_STYLE)
            theme = 'light'

    
        # Устанавливаем цвет заголовка в зависимости от темы
        title_color = '#ffffff' if self._dark_theme else '#000000'
        self._title_label.setStyleSheet(f'color: {title_color};')
        # Обновляем иконки с размерами под увеличенные кнопки
        button_size = self._button_size
        large_size = int(button_size * 2)
        medium_size = int(button_size * 1.5)
        
        self._play_btn.setIcon(QIcon(AppleMusicIconPainter.play_icon(large_size, theme)))
        self._settings_btn.setIcon(QIcon(AppleMusicIconPainter.settings_icon(large_size, theme)))
        self._theme_btn.setIcon(QIcon(AppleMusicIconPainter.theme_icon(large_size, theme)))
        self._prev_btn.setIcon(QIcon(AppleMusicIconPainter.skip_back_icon(medium_size, theme)))
        self._next_btn.setIcon(QIcon(AppleMusicIconPainter.skip_forward_icon(medium_size, theme)))
        
        # Масштабируем размеры кнопок управления
        control_button_size = int(self._button_size * 0.8)
        for btn in [self._prev_btn, self._play_btn, self._next_btn, self._settings_btn, self._theme_btn]:
            btn.setMinimumSize(control_button_size, control_button_size)
            btn.setMaximumSize(control_button_size, control_button_size)
        
        # Применяем градиент текста после применения темы
        self._apply_gradient()
        
        # Устанавливаем цвет заголовка окна в зависимости от темы
        self._set_title_bar_color()

    def _set_title_bar_color(self):
        """Установка цвета заголовка окна в зависимости от темы (Windows 11)"""
        if sys.platform != 'win32':
            return
            
        try:
            # Получаем HWND окна
            hwnd = int(self.winId())
            
            # Определяем цвета для темной и светлой темы
            if self._dark_theme:
                # Темная тема: темный фон (#1c1c1e) и белый текст
                caption_color = 0x001e1c1c  # BGR формат: 0x00RRGGBB
                text_color = 0x00ffffff
            else:
                # Светлая тема: светлый фон (#f5f5f7) и черный текст
                caption_color = 0x00f7f5f5  # BGR формат: 0x00RRGGBB
                text_color = 0x00000000
            
            # Загружаем dwmapi.dll
            dwmapi = ctypes.windll.dwmapi
            
            # Устанавливаем цвет заголовка (DWMWA_CAPTION_COLOR = 35)
            dwmapi.DwmSetWindowAttribute(
                hwnd,
                35,  # DWMWA_CAPTION_COLOR
                ctypes.byref(ctypes.c_int(caption_color)),
                ctypes.sizeof(ctypes.c_int)
            )
            
            # Устанавливаем цвет текста заголовка (DWMWA_TEXT_COLOR = 36)
            dwmapi.DwmSetWindowAttribute(
                hwnd,
                36,  # DWMWA_TEXT_COLOR
                ctypes.byref(ctypes.c_int(text_color)),
                ctypes.sizeof(ctypes.c_int)
            )
        except Exception as e:
            print(f"Не удалось установить цвет заголовка: {e}")

    def _apply_gradient(self):
        """Применение градиента к текстовым элементам"""
        # Применяем градиент к заголовку
        self._title_label.setStyleSheet(f'color: {self._gradient_start};')
        self._list_label.setStyleSheet(f'color: {self._gradient_start};')
        self._track_title_label.setStyleSheet(f'color: {self._gradient_start};')
        self._status_label.setStyleSheet(f"color: {self._gradient_start}; padding: 4px 0;")
        self._volume_label.setStyleSheet(f'color: {self._gradient_start};')
        
        # Обновляем цвета градиента в делегате списка
        if hasattr(self, '_gradient_delegate'):
            self._gradient_delegate.set_gradient_colors(
                self._gradient_start,
                self._gradient_middle,
                self._gradient_end
            )
            # Обновляем отображение списка
            self._stations_list.viewport().update()
        
        # Применяем стиль к кнопке с градиентом текста через stylesheet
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
        """Подключение сигналов VLC плеера"""
        self._player.on_state_change(self._on_player_state_changed)
        self._player.on_metadata_change(self._on_player_metadata_changed)

    def _open_settings(self):
        """Открытие диалога настроек"""
        current_opacity = int(self.windowOpacity() * 100)
        dialog = SettingsDialog(self._font_sizes, self._button_size, current_opacity,
                              self._pixel_font_family, self._gradient_start, self._gradient_end, self)
        if dialog.exec_() == QDialog.Accepted:
            new_font_sizes, new_button_size, new_opacity, new_gradient_start, new_gradient_middle, new_gradient_end = dialog.get_values()
            changed = False
            
            # Применяем настройки шрифтов и кнопок
            if new_font_sizes != self._font_sizes or new_button_size != self._button_size:
                self._font_sizes = new_font_sizes
                self._button_size = new_button_size
                self._apply_ui_settings()
                changed = True
            
            # Применяем градиент текста
            if new_gradient_start != self._gradient_start or new_gradient_middle != self._gradient_middle or new_gradient_end != self._gradient_end:
                self._gradient_start = new_gradient_start
                self._gradient_middle = new_gradient_middle
                self._gradient_end = new_gradient_end
                self._apply_gradient()
                changed = True
            
            # Применяем прозрачность (всегда применяем после _apply_ui_settings,
            # так как смена темы может сбросить прозрачность)
            self.setWindowOpacity(new_opacity / 100.0)
            if new_opacity != current_opacity:
                changed = True
            
            # Сохраняем настройки если были изменения
            if changed:
                self._save_settings()

    def _apply_ui_settings(self):
        """Применение настроек размера шрифтов и кнопок"""
        font_sizes = self._font_sizes

        # Заголовок окна
        title_font = self._title_label.font()
        title_font = self._get_pixel_font(font_sizes["title"])
        self._title_label.setFont(title_font)

        # Список станций заголовок
        list_font = self._list_label.font()
        list_font = self._get_pixel_font(font_sizes["list_label"])
        # list_font.setBold(True)
        self._list_label.setFont(list_font)

        # �?нформация о станции - обновляем размер осцилограммы
        pass  # Осцилограмма не использует шрифты

        track_font = self._track_title_label.font()
        track_font = self._get_pixel_font(font_sizes["track_title"])
        self._track_title_label.setFont(track_font)

        # Поле поиска
        search_font = self._get_pixel_font(font_sizes['search_field'])
        self._search_field.setFont(search_font)

        # Кнопка загрузки плейлиста
        playlist_btn_font = self._get_pixel_font(font_sizes['playlist_btn'])
        self._load_playlist_btn.setFont(playlist_btn_font)

        # Статус бар
        status_font = self._get_pixel_font(font_sizes['status_label'])
        self._status_label.setFont(status_font)

        # Метка громкости
        volume_font = self._get_pixel_font(font_sizes['volume_label'])
        self._volume_label.setFont(volume_font)

        # Список станций
        stations_list_font = self._get_pixel_font(font_sizes['stations_list'])
        self._stations_list.setFont(stations_list_font)

        # Кнопки управления - применяем пиксельный шрифт
        control_btn_font = self._get_pixel_font(10)
        self._settings_btn.setFont(control_btn_font)
        self._theme_btn.setFont(control_btn_font)
        self._prev_btn.setFont(control_btn_font)
        self._play_btn.setFont(control_btn_font)
        self._next_btn.setFont(control_btn_font)

        # Размеры кнопок - увеличиваем настройки и тему
        button_size = self._button_size
        
        # Делаем кнопки настроек и темы большими (как play button)
        large_button_size = int(button_size * 2)
        self._settings_btn.setFixedSize(large_button_size, large_button_size)
        self._theme_btn.setFixedSize(large_button_size, large_button_size)
        self._play_btn.setFixedSize(large_button_size, large_button_size)

        medium_button_size = int(button_size * 1.5)
        self._prev_btn.setFixedSize(medium_button_size, medium_button_size)
        self._next_btn.setFixedSize(medium_button_size, medium_button_size)

        # Обновляем иконки с увеличенным размером
        self._apply_theme()

    def _toggle_theme(self):
        """Переключение между темной и светлой темой"""
        self._dark_theme = not self._dark_theme
        self._apply_theme()
        # Re-apply opacity after theme change (stylesheet can reset it)
        opacity = self._settings.value("window_opacity", 85, type=int)
        self.setWindowOpacity(opacity / 100.0)
        self._save_settings()

    def _toggle_play(self):
        """Воспроизведение / Пауза"""
        if self._player.state == PlaybackState.PLAYING:
            self._player.pause()
        elif self._player.state == PlaybackState.PAUSED:
            self._player.resume()
        else:
            # Начинаем воспроизведение выбранной станции
            if self._current_station:
                self._play_station(self._current_station)
            elif self._stations:
                self._stations_list.setCurrentRow(0)
                self._play_station(self._stations[0])

    def _play_station(self, station: RadioStation):
        """Воспроизведение указанной станции"""
        self._current_station = station
        # Запускаем анимацию осцилограммы при воспроизведении
        self._oscillogram.set_playing(True)
        self._status_label.setText(f"Подключение к {station.name}...")
        self._player.play(station.url)

    def _prev_station(self):
        """Переключение на предыдущую станцию"""
        if not self._stations:
            return
        current_row = self._stations_list.currentRow()
        if current_row <= 0:
            new_row = len(self._stations) - 1
        else:
            new_row = current_row - 1
        self._stations_list.setCurrentRow(new_row)

    def _next_station(self):
        """Переключение на следующую станцию"""
        if not self._stations:
            return
        current_row = self._stations_list.currentRow()
        if current_row >= len(self._stations) - 1:
            new_row = 0
        else:
            new_row = current_row + 1
        self._stations_list.setCurrentRow(new_row)

    def _on_station_selected(self, row: int):
        """Обработка выбора станции в списке"""
        if row >= 0 and row < len(self._stations):
            self._current_station = self._stations[row]

    def _on_station_double_click(self, item: QListWidgetItem):
        """Обработка двойного клика по станции (начать воспроизведение)"""
        row = self._stations_list.row(item)
        if row >= 0 and row < len(self._stations):
            self._play_station(self._stations[row])

    def _on_volume_changed(self, value: int):
        """Обработка изменения громкости"""
        self._player.set_volume(value)
        self._volume_label.setText(f"{value}%")

    def _on_player_state_changed(self, state: PlaybackState):
        """Обработка изменения состояния плеера"""
        if state == PlaybackState.PLAYING:
            self._status_label.setText(f"�?грает: {self._current_station.name if self._current_station else ''}")
            self._oscillogram.set_playing(True)
        elif state == PlaybackState.PAUSED:
            self._status_label.setText("Пауза")
            self._oscillogram.set_playing(False)
        else:
            self._status_label.setText("Остановлено")
            self._oscillogram.set_playing(False)

        self._update_play_button()

    def _on_player_metadata_changed(self, track_info: TrackInfo):
        """Обработка изменения метаданных трека"""
        if track_info.title:
            text = track_info.title
            if track_info.artist:
                text = f"{track_info.artist} - {text}"
            self._track_title_label.setText(text)
            # Обновляем бегущую строку с информацией о треке
            self._title_label.setText(f"🎵 {text}")
            
            # Показываем уведомление в трее о смене трека
            if hasattr(self, '_tray_icon') and self._tray_icon:
                self._tray_icon.showMessage(
                    "Сейчас играет",
                    text,
                    QSystemTrayIcon.Information,
                    3000
                )
        else:
            self._track_title_label.setText("Неизвестный трек")
            self._title_label.setText("Радио")

    def _update_play_button(self):
        """Обновление иконки кнопки Play/Pause"""
        theme = 'dark' if self._dark_theme else 'light'
        if self._player.state == PlaybackState.PLAYING:
            icon = AppleMusicIconPainter.pause_icon(36, theme)
        else:
            icon = AppleMusicIconPainter.play_icon(36, theme)
        self._play_btn.setIcon(QIcon(icon))

    def _load_playlist(self):
        """Загрузка плейлиста"""
        # Сначала проверяем, есть ли сохраненный путь к последнему плейлисту
        last_playlist_path = self._settings.value("last_playlist_path", "")
        
        if last_playlist_path and os.path.exists(last_playlist_path):
            # Загружаем последний плейлист
            try:
                self._all_stations = self._parser.parse(last_playlist_path)
                self._stations = self._all_stations.copy()
                self._update_stations_list()
                self._status_label.setText(f"Загружен последний плейлист: {len(self._stations)} станций")
                return
            except Exception as e:
                self._status_label.setText(f"Ошибка загрузки последнего плейлиста: {e}")
                # Продолжаем поиск плейлиста в текущей директории
        
        # �?щем плейлист в текущей директории
        playlist_path = None
        possible_names = ["playlist.m3u", "stations.m3u", "radio.m3u"]

        for name in possible_names:
            path = os.path.join(os.path.dirname(__file__), name)
            if os.path.exists(path):
                playlist_path = path
                break

        if not playlist_path:
            self._status_label.setText("Плейлист не найден. Создайте playlist.m3u")
            return

        try:
            self._all_stations = self._parser.parse(playlist_path)
            self._stations = self._all_stations.copy()
            self._update_stations_list()
            self._status_label.setText(f"Загружено станций: {len(self._stations)}")
        except Exception as e:
            self._status_label.setText(f"Ошибка загрузки плейлиста: {e}")

    def _load_playlist_from_file(self):
        """Загрузка плейлиста через диалог выбора файла"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите M3U плейлист",
            "",
            "M3U Playlist (*.m3u *.m3u8);;All Files (*.*)"
        )

        if file_path:
            self._load_playlist_from_path(file_path)

    def _load_from_internet(self):
        """Загрузка радиостанций из интернета по выбранным категориям"""
        dialog = CategoryDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            internet_stations = dialog.get_stations()
            
            if not internet_stations:
                self._status_label.setText("Станции не загружены")
                return
            
            # Конвертируем в формат RadioStation
            new_stations = []
            for station_info in internet_stations:
                station = RadioStation(
                    name=station_info.name,
                    url=station_info.url,
                    logo=station_info.favicon,
                    group=station_info.tags.split(',')[0] if station_info.tags else "Internet",
                    genre=station_info.tags
                )
                new_stations.append(station)
            
            # Добавляем к существующим станциям
            self._all_stations.extend(new_stations)
            self._stations = self._all_stations.copy()
            self._update_stations_list()
            
            self._status_label.setText(f"Добавлено станций из интернета: {len(new_stations)}")
            
            # Сбрасываем текущую станцию если список был пуст
            if self._current_station is None and self._stations:
                self._current_station = 0

    def _update_stations_list(self):
        """Обновление списка станций в интерфейсе"""
        self._stations_list.clear()
        for station in self._stations:
            self._stations_list.addItem(station.name)
        self._status_label.setText(f"Станций: {len(self._stations)}")

    def _filter_stations(self, text: str):
        """Фильтрация станций по поисковому запросу"""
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
        """Обработка события перетаскивания файла в окно"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        """Обработка события отпускания файла в окно"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path.lower().endswith(('.m3u', '.m3u8')):
                self._load_playlist_from_path(file_path)
            else:
                self._status_label.setText("Поддерживаются только файлы .m3u и .m3u8")

    def _load_playlist_from_path(self, file_path):
        """Загрузка плейлиста из указанного пути"""
        try:
            self._all_stations = self._parser.parse(file_path)
            self._stations = self._all_stations.copy()
            self._update_stations_list()
            self._status_label.setText(f"Загружено станций: {len(self._stations)}")
            # Сбрасываем текущую станцию
            self._current_station = None
            # Останавливаем анимацию осцилограммы
            self._oscillogram.set_playing(False)
            self._track_title_label.setText("Нажмите Play, чтобы начать")
            # Сохраняем путь к последнему плейлисту
            self._settings.setValue("last_playlist_path", file_path)
        except Exception as e:
            self._status_label.setText(f"Ошибка загрузки плейлиста: {e}")

    def _load_settings(self):
        """Загрузка настроек"""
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
        """Сохранение настроек"""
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
        """Обработка закрытия окна - завершаем приложение"""
        # Скрываем трей перед выходом
        if hasattr(self, '_tray_icon') and self._tray_icon:
            self._tray_icon.hide()
        event.accept()
    
    def changeEvent(self, event):
        """Обработка изменения состояния окна - сворачиваем в трей при минимизации"""
        from PyQt5.QtCore import QEvent
        if event.type() == QEvent.WindowStateChange:
            if self.windowState() & Qt.WindowMinimized:
                event.ignore()
                self.hide()
                if hasattr(self, '_tray_icon') and self._tray_icon:
                    self._tray_icon.showMessage(
                        "Radio Player",
                        "Приложение свернуто в трей. Кликните по иконке для восстановления.",
                        QSystemTrayIcon.Information,
                        2000
                    )
                return
        super().changeEvent(event)
    
    def _create_application_icon(self):
        """Создание иконки приложения из SVG файла"""
        import os
        
        # Путь к SVG файлу
        svg_path = ".venv/static/antennasignalobservatoryradio-115839_115790.svg"
        
        # Проверяем существование файла
        if os.path.exists(svg_path):
            try:
                # Пробуем загрузить SVG напрямую через QIcon
                icon = QIcon(svg_path)
                if not icon.isNull():
                    self.setWindowIcon(icon)
                    return icon
            except Exception as e:
                print(f"Ошибка загрузки SVG: {e}")
        
        # Fallback: создаем простую иконку программно
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        # Рисуем круг с музыкальной нотой
        painter.setBrush(QBrush(QColor("#0a84ff")))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(2, 2, 28, 28)
        painter.setPen(QPen(Qt.white, 2))
        # Простая нота (круг и линия)
        painter.drawEllipse(10, 18, 8, 6)
        painter.drawLine(18, 21, 18, 8)
        painter.drawLine(18, 8, 24, 10)
        painter.end()
        icon = QIcon(pixmap)
        self.setWindowIcon(icon)
        return icon
    
    def _setup_tray(self):
        """Настройка системного трея с управлением воспроизведением"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        
        # Создаем меню трея
        tray_menu = QMenu()
        
        # Управление воспроизведением
        play_pause_action = QAction("▶️ Play/Pause", self)
        play_pause_action.triggered.connect(self._toggle_play)
        tray_menu.addAction(play_pause_action)
        
        stop_action = QAction("⏹️ Стоп", self)
        stop_action.triggered.connect(self._stop_playback)
        tray_menu.addAction(stop_action)
        
        # Mute toggle
        self._mute_action = QAction("🔇 Выключить звук", self)
        self._mute_action.triggered.connect(self._toggle_mute)
        tray_menu.addAction(self._mute_action)
        
        tray_menu.addSeparator()
        
        # Навигация по станциям
        prev_action = QAction("⏮️ Предыдущая станция", self)
        prev_action.triggered.connect(self._prev_station)
        tray_menu.addAction(prev_action)
        
        next_action = QAction("⏭️ Следующая станция", self)
        next_action.triggered.connect(self._next_station)
        tray_menu.addAction(next_action)
        
        tray_menu.addSeparator()
        
        show_action = QAction("🗗 Показать окно", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)
        
        tray_menu.addSeparator()
        
        quit_action = QAction("❌ Выход", self)
        quit_action.triggered.connect(self._quit_from_tray)
        tray_menu.addAction(quit_action)
        
        # Создаем иконку трея
        self._tray_icon = QSystemTrayIcon(self)
        self._tray_icon.setIcon(self.windowIcon())
        self._tray_icon.setContextMenu(tray_menu)
        self._tray_icon.activated.connect(self._on_tray_activated)
        self._tray_icon.show()
    
    def _stop_playback(self):
        """Стоп воспроизведения из трея"""
        if self._player:
            self._player.stop()
    
    def _toggle_mute(self):
        """Включение/выключение звука из трея"""
        if not self._player:
            return
        
        if self._is_muted:
            # Восстанавливаем громкость
            self._player.set_volume(self._saved_volume)
            self._volume_slider.setValue(self._saved_volume)
            self._is_muted = False
        else:
            # Сохраняем текущую громкость и выключаем звук
            self._saved_volume = self._player.volume
            self._player.set_volume(0)
            self._volume_slider.setValue(0)
            self._is_muted = True
        
        # Обновляем текст действия в трее
        if hasattr(self, '_mute_action'):
            self._mute_action.setText("🔊 Включить звук" if self._is_muted else "🔇 Выключить звук")
    
    def _next_station(self):
        """Следующая станция из трея"""
        current_row = self._stations_list.currentRow()
        if current_row < self._stations_list.count() - 1:
            self._stations_list.setCurrentRow(current_row + 1)
            self._on_station_double_click(self._stations_list.item(current_row + 1))
    
    def _quit_from_tray(self):
        """Выход из приложения из трея"""
        self._save_settings()
        self._player.cleanup()
        QApplication.quit()
    
    def _on_tray_activated(self, reason):
        """Обработка активации иконки трея"""
        if reason == QSystemTrayIcon.DoubleClick:
            # Двойной клик - показать/скрыть окно
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.activateWindow()
        elif reason == QSystemTrayIcon.Trigger:
            # Одиночный клик - Play/Pause
            self._toggle_play()


# =============================================================================
# ТОЧКА ВХОДА
# =============================================================================

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Radio Player")
    app.setOrganizationName("RadioPlayer")
    app.setQuitOnLastWindowClosed(False)  # Не выходить при закрытии последнего окна (для работы трея)

    window = RadioPlayer()
    window.show()

    sys.exit(app.exec_())

