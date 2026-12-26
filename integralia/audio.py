"""Síntesis de sonidos y música para Integralia.

No se necesitan archivos externos: los WAV se generan con NumPy la primera vez
que se ejecuta el juego.
"""
from __future__ import annotations

import math
import random
import wave
from pathlib import Path

import numpy as np
import pygame

from . import config as C

SR = 44100


# ---------------------------------------------------------------------------
# Utilidades de síntesis
# ---------------------------------------------------------------------------
def _t(duration: float) -> np.ndarray:
    return np.linspace(0, duration, int(SR * duration), endpoint=False, dtype=np.float64)


def _env(n: int, attack: float = 0.01, release: float = 0.2, curve: float = 2.0) -> np.ndarray:
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    env = np.ones(n)
    env[:a] = np.linspace(0, 1, a)
    rel = np.linspace(1, 0, r) ** curve
    env[-r:] = np.minimum(env[-r:], rel)
    return env


def _note(
    freq: float,
    duration: float,
    *,
    amp: float = 0.25,
    wave_type: str = "sine",
    harmonics: tuple[float, ...] = (1.0, 0.35, 0.12),
    attack: float = 0.006,
    release: float | None = None,
    vibrato: float = 0.0,
    detune: float = 0.0,
) -> np.ndarray:
    t = _t(duration)
    phase = 2 * np.pi * freq * t
    if vibrato:
        phase += vibrato * np.sin(2 * np.pi * 5.2 * t)
    if wave_type == "saw":
        sig = 2 * ((freq * t) % 1.0) - 1
    elif wave_type == "square":
        sig = np.sign(np.sin(phase))
    elif wave_type == "triangle":
        sig = 2 * np.abs(2 * ((freq * t) % 1.0) - 1) - 1
    else:
        sig = np.zeros_like(t)
        for i, h in enumerate(harmonics, start=1):
            sig += h * np.sin(phase * i + i * 0.17)
        sig /= sum(harmonics)
    if detune:
        sig = sig + 0.45 * np.sin(2 * np.pi * (freq + detune) * t)
        sig /= 1.45
    rel = release if release is not None else min(duration * 0.8, 0.35)
    return amp * sig * _env(len(t), attack, rel)


def _gliss(
    f0: float,
    f1: float,
    duration: float,
    *,
    amp: float = 0.2,
    wave_type: str = "sine",
    attack: float = 0.01,
    release: float = 0.2,
) -> np.ndarray:
    n = int(SR * duration)
    t = np.linspace(0, duration, n, endpoint=False)
    freq = np.linspace(f0, f1, n) * (1 + 0.008 * np.sin(2 * np.pi * 7 * t))
    phase = 2 * np.pi * np.cumsum(freq) / SR
    if wave_type == "saw":
        sig = 2 * ((phase / (2 * np.pi)) % 1.0) - 1
    elif wave_type == "triangle":
        sig = 2 * np.abs(2 * ((phase / (2 * np.pi)) % 1.0) - 1) - 1
    else:
        sig = np.sin(phase) + 0.28 * np.sin(phase * 2) + 0.08 * np.sin(phase * 3)
        sig /= 1.36
    return amp * sig * _env(n, attack, release)


