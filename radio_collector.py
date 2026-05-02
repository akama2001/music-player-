"""
Расширенный сборщик радиостанций из интернета
Поддерживает множество источников и форматов экспорта
"""
import requests
import json
import csv
import argparse
import sys
import time
from typing import List, Optional, Dict, Set
from dataclasses import dataclass, asdict
from datetime import datetime
import os


@dataclass
class RadioStation:
    """Универсальный класс для хранения информации о радиостанции"""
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
    source: str = "unknown"
    last_checked: Optional[str] = None
    is_working: bool = True
    
    def to_dict(self) -> Dict:
        """Преобразование в словарь"""
        return asdict(self)
    
    def to_m3u_entry(self) -> str:
        """Преобразование в формат M3U"""
        return f"#EXTINF:-1,{self.name}\n{self.url}"
    
    def to_pls_entry(self) -> str:
        """Преобразование в формат PLS"""
        return f"File1={self.url}\nTitle1={self.name}"


class RadioBrowserCollector:
    """Сборщик станций из Radio Browser API"""
    
    BASE_URL = "https://de1.api.radio-browser.info/json"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'MusicPlayer-RadioCollector/1.0'
        })
        self.session.timeout = 15
    
    def _rate_limit(self):
        """Простая задержка для соблюдения rate limits"""
        time.sleep(0.5)
    
    def collect_by_category(self, category: str, limit: int = 100) -> List[RadioStation]:
        """Сбор станций по категории"""
        try:
            self._rate_limit()
            params = {
                'tag': category,
                'limit': limit,
                'hidebroken': 'true',
                'order': 'clickcount',
                'reverse': 'true'
            }
            
            response = self.session.get(f"{self.BASE_URL}/stations/search", params=params)
            response.raise_for_status()
            stations_data = response.json()
            
            return self._parse_stations(stations_data, "RadioBrowser")
        except Exception as e:
            print(f"Ошибка сбора по категории {category}: {e}", file=sys.stderr)
            return []
    
    def collect_by_country(self, country: str, limit: int = 100) -> List[RadioStation]:
        """Сбор станций по стране"""
        try:
            self._rate_limit()
            params = {
                'country': country,
                'limit': limit,
                'hidebroken': 'true',
                'order': 'clickcount',
                'reverse': 'true'
            }
            
            response = self.session.get(f"{self.BASE_URL}/stations/search", params=params)
            response.raise_for_status()
            stations_data = response.json()
            
            return self._parse_stations(stations_data, "RadioBrowser")
        except Exception as e:
            print(f"Ошибка сбора по стране {country}: {e}", file=sys.stderr)
            return []
    
    def collect_popular(self, limit: int = 100) -> List[RadioStation]:
        """Сбор популярных станций"""
        try:
            self._rate_limit()
            params = {
                'limit': limit,
                'hidebroken': 'true',
                'order': 'clickcount',
                'reverse': 'true'
            }
            
            response = self.session.get(f"{self.BASE_URL}/stations/search", params=params)
            response.raise_for_status()
            stations_data = response.json()
            
            return self._parse_stations(stations_data, "RadioBrowser")
        except Exception as e:
            print(f"Ошибка сбора популярных станций: {e}", file=sys.stderr)
            return []
    
    def collect_by_language(self, language: str, limit: int = 100) -> List[RadioStation]:
        """Сбор станций по языку"""
        try:
            self._rate_limit()
            params = {
                'language': language,
                'limit': limit,
                'hidebroken': 'true',
                'order': 'clickcount',
                'reverse': 'true'
            }
            
            response = self.session.get(f"{self.BASE_URL}/stations/search", params=params)
            response.raise_for_status()
            stations_data = response.json()
            
            return self._parse_stations(stations_data, "RadioBrowser")
        except Exception as e:
            print(f"Ошибка сбора по языку {language}: {e}", file=sys.stderr)
            return []
    
    def _parse_stations(self, data: List[Dict], source: str) -> List[RadioStation]:
        """Парсинг данных станций"""
        stations = []
        for item in data:
            station = RadioStation(
                name=item.get('name', 'Unknown'),
                url=item.get('url_resolved', item.get('url', '')),
                country=item.get('country'),
                state=item.get('state'),
                language=item.get('language'),
                tags=item.get('tags'),
                codec=item.get('codec'),
                bitrate=item.get('bitrate'),
                homepage=item.get('homepage'),
                favicon=item.get('favicon'),
                source=source,
                last_checked=datetime.now().isoformat(),
                is_working=item.get('lastcheckok', 1) == 1
            )
            stations.append(station)
        return stations


