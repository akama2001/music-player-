"""
Модуль для загрузки радиостанций из интернета через Radio Browser API
"""
import requests
from typing import List, Optional, Dict
from dataclasses import dataclass
import json


@dataclass
class RadioStationInfo:
    """Информация о радиостанции из интернет-каталога"""
    name: str
    url: str
    country: Optional[str] = None
    state: Optional[str] = None
    language: Optional[str] = None
    tags: Optional[str] = None
    codec: Optional[str] = None
    bitrate: Optional[int] = None
    homepage: Optional[str] = None
    favicon: Optional[str] = None
    lastcheckok: Optional[int] = None


class RadioBrowserAPI:
    """Клиент для работы с Radio Browser API (api.radio-browser.info)"""
    
    BASE_URL = "https://de1.api.radio-browser.info/json"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'MusicPlayer/1.0'
        })
        self.session.timeout = 10
    
    def get_categories(self) -> List[Dict[str, str]]:
        """
        Получение списка доступных категорий (тегов)
        
        Returns:
            Список словарей с ключами 'name' и 'stationcount'
        """
        try:
            response = self.session.get(f"{self.BASE_URL}/tags", timeout=10)
            response.raise_for_status()
            tags = response.json()
            # Сортируем по количеству станций
            tags.sort(key=lambda x: int(x.get('stationcount', 0)), reverse=True)
            return tags[:50]  # Топ 50 категорий
        except Exception as e:
            print(f"Ошибка получения категорий: {e}")
            return []
    
    def get_countries(self) -> List[Dict[str, str]]:
        """
        Получение списка стран
        
        Returns:
            Список словарей с информацией о странах
        """
        try:
            response = self.session.get(f"{self.BASE_URL}/countries", timeout=10)
            response.raise_for_status()
            countries = response.json()
            countries.sort(key=lambda x: int(x.get('stationcount', 0)), reverse=True)
            return countries[:100]  # Топ 100 стран
        except Exception as e:
            print(f"Ошибка получения стран: {e}")
            return []
    
    def get_languages(self) -> List[Dict[str, str]]:
        """
        Получение списка языков
        
        Returns:
            Список словарей с информацией о языках
        """
        try:
            response = self.session.get(f"{self.BASE_URL}/languages", timeout=10)
            response.raise_for_status()
            languages = response.json()
            languages.sort(key=lambda x: int(x.get('stationcount', 0)), reverse=True)
            return languages[:50]  # Топ 50 языков
        except Exception as e:
            print(f"Ошибка получения языков: {e}")
            return []
    
    def search_stations(
        self,
        tag: Optional[str] = None,
        country: Optional[str] = None,
        language: Optional[str] = None,
        name: Optional[str] = None,
        limit: int = 100,
        hidebroken: bool = True
    ) -> List[RadioStationInfo]:
        """
        Поиск радиостанций по заданным критериям
        
        Args:
            tag: Тег/категория (например, 'jazz', 'rock', 'news')
            country: Страна (например, 'Russia', 'United States')
            language: Язык (например, 'russian', 'english')
            name: Поиск по названию
            limit: Максимальное количество станций
            hidebroken: Скрывать неработающие станции
            
        Returns:
            Список радиостанций
        """
        params = {
            'limit': limit,
            'hidebroken': 'true' if hidebroken else 'false',
            'order': 'clickcount',
            'reverse': 'true'
        }
        
        if tag:
            params['tag'] = tag
        if country:
            params['country'] = country
        if language:
            params['language'] = language
        if name:
            params['name'] = name
        
        try:
            response = self.session.get(
                f"{self.BASE_URL}/stations/search",
                params=params,
                timeout=15
            )
            response.raise_for_status()
            stations_data = response.json()
            
            stations = []
            for data in stations_data:
                station = RadioStationInfo(
                    name=data.get('name', 'Unknown'),
                    url=data.get('url_resolved', data.get('url', '')),
                    country=data.get('country'),
                    state=data.get('state'),
                    language=data.get('language'),
                    tags=data.get('tags'),
                    codec=data.get('codec'),
                    bitrate=data.get('bitrate'),
                    homepage=data.get('homepage'),
                    favicon=data.get('favicon'),
                    lastcheckok=data.get('lastcheckok')
                )
                stations.append(station)
            
            return stations
        except Exception as e:
            print(f"Ошибка поиска станций: {e}")
            return []
    
    def get_stations_by_category(self, category: str, limit: int = 50) -> List[RadioStationInfo]:
        """
        Получение станций по категории (тегу)
        
        Args:
            category: Название категории/тега
            limit: Максимальное количество станций
            
        Returns:
            Список радиостанций
        """
        return self.search_stations(tag=category, limit=limit)
    
    def get_popular_stations(self, limit: int = 100) -> List[RadioStationInfo]:
        """
        Получение популярных станций
        
        Args:
            limit: Максимальное количество станций
            
        Returns:
            Список популярных радиостанций
        """
        return self.search_stations(limit=limit)
