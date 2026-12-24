"""Подстраховка, когда панель Windows отстаёт от окна Spotify."""
import ctypes
from ctypes import wintypes

import psutil


def window_track():
    user = ctypes.windll.user32
    find = user.FindWindowExW
    find.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    find.restype = wintypes.HWND
    hwnd = None
    while hwnd := find(None, hwnd, 'Chrome_WidgetWin_1', None):
        pid = wintypes.DWORD()
        handle = wintypes.HWND(hwnd)
        if not user.GetWindowThreadProcessId(handle, ctypes.byref(pid)):
            continue
        try:
            if psutil.Process(pid.value).name().lower() != 'spotify.exe':
                continue
        except psutil.Error:
            continue
        buf = ctypes.create_unicode_buffer(512)
        user.GetWindowTextW(handle, buf, len(buf))
        artist, _, title = buf.value.partition(' - ')
        if artist.strip() and title.strip():
            return title.strip(), artist.strip()
    return None


class TrackWatch:
    """Сначала подтверждаем совпадение, затем отслеживаем смену заголовка.
    Отставшее окно не должно отменять уже полученный новый трек Windows.
    """
    def __init__(self):
        self.panel = self.confirmed = self.pending = self.override = None
        self.since = 0

    def check(self, panel, window, now):
        if panel != self.panel:
            self.__init__()
            self.panel = panel
        if not window:
            self.pending = None
            return self.override
        if window[0].casefold() == panel[0].casefold() and (
                window[1].casefold() == panel[1].casefold()
                or panel[1].casefold().startswith(window[1].casefold() + ',')):
            self.confirmed = window
            self.pending = self.override = None
        elif self.confirmed and window != self.override:
            if self.pending == window:
                self.override = window
                self.since = self.first_seen
                self.pending = None
            else:
                self.pending = window
                self.first_seen = now
        else:
            self.pending = None
        return self.override