class DirectURLCollector:
    """Сборщик станций из прямых URL-адресов (плейлисты, списки)"""
    
    def collect_from_m3u(self, url: str) -> List[RadioStation]:
        """Сбор станций из M3U плейлиста по URL"""
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            content = response.text
            
            stations = []
            lines = content.split('\n')
            
            current_name = "Unknown"
            for line in lines:
                line = line.strip()
                if line.startswith('#EXTINF'):
                    # Извлекаем название
                    if ',' in line:
                        current_name = line.split(',', 1)[1].strip()
                elif line and not line.startswith('#'):
                    # Это URL станции
                    station = RadioStation(
                        name=current_name,
                        url=line,
                        source="M3U-URL"
                    )
                    stations.append(station)
            
            return stations
        except Exception as e:
            print(f"Ошибка чтения M3U по URL {url}: {e}", file=sys.stderr)
            return []
    
    def collect_from_list(self, urls: List[str], names: Optional[List[str]] = None) -> List[RadioStation]:
        """Создание станций из списка URL"""
        stations = []
        for i, url in enumerate(urls):
            name = names[i] if names and i < len(names) else f"Station {i+1}"
            station = RadioStation(
                name=name,
                url=url,
                source="DirectList"
            )
            stations.append(station)
        return stations


class RadioStationCollector:
    """Главный класс-агрегатор для сбора радиостанций"""
    
    def __init__(self):
        self.radio_browser = RadioBrowserCollector()
        self.direct_url = DirectURLCollector()
        self.collected_stations: List[RadioStation] = []
    
    def collect_all(
        self,
        categories: Optional[List[str]] = None,
        countries: Optional[List[str]] = None,
        languages: Optional[List[str]] = None,
        popular_limit: int = 50,
        per_item_limit: int = 50
    ) -> List[RadioStation]:
        """
        Массовый сбор станций из разных источников
        """
        all_stations: List[RadioStation] = []
        seen_urls: Set[str] = set()
        
        # Сбор популярных
        print("Сбор популярных станций...", file=sys.stderr)
        popular = self.radio_browser.collect_popular(popular_limit)
        for station in popular:
            if station.url not in seen_urls:
                all_stations.append(station)
                seen_urls.add(station.url)
        print(f"  Получено {len(popular)} популярных станций", file=sys.stderr)
        
        # Сбор по категориям
        if categories:
            for category in categories:
                print(f"Сбор станций категории: {category}...", file=sys.stderr)
                stations = self.radio_browser.collect_by_category(category, per_item_limit)
                count = 0
                for station in stations:
                    if station.url not in seen_urls:
                        all_stations.append(station)
                        seen_urls.add(station.url)
                        count += 1
                print(f"  Добавлено {count} новых станций", file=sys.stderr)
        
        # Сбор по странам
        if countries:
            for country in countries:
                print(f"Сбор станций страны: {country}...", file=sys.stderr)
                stations = self.radio_browser.collect_by_country(country, per_item_limit)
                count = 0
                for station in stations:
                    if station.url not in seen_urls:
                        all_stations.append(station)
                        seen_urls.add(station.url)
                        count += 1
                print(f"  Добавлено {count} новых станций", file=sys.stderr)
        
        # Сбор по языкам
        if languages:
            for language in languages:
                print(f"Сбор станций языка: {language}...", file=sys.stderr)
                stations = self.radio_browser.collect_by_language(language, per_item_limit)
                count = 0
                for station in stations:
                    if station.url not in seen_urls:
                        all_stations.append(station)
                        seen_urls.add(station.url)
                        count += 1
                print(f"  Добавлено {count} новых станций", file=sys.stderr)
        
        self.collected_stations = all_stations
        print(f"Всего собрано уникальных станций: {len(all_stations)}", file=sys.stderr)
        return all_stations
    
    def filter_stations(
        self,
        min_bitrate: Optional[int] = None,
        working_only: bool = True,
        country_filter: Optional[str] = None,
        language_filter: Optional[str] = None,
        tag_filter: Optional[str] = None
    ) -> List[RadioStation]:
        """Фильтрация собранных станций"""
        filtered = self.collected_stations
        
        if min_bitrate is not None:
            filtered = [s for s in filtered if s.bitrate is None or s.bitrate >= min_bitrate]
        
        if working_only:
            filtered = [s for s in filtered if s.is_working]
        
        if country_filter:
            filtered = [s for s in filtered if s.country and country_filter.lower() in s.country.lower()]
        
        if language_filter:
            filtered = [s for s in filtered if s.language and language_filter.lower() in s.language.lower()]
        
        if tag_filter:
            filtered = [s for s in filtered if s.tags and tag_filter.lower() in s.tags.lower()]
        
        return filtered
    
    def save_to_json(self, filename: str = "radio_stations.json"):
        """Сохранение в JSON"""
        data = [station.to_dict() for station in self.collected_stations]
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Сохранено {len(data)} станций в {filename}", file=sys.stderr)
    
    def save_to_csv(self, filename: str = "radio_stations.csv"):
        """Сохранение в CSV"""
        if not self.collected_stations:
            print("Нет станций для сохранения", file=sys.stderr)
            return
        
        with open(filename, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=self.collected_stations[0].to_dict().keys())
            writer.writeheader()
            for station in self.collected_stations:
                writer.writerow(station.to_dict())
        print(f"Сохранено {len(self.collected_stations)} станций в {filename}", file=sys.stderr)
    
    def save_to_m3u(self, filename: str = "radio_stations.m3u"):
        """Сохранение в M3U плейлист"""
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("#EXTM3U\n")
            for station in self.collected_stations:
                f.write(f"{station.to_m3u_entry()}\n")
        print(f"Сохранено {len(self.collected_stations)} станций в {filename}", file=sys.stderr)
    
    def print_summary(self):
        """Вывод статистики по собранным станциям"""
        if not self.collected_stations:
            print("Станции не собраны", file=sys.stderr)
            return
        
        print(f"\n=== Статистика ===", file=sys.stderr)
        print(f"Всего станций: {len(self.collected_stations)}", file=sys.stderr)
        
        # По странам
        countries = {}
        for s in self.collected_stations:
            if s.country:
                countries[s.country] = countries.get(s.country, 0) + 1
        print(f"\nТоп-10 стран:", file=sys.stderr)
        for country, count in sorted(countries.items(), key=lambda x: x[1], reverse=True)[:10]:
            print(f"  {country}: {count}", file=sys.stderr)
        
        # По языкам
        languages = {}
        for s in self.collected_stations:
            if s.language:
                languages[s.language] = languages.get(s.language, 0) + 1
        print(f"\nТоп-10 языков:", file=sys.stderr)
        for lang, count in sorted(languages.items(), key=lambda x: x[1], reverse=True)[:10]:
            print(f"  {lang}: {count}", file=sys.stderr)
        
        # Работающие
        working = sum(1 for s in self.collected_stations if s.is_working)
        print(f"\nРаботающих станций: {working}/{len(self.collected_stations)}", file=sys.stderr)