def _noise(duration: float, amp: float = 0.2, decay: float = 8.0, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(SR * duration)
    noise = rng.normal(0, 1, n)
    # Suavizado ligero para que no sea áspero.
    kernel = np.ones(6) / 6
    noise = np.convolve(noise, kernel, mode="same")
    env = np.exp(-np.linspace(0, decay, n))
    return amp * noise * env


def _mix(base: np.ndarray, sound: np.ndarray, at: float, gain: float = 1.0) -> np.ndarray:
    start = int(at * SR)
    end = start + len(sound)
    if end > len(base):
        sound = sound[: len(base) - start]
        end = len(base)
    if start < len(base):
        base[start:end] += sound * gain
    return base


def _normalize(data: np.ndarray, peak: float = 0.9) -> np.ndarray:
    mx = float(np.max(np.abs(data))) if len(data) else 0.0
    if mx > 1e-9:
        data = data / mx * peak
    return np.clip(data, -1, 1)


def _write_wav(path: Path, data: np.ndarray, stereo: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _normalize(data, 0.88)
    pcm = (data * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(2 if stereo else 1)
        fh.setsampwidth(2)
        fh.setframerate(SR)
        if stereo:
            if pcm.ndim == 1:
                pcm = np.column_stack([pcm, pcm])
            fh.writeframes(pcm.tobytes())
        else:
            fh.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Generadores
# ---------------------------------------------------------------------------
def _sfx_correct() -> np.ndarray:
    notes = [523.25, 659.25, 783.99, 1046.50]
    base = np.zeros(int(SR * 0.82))
    for i, f in enumerate(notes):
        base = _mix(base, _note(f, 0.5, amp=0.22, harmonics=(1, 0.42, 0.22, 0.09), release=0.38), i * 0.075)
    base = _mix(base, _note(1567.98, 0.5, amp=0.08, release=0.45), 0.26)
    base = _mix(base, _noise(0.12, 0.02, 18, 3), 0.22)
    return base


def _sfx_wrong() -> np.ndarray:
    base = _gliss(190, 88, 0.5, amp=0.3, wave_type="saw", release=0.3)
    base = _mix(base, _note(70, 0.4, amp=0.18, wave_type="sine"), 0.02)
    base = _mix(base, _noise(0.18, 0.05, 12, 8), 0.0)
    return np.tanh(base * 1.3) * 0.8


def _sfx_dice() -> np.ndarray:
    rng = random.Random(11)
    base = np.zeros(int(SR * 0.72))
    times = sorted(rng.uniform(0, 0.56) for _ in range(9))
    for i, at in enumerate(times):
        b = _noise(0.055 + rng.random() * 0.05, 0.18 - i * 0.008, 18, seed=i + 3)
        base = _mix(base, b, at)
    base = _mix(base, _note(130, 0.09, amp=0.07, wave_type="triangle"), 0.62)
    return base


def _sfx_move() -> np.ndarray:
    return _gliss(740, 940, 0.055, amp=0.11, release=0.03)


def _sfx_ladder() -> np.ndarray:
    base = _gliss(330, 1080, 0.62, amp=0.16, wave_type="sine", release=0.3)
    for i, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
        base = _mix(base, _note(f, 0.3, amp=0.08, release=0.25), 0.08 + i * 0.1)
    return base


def _sfx_slide() -> np.ndarray:
    base = _gliss(880, 150, 0.7, amp=0.18, wave_type="triangle", release=0.35)
    base = _mix(base, _noise(0.7, 0.025, 4, 5), 0.0)
    return base


def _sfx_life() -> np.ndarray:
    base = _note(82, 0.5, amp=0.35, wave_type="sine", release=0.4)
    base = _mix(base, _noise(0.15, 0.08, 14, 6), 0.0)
    return base


def _sfx_streak() -> np.ndarray:
    base = np.zeros(int(SR * 0.7))
    for i, f in enumerate([783.99, 987.77, 1174.66, 1567.98]):
        base = _mix(base, _note(f, 0.42, amp=0.13, release=0.35), i * 0.065)
    return base


def _sfx_reward() -> np.ndarray:
    base = _sfx_streak()
    base = _mix(base, _gliss(900, 1800, 0.35, amp=0.09, release=0.2), 0.12)
    return base


def _sfx_click() -> np.ndarray:
    return _note(1050, 0.045, amp=0.12, wave_type="sine", release=0.04)


def _sfx_win() -> np.ndarray:
    base = np.zeros(int(SR * 2.4))
    chord = [523.25, 659.25, 783.99]
    for i, f in enumerate(chord):
        base = _mix(base, _note(f, 1.4, amp=0.16, release=0.8), 0.0 + i * 0.03)
    for i, f in enumerate([1046.5, 1318.5, 1568.0, 2093.0]):
        base = _mix(base, _note(f, 0.65, amp=0.14, release=0.5), 0.45 + i * 0.12)
    base = _mix(base, _noise(0.5, 0.02, 4, 12), 0.35)
    return base


def _sfx_challenge() -> np.ndarray:
    base = _note(110, 0.8, amp=0.28, wave_type="sine", release=0.65)
    base = _mix(base, _note(164.81, 0.7, amp=0.18, release=0.55), 0.02)
    base = _mix(base, _gliss(300, 600, 0.4, amp=0.1, release=0.2), 0.08)
    return base


def _sfx_start() -> np.ndarray:
    base = _noise(0.8, 0.08, 2.6, 21)
    base = _mix(base, _gliss(180, 720, 0.8, amp=0.12, release=0.4), 0.0)
    return base


def _music_loop() -> np.ndarray:
    """Pad ambiental de 12 s que vuelve suavemente al inicio."""
    chord_dur = 3.0
    progressions = [
        [220.0, 261.63, 329.63, 392.0],   # Am7
        [174.61, 220.0, 261.63, 329.63],  # Fmaj7
        [196.0, 246.94, 293.66, 369.99],  # G
        [130.81, 196.0, 261.63, 329.63],  # C
    ]
    total = int(SR * chord_dur * len(progressions))
    left = np.zeros(total)
    right = np.zeros(total)
    rng = np.random.default_rng(4)
    for c, chord in enumerate(progressions):
        start = c * chord_dur
        for i, f in enumerate(chord):
            dur = chord_dur + 0.8
            t = _t(dur)
            env = np.minimum(1, t / 0.8) * np.minimum(1, (dur - t) / 1.2)
            env = np.clip(env, 0, 1)
            for detune, side in [(-0.6, left), (0.6, right)]:
                sig = (
                    np.sin(2 * np.pi * (f + detune) * t)
                    + 0.32 * np.sin(4 * np.pi * (f + detune) * t + 0.4)
                    + 0.1 * np.sin(6 * np.pi * (f + detune) * t + 1.1)
                )
                sig *= env * 0.045
                idx = int(start * SR)
                end = min(idx + len(sig), total)
                side[idx:end] += sig[: end - idx]
    # Pulso de arpegios suaves.
    arp_notes = [523.25, 659.25, 783.99, 987.77, 783.99, 659.25]
    for step in range(24):
        f = arp_notes[step % len(arp_notes)]
        dur = 0.55
        sig = _note(f, dur, amp=0.018, release=0.48, harmonics=(1, 0.2, 0.05))
        at = step * 0.5 + 0.25
        idx = int(at * SR)
        end = min(idx + len(sig), total)
        left[idx:end] += sig[: end - idx] * 0.9
        right[idx:end] += sig[: end - idx] * 1.05
    # Micro ruido de aire estéreo.
    air = rng.normal(0, 0.0025, total)
    kernel = np.ones(100) / 100
    air = np.convolve(air, kernel, mode="same")
    left += air
    right += air[::-1] * 0.7
    stereo = np.column_stack([left, right])
    # Fundido de 60 ms en los bordes para evitar clics.
    fade = int(0.06 * SR)
    stereo[:fade] *= np.linspace(0, 1, fade)[:, None]
    stereo[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return stereo


_SFX = {
    "correct": _sfx_correct,
    "wrong": _sfx_wrong,
    "dice": _sfx_dice,
    "move": _sfx_move,
    "ladder": _sfx_ladder,
    "slide": _sfx_slide,
    "life": _sfx_life,
    "streak": _sfx_streak,
    "reward": _sfx_reward,
    "click": _sfx_click,
    "win": _sfx_win,
    "challenge": _sfx_challenge,
    "start": _sfx_start,
}


def ensure_audio_assets(force: bool = False) -> None:
    for name, fn in _SFX.items():
        path = C.AUDIO_DIR / f"{name}.wav"
        if force or not path.exists():
            _write_wav(path, fn())
    music_path = C.AUDIO_DIR / "ambient.wav"
    if force or not music_path.exists():
        _write_wav(music_path, _music_loop(), stereo=True)


class SoundManager:
    def __init__(self, sound_enabled: bool = True, music_enabled: bool = True) -> None:
        self.sound_enabled = sound_enabled
        self.music_enabled = music_enabled
        self.available = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.music: pygame.mixer.Sound | None = None
        self.music_channel: pygame.mixer.Channel | None = None
        self._volumes = {
            "correct": 0.75,
            "wrong": 0.7,
            "dice": 0.65,
            "move": 0.28,
            "ladder": 0.7,
            "slide": 0.7,
            "life": 0.8,
            "streak": 0.65,
            "reward": 0.7,
            "click": 0.3,
            "win": 0.8,
            "challenge": 0.65,
            "start": 0.55,
        }
        try:
            ensure_audio_assets()
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(24)
            for name in _SFX:
                path = C.AUDIO_DIR / f"{name}.wav"
                if path.exists():
                    self.sounds[name] = pygame.mixer.Sound(str(path))
            music_path = C.AUDIO_DIR / "ambient.wav"
            if music_path.exists():
                self.music = pygame.mixer.Sound(str(music_path))
            self.available = True
            self.music_channel = pygame.mixer.Channel(0)
            if self.music and self.music_enabled:
                self.music_channel.play(self.music, loops=-1)
                self.music_channel.set_volume(0.22)
        except Exception:
            self.available = False

    def play(self, name: str, volume: float | None = None) -> None:
        if not self.available or not self.sound_enabled:
            return
        sound = self.sounds.get(name)
        if sound is not None:
            try:
                sound.set_volume(self._volumes.get(name, 0.6) * (volume if volume is not None else 1.0))
                sound.play()
            except Exception:
                pass

    def set_sound_enabled(self, enabled: bool) -> None:
        self.sound_enabled = enabled

    def set_music_enabled(self, enabled: bool) -> None:
        self.music_enabled = enabled
        if not self.available or not self.music_channel or not self.music:
            return
        if enabled:
            if not self.music_channel.get_busy():
                self.music_channel.play(self.music, loops=-1)
            self.music_channel.unpause()
            self.music_channel.set_volume(0.22)
        else:
            self.music_channel.pause()

    def shutdown(self) -> None:
        if self.available:
            try:
                pygame.mixer.stop()
            except Exception:
                pass
