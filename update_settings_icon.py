#!/usr/bin/env python3
"""Update the settings_icon method in main.py to use the PNG file"""

with open('main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the settings_icon method
old_method = '''    @classmethod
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
        return pixmap'''

new_method = '''    @classmethod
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
        return pixmap'''

if old_method in content:
    content = content.replace(old_method, new_method)
    with open('main.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Successfully updated settings_icon method to use PNG file")
else:
    print("Could not find the exact method text to replace")
    # Try to find it with different whitespace
    import re
    pattern = r'def settings_icon\(cls, size: int, theme: str = \'dark\'\) -> QPixmap:.*?return pixmap'
    match = re.search(pattern, content, re.DOTALL)
    if match:
        print("Found method with regex, but exact whitespace doesn't match")
