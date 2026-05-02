"""
Диалог выбора категорий для загрузки радиостанций из интернета
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QCheckBox, QProgressBar, QMessageBox,
    QLineEdit, QComboBox, QGroupBox, QScrollArea, QWidget
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread, QTimer
from PyQt5.QtGui import QFont

from radio_browser import RadioBrowserAPI, RadioStationInfo


class FetchStationsThread(QThread):
    """Поток для загрузки радиостанций без блокировки GUI"""
    stations_loaded = pyqtSignal(list)
    error_occurred = pyqtSignal(str)
    progress_update = pyqtSignal(str)
    
    def __init__(self, browser: RadioBrowserAPI, categories: list, limit_per_category: int = 20):
        super().__init__()
        self.browser = browser
        self.categories = categories
        self.limit_per_category = limit_per_category
        
    def run(self):
        try:
            all_stations = []
            total = len(self.categories)
            
            for i, category in enumerate(self.categories):
                self.progress_update.emit(f"Загрузка: {category} ({i+1}/{total})")
                stations = self.browser.get_stations_by_category(category, self.limit_per_category)
                all_stations.extend(stations)
                
            self.stations_loaded.emit(all_stations)
        except Exception as e:
            self.error_occurred.emit(str(e))


class CategoryDialog(QDialog):
    """Диалоговое окно для выбора категорий радиостанций"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.browser = RadioBrowserAPI()
        self.selected_categories = []
        self.stations = []
        self.init_ui()
        self.load_categories()
        
    def init_ui(self):
        self.setWindowTitle("Загрузить радиостанции из интернета")
        self.setMinimumSize(600, 500)
        
        layout = QVBoxLayout()
        
        # Заголовок
        title = QLabel("Выберите категории для загрузки:")
        title.setFont(QFont("Arial", 12, QFont.Bold))
        layout.addWidget(title)
        
        # Поиск категорий
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Поиск:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Введите название категории...")
        self.search_input.textChanged.connect(self.filter_categories)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)
        
        # Список категорий с чекбоксами
        self.category_list = QListWidget()
        self.category_list.setSelectionMode(QListWidget.MultiSelection)
        layout.addWidget(self.category_list)
        
        # Кнопки быстрого выбора
        quick_layout = QHBoxLayout()
        select_all_btn = QPushButton("Выбрать все")
        select_all_btn.clicked.connect(self.select_all)
        clear_all_btn = QPushButton("Очистить")
        clear_all_btn.clicked.connect(self.clear_all)
        quick_layout.addWidget(select_all_btn)
        quick_layout.addWidget(clear_all_btn)
        quick_layout.addStretch()
        layout.addLayout(quick_layout)
        
        # Прогресс бар
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Статус
        self.status_label = QLabel("")
        layout.addWidget(self.status_label)
        
        # Кнопки действий
        button_layout = QHBoxLayout()
        
        self.load_btn = QPushButton("Загрузить станции")
        self.load_btn.clicked.connect(self.load_stations)
        self.load_btn.setDefault(True)
        
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        
        button_layout.addWidget(self.load_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
    def load_categories(self):
        """Загрузка списка категорий"""
        try:
            self.status_label.setText("Загрузка категорий...")
            categories = self.browser.get_categories()
            
            self.category_list.clear()
            for cat in categories:
                name = cat.get('name', '')
                count = cat.get('stationcount', 0)
                item = QListWidgetItem(f"{name} ({count} станций)")
                item.setData(Qt.UserRole, name)
                self.category_list.addItem(item)
                
            self.status_label.setText(f"Загружено {len(categories)} категорий")
        except Exception as e:
            self.status_label.setText(f"Ошибка: {e}")
            QMessageBox.warning(self, "Ошибка", f"Не удалось загрузить категории:\n{e}")
    
    def filter_categories(self, text):
        """Фильтрация категорий по поисковому запросу"""
        for i in range(self.category_list.count()):
            item = self.category_list.item(i)
            item.setHidden(text.lower() not in item.text().lower())
    
    def select_all(self):
        """Выбрать все категории"""
        for i in range(self.category_list.count()):
            item = self.category_list.item(i)
            if not item.isHidden():
                item.setSelected(True)
    
    def clear_all(self):
        """Очистить выбор"""
        self.category_list.clearSelection()
    
    def get_selected_categories(self):
        """Получение выбранных категорий"""
        selected = []
        for item in self.category_list.selectedItems():
            category = item.data(Qt.UserRole)
            if category:
                selected.append(category)
        return selected
    
    def load_stations(self):
        """Загрузка радиостанций по выбранным категориям"""
        categories = self.get_selected_categories()
        
        if not categories:
            QMessageBox.warning(self, "Внимание", "Выберите хотя бы одну категорию")
            return
        
        self.selected_categories = categories
        self.load_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Бесконечный прогресс
        
        # Запуск загрузки в отдельном потоке
        self.fetch_thread = FetchStationsThread(self.browser, categories, limit_per_category=30)
        self.fetch_thread.stations_loaded.connect(self.on_stations_loaded)
        self.fetch_thread.error_occurred.connect(self.on_error)
        self.fetch_thread.progress_update.connect(self.status_label.setText)
        self.fetch_thread.start()
    
    def on_stations_loaded(self, stations):
        """Обработка загруженных станций"""
        self.stations = stations
        self.progress_bar.setVisible(False)
        self.load_btn.setEnabled(True)
        
        if stations:
            self.status_label.setText(f"Загружено {len(stations)} станций")
            self.accept()
        else:
            self.status_label.setText("Станции не найдены")
            QMessageBox.information(self, "Результат", "По выбранным категориям станции не найдены")
    
    def on_error(self, error_msg):
        """Обработка ошибки"""
        self.progress_bar.setVisible(False)
        self.load_btn.setEnabled(True)
        self.status_label.setText("Ошибка загрузки")
        QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить станции:\n{error_msg}")
    
    def get_stations(self):
        """Получение загруженных станций"""
        return self.stations
