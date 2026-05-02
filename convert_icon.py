"""
Конвертация SVG иконки в PNG для использования в приложении
"""
try:
    from PyQt5.QtSvg import QSvgRenderer
    from PyQt5.QtGui import QPixmap, QPainter
    from PyQt5.QtCore import QSize
    
    # Загружаем SVG
    renderer = QSvgRenderer('.venv/static/antennasignalobservatoryradio-115839_115790.svg')
    
    # Создаем pixmap
    pixmap = QPixmap(256, 256)
    pixmap.fill()
    
    # Рендерим SVG в pixmap
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    
    # Сохраняем как PNG
    pixmap.save('icon.png')
    print("Иконка успешно сконвертирована в icon.png")
    
except ImportError:
    print("PyQt5.QtSvg не установлен, пробуем альтернативный метод...")
    try:
        from PIL import Image
        import cairosvg
        
        # Конвертируем SVG в PNG
        cairosvg.svg2png(
            url='.venv/static/antennasignalobservatoryradio-115839_115790.svg',
            write_to='icon.png',
            output_width=256,
            output_height=256
        )
        print("Иконка успешно сконвертирована в icon.png (через cairosvg)")
        
    except Exception as e:
        print(f"Ошибка конвертации: {e}")
        print("Попробуйте установить: pip install pyqt5-svg")