def main():
    """CLI интерфейс для сборщика"""
    parser = argparse.ArgumentParser(
        description='Сборщик радиостанций из интернета',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  %(prog)s --popular 100 --categories jazz rock pop
  %(prog)s --countries "Russia" "United States" --languages russian english
  %(prog)s --popular 50 --min-bitrate 128 --output my_stations.json
  %(prog)s --import-m3u http://example.com/stations.m3u
        """
    )
    
    parser.add_argument('--popular', type=int, default=50,
                        help='Количество популярных станций (по умолчанию: 50)')
    parser.add_argument('--categories', nargs='+',
                        help='Категории для сбора (например: jazz rock pop)')
    parser.add_argument('--countries', nargs='+',
                        help='Страны для сбора (например: Russia "United States")')
    parser.add_argument('--languages', nargs='+',
                        help='Языки для сбора (например: russian english)')
    parser.add_argument('--per-item', type=int, default=50,
                        help='Лимит станций на каждую категорию/страну/язык (по умолчанию: 50)')
    parser.add_argument('--min-bitrate', type=int,
                        help='Минимальный битрейт (например: 128)')
    parser.add_argument('--all-stations', action='store_true',
                        help='Включить все станции, не только работающие')
    parser.add_argument('--output', default='collected_stations',
                        help='Базовое имя выходного файла (без расширения)')
    parser.add_argument('--format', choices=['json', 'csv', 'm3u', 'all'], default='all',
                        help='Формат вывода (по умолчанию: all)')
    parser.add_argument('--import-m3u',
                        help='Импорт станций из M3U плейлиста по URL')
    parser.add_argument('--quiet', action='store_true',
                        help='Минимальный вывод')
    
    args = parser.parse_args()
    
    # Настройка вывода
    if args.quiet:
        sys.stderr = open(os.devnull, 'w')
    
    collector = RadioStationCollector()
    
    # Импорт из M3U если указано
    if args.import_m3u:
        print(f"Импорт из M3U: {args.import_m3u}", file=sys.stderr)
        stations = collector.direct_url.collect_from_m3u(args.import_m3u)
        collector.collected_stations = stations
        print(f"Импортировано {len(stations)} станций", file=sys.stderr)
    else:
        # Сбор из Radio Browser
        collector.collect_all(
            categories=args.categories,
            countries=args.countries,
            languages=args.languages,
            popular_limit=args.popular,
            per_item_limit=args.per_item
        )
    
    # Фильтрация
    if not args.all_stations or args.min_bitrate:
        collector.collected_stations = collector.filter_stations(
            min_bitrate=args.min_bitrate,
            working_only=not args.all_stations
        )
        print(f"После фильтрации: {len(collector.collected_stations)} станций", file=sys.stderr)
    
    # Вывод статистики
    if not args.quiet:
        collector.print_summary()
    
    # Сохранение
    if args.format in ['json', 'all']:
        collector.save_to_json(f"{args.output}.json")
    if args.format in ['csv', 'all']:
        collector.save_to_csv(f"{args.output}.csv")
    if args.format in ['m3u', 'all']:
        collector.save_to_m3u(f"{args.output}.m3u")
    
    print("\nГотово!", file=sys.stderr)


if __name__ == "__main__":
    main()
