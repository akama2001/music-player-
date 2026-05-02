"""
Ядро воспроизведения на базе VLC
"""
import vlc
import threading
import time
from typing import Optional, Callable
from dataclasses import dataclass
from enum import Enum


class PlaybackState(Enum):
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


@dataclass
class TrackInfo:
    title: str = ""
    artist: str = ""
    genre: str = ""
    url: str = ""
    duration: int = 0
    is_live: bool = True


class VLCPlayer:
    """Управляемый обёртка над VLC для стримингового радио"""
    
    def __init__(self):
        self._instance: Optional[vlc.Instance] = None
        self._media_player: Optional[vlc.MediaPlayer] = None
        self._state = PlaybackState.STOPPED
        self._volume = 70
        self._track_info = TrackInfo()
        self._metadata_callbacks: list[Callable] = []
        self._state_callbacks: list[Callable] = []
        self._monitor_thread: Optional[threading.Thread] = None
        self._monitoring = False
        self._current_url: str = ""
        
        self._init_vlc()
    
    def _init_vlc(self):
        """Инициализация VLC с оптимизированными параметрами для получения метаданных"""
        # Simplified options to avoid stack buffer issues
        options = [
            "--no-video",
            "--quiet",
            "--no-snapshot-preview",
            "--network-caching=3000",
            "--live-caching=3000",
            "--file-caching=3000",
        ]
        
        try:
            self._instance = vlc.Instance(*options)
            if not self._instance:
                raise RuntimeError("Failed to create VLC instance")
            self._media_player = self._instance.media_player_new()
            if not self._media_player:
                raise RuntimeError("Failed to create VLC media player")
            self._media_player.audio_set_volume(self._volume)
        except Exception as e:
            print(f"Ошибка инициализации VLC: {e}")
            raise
    
    @property
    def state(self) -> PlaybackState:
        return self._state
    
    @property
    def volume(self) -> int:
        return self._volume
    
    @property
    def track_info(self) -> TrackInfo:
        return self._track_info
    
    @property
    def is_playing(self) -> bool:
        return self._state == PlaybackState.PLAYING
    
    def set_volume(self, volume: int):
        """Установка громкости (0-100)"""
        self._volume = max(0, min(100, volume))
        if self._media_player:
            self._media_player.audio_set_volume(self._volume)
    
    def play(self, url: str):
        """Начать воспроизведение потока"""
        if not self._media_player:
            return
        
        self._current_url = url
        media = self._instance.media_new(url)
        self._media_player.set_media(media)
        self._media_player.play()
        
        # Запуск мониторинга метаданных
        self._start_monitoring()
    
    def pause(self):
        """Пауза"""
        if self._media_player:
            self._media_player.pause()
            self._update_state()
    
    def resume(self):
        """Продолжить воспроизведение"""
        if self._media_player:
            self._media_player.play()
            self._update_state()
    
    def stop(self):
        """Остановить воспроизведение"""
        if self._media_player:
            self._media_player.stop()
            self._stop_monitoring()
            self._state = PlaybackState.STOPPED
            self._notify_state_change()
    
    def next_track(self, url: str):
        """Переключить на следующий трек"""
        self.play(url)
    
    def _update_state(self):
        """Обновление состояния воспроизведения"""
        if not self._media_player:
            return
        
        player_state = self._media_player.get_state()
        old_state = self._state
        
        if player_state in (vlc.State.Playing,):
            self._state = PlaybackState.PLAYING
        elif player_state in (vlc.State.Paused,):
            self._state = PlaybackState.PAUSED
        elif player_state in (vlc.State.Ended, vlc.State.Error):
            self._state = PlaybackState.STOPPED
            self._stop_monitoring()
        else:
            self._state = PlaybackState.STOPPED
        
        if old_state != self._state:
            self._notify_state_change()
    
    def _update_metadata(self):
        """Обновление метаданных текущего трека из аудиопотока"""
        if not self._media_player:
            return
        
        old_title = self._track_info.title
        old_artist = self._track_info.artist
        
        title = ""
        artist = ""
        genre = ""
        
        try:
            media = self._media_player.get_media()
            if media:
                # Способ 1: Получение метаданных из media объекта
                now_playing = media.get_meta(vlc.Meta.NowPlaying)
                if now_playing and len(now_playing) > 0:
                    title = now_playing.replace('\ufeff', '').strip()
                
                if not title:
                    title = (media.get_meta(vlc.Meta.Title) or "").replace('\ufeff', '').strip()
                
                artist = (media.get_meta(vlc.Meta.Artist) or "").replace('\ufeff', '').strip()
                genre = (media.get_meta(vlc.Meta.Genre) or "").replace('\ufeff', '').strip()
                
                # Способ 2: Пробуем получить из media player напрямую
                if not title:
                    try:
                        mp_now_playing = self._media_player.get_meta(vlc.Meta.NowPlaying)
                        if mp_now_playing:
                            title = mp_now_playing.replace('\ufeff', '').strip()
                    except:
                        pass
                
                # Парсим "Artist - Title" если нужно
                if title and " - " in title:
                    parts = title.split(" - ", 1)
                    if len(parts) == 2 and len(parts[0]) > 0 and len(parts[1]) > 0:
                        if not artist:
                            artist = parts[0].strip()
                            title = parts[1].strip()
                
                # Обновляем только если есть данные
                if title or artist:
                    self._track_info = TrackInfo(
                        title=title,
                        artist=artist,
                        genre=genre,
                        url=self._current_url,
                        is_live=True
                    )
                    
                    # Уведомление об изменении метаданных
                    if title != old_title or artist != old_artist:
                        self._notify_metadata_change()
                    return
        
        except Exception as e:
            pass  # Игнорируем ошибки метаданных
    
    def _start_monitoring(self):
        """Запуск потока мониторинга"""
        self._stop_monitoring()
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self._monitor_thread.start()
    
    def _stop_monitoring(self):
        """Остановка потока мониторинга"""
        self._monitoring = False
        # Don't join if we're in the monitor thread (would cause RuntimeError)
        if self._monitor_thread and self._monitor_thread.is_alive() and \
           self._monitor_thread != threading.current_thread():
            self._monitor_thread.join(timeout=2.0)
            self._monitor_thread = None
    
    def _monitor_loop(self):
        """Цикл мониторинга состояния и метаданных"""
        while self._monitoring:
            self._update_state()
            self._update_metadata()
            time.sleep(1.0)  # Обновление каждую секунду
    
    def _notify_state_change(self):
        """Уведомление о изменении состояния"""
        for callback in self._state_callbacks:
            try:
                callback(self._state)
            except Exception as e:
                print(f"Ошибка в callback состояния: {e}")
    
    def _notify_metadata_change(self):
        """Уведомление об изменении метаданных"""
        for callback in self._metadata_callbacks:
            try:
                callback(self._track_info)
            except Exception as e:
                print(f"Ошибка в callback метаданных: {e}")
    
    def on_state_change(self, callback: Callable):
        """Подписка на изменение состояния"""
        self._state_callbacks.append(callback)
    
    def on_metadata_change(self, callback: Callable):
        """Подписка на изменение метаданных"""
        self._metadata_callbacks.append(callback)
