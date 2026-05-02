"""
Модуль для парсинга M3U плейлистов
"""
import os
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class RadioStation:
    """Класс representing a radio station"""
    name: str
    url: str
    logo: Optional[str] = None
    group: Optional[str] = None
    genre: Optional[str] = None


class M3UParser:
    """Парсер M3U плейлистов"""

    def __init__(self):
        self.stations: List[RadioStation] = []

    def parse(self, filepath: str) -> List[RadioStation]:
        """
        Парсинг M3U файла

        Args:
            filepath: Путь к M3U файлу

        Returns:
            Список радиостанций
        """
        self.stations = []

        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Файл не найден: {filepath}")

        with open(filepath, 'r', encoding='utf-8') as file:
            lines = file.readlines()

        current_station = None

        for line in lines:
            line = line.strip()

            if not line:
                continue

            if line.startswith('#EXTINF:'):
                # Парсинг метаинформации
                current_station = self._parse_extinf(line)
            elif not line.startswith('#') and current_station:
                # Это URL станции
                current_station.url = line
                self.stations.append(current_station)
                current_station = None

        return self.stations

    def _parse_extinf(self, line: str) -> RadioStation:
        """
        Парсинг строки #EXTINF

        Формат: #EXTINF:-1,Station Name
        Или: #EXTINF:-1 tvg-logo="logo.png" group-title="Group",Station Name
        """
        # Убираем #EXTINF:
        content = line[8:].strip()

        # Разделяем по запятым (последняя часть - имя станции)
        parts = content.rsplit(',', 1)
        if len(parts) < 2:
            return RadioStation(name="Unknown", url="")

        name = parts[1].strip()
        attrs = parts[0].strip()

        # Извлечение атрибутов
        logo = self._extract_attr(attrs, 'tvg-logo')
        group = self._extract_attr(attrs, 'group-title')
        genre = self._extract_attr(attrs, 'genre')

        return RadioStation(
            name=name,
            url="",
            logo=logo,
            group=group,
            genre=genre
        )

    def _extract_attr(self, attrs: str, attr_name: str) -> Optional[str]:
        """Извлечение значения атрибута из строки"""
        import re
        pattern = f'{attr_name}="([^"]*)"'
        match = re.search(pattern, attrs)
        if match:
            return match.group(1)
        return None

    def save_playlist(self, stations: List[RadioStation], filepath: str) -> None:
        """
        Сохранение плейлиста в M3U формате

        Args:
            stations: Список радиостанций
            filepath: Путь для сохранения
        """
        with open(filepath, 'w', encoding='utf-8') as file:
            file.write('#EXTM3U\n')
            for station in stations:
                extinf = f'#EXTINF:-1'
                if station.logo:
                    extinf += f' tvg-logo="{station.logo}"'
                if station.group:
                    extinf += f' group-title="{station.group}"'
                if station.genre:
                    extinf += f' genre="{station.genre}"'
                extinf += f',{station.name}\n'

                file.write(extinf)
                file.write(f'{station.url}\n')