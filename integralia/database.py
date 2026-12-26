"""Base de datos documental local (NoSQL) y autenticación.

El almacenamiento es un archivo JSON con documentos de usuario. No se usa SQL.
Las contraseñas se guardan con PBKDF2-HMAC-SHA256, sal aleatoria e iteraciones.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import sys
import tempfile
import threading
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config as C

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,16}$")
PBKDF2_ITERATIONS = 260_000


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _is_web() -> bool:
    """True al ejecutar en el navegador mediante Pyodide."""
    return sys.platform == "emscripten"


def _web_read(key: str) -> dict[str, Any] | None:
    """Lee un documento desde localStorage del navegador."""
    try:
        import js

        raw = js.localStorage.getItem(key)
        if not raw:
            return None
        data = json.loads(str(raw))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _web_write(key: str, data: dict[str, Any]) -> bool:
    """Guarda un documento en localStorage; devuelve True si funcionó."""
    try:
        import js

        js.localStorage.setItem(key, json.dumps(data, ensure_ascii=False))
        return True
    except Exception:
        return False


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _default_stats() -> dict[str, Any]:
    return {
        "games": 0,
        "wins": 0,
        "best_position": C.START_POSITION,
        "correct": 0,
        "wrong": 0,
        "questions": 0,
        "best_streak": 0,
        "ladders": 0,
        "slides": 0,
        "play_seconds": 0,
    }


def _default_user(username: str, avatar: str) -> dict[str, Any]:
    return {
        "username": username,
        "display_name": username,
        "avatar": avatar,
        "password": {},
        "created_at": utc_now(),
        "last_login": utc_now(),
        "stats": _default_stats(),
        "last_run": {
            "position": C.START_POSITION,
            "lives": C.START_LIVES,
            "streak": 0,
            "updated_at": utc_now(),
        },
        "history": [],
        "achievements": [],
    }


class DocumentDB:
    """Almacén de documentos JSON con escritura atómica y bloqueo."""

    def __init__(self, path: Path = C.DB_PATH) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        self.data: dict[str, Any] = {
            "format": "integralia-nosql",
            "version": 1,
            "created_at": utc_now(),
            "users": {},
        }
        self._load()

    # -- Persistencia -------------------------------------------------------
    def _load(self) -> None:
        if _is_web():
            data = _web_read("integralia_web_db_v1")
            if data and isinstance(data.get("users"), dict):
                self.data = data
            else:
                self.save()
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.save()
            return
        try:
            with self.path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or not isinstance(data.get("users"), dict):
                raise ValueError("Formato inesperado")
            self.data = data
        except Exception:
            # Respaldo del archivo dañado y arranque limpio.
            try:
                shutil.copy2(self.path, self.path.with_suffix(".corrupt.json"))
            except OSError:
                pass
            self.data = {
                "format": "integralia-nosql",
                "version": 1,
                "created_at": utc_now(),
                "users": {},
            }
            self.save()

    def save(self) -> None:
        with self._lock:
            if _is_web():
                _web_write("integralia_web_db_v1", self.data)
                return
            _atomic_write_json(self.path, self.data)

    # -- Usuarios -----------------------------------------------------------
    @staticmethod
    def normalize(username: str) -> str:
        return username.strip().lower()

    def get_user(self, username: str) -> dict[str, Any] | None:
        with self._lock:
            user = self.data["users"].get(self.normalize(username))
            return deepcopy(user) if user else None

    def user_exists(self, username: str) -> bool:
        return self.normalize(username) in self.data["users"]

    def create_user(
        self, username: str, password: str, avatar: str = "nova"
    ) -> tuple[dict[str, Any] | None, str | None]:
        username = username.strip()
        if not USERNAME_RE.match(username):
            return None, "Usa de 3 a 16 caracteres: letras, números o guion bajo."
        if len(password) < 6:
            return None, "La contraseña debe tener al menos 6 caracteres."
        if len(password) > 72:
            return None, "La contraseña es demasiado larga."
        if avatar not in C.AVATAR_BY_ID:
            avatar = C.AVATARS[0]["id"]
        key = self.normalize(username)
        with self._lock:
            if key in self.data["users"]:
                return None, "Ese nombre de usuario ya está registrado."
            salt = os.urandom(16)
            digest = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
            )
            doc = _default_user(username, avatar)
            doc["password"] = {
                "algo": "pbkdf2_sha256",
                "salt": salt.hex(),
                "hash": digest.hex(),
                "iterations": PBKDF2_ITERATIONS,
            }
            self.data["users"][key] = doc
            self.save()
            return deepcopy(doc), None

    def authenticate(self, username: str, password: str) -> tuple[dict[str, Any] | None, str | None]:
        key = self.normalize(username)
        with self._lock:
            doc = self.data["users"].get(key)
            if not doc:
                return None, "No existe una cuenta con ese usuario."
            cred = doc.get("password", {})
            try:
                salt = bytes.fromhex(cred.get("salt", ""))
                expected = bytes.fromhex(cred.get("hash", ""))
                iterations = int(cred.get("iterations", PBKDF2_ITERATIONS))
            except (ValueError, TypeError):
                return None, "La cuenta tiene credenciales inválidas."
            digest = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, iterations
            )
            if not hmac.compare_digest(digest, expected):
                return None, "Contraseña incorrecta."
            doc["last_login"] = utc_now()
            self.save()
            return deepcopy(doc), None

    def set_avatar(self, username: str, avatar: str) -> bool:
        if avatar not in C.AVATAR_BY_ID:
            return False
        with self._lock:
            doc = self._get_mutable(username)
            if not doc:
                return False
            doc["avatar"] = avatar
            self.save()
            return True

    def public_user(self, user: dict[str, Any]) -> dict[str, Any]:
        public = deepcopy(user)
        public.pop("password", None)
        public.setdefault("stats", _default_stats())
        public.setdefault("history", [])
        public.setdefault("last_run", {})
        return public

    def list_users(self) -> list[dict[str, Any]]:
        with self._lock:
            users = [deepcopy(u) for u in self.data["users"].values()]
        users.sort(key=lambda u: u.get("created_at", ""))
        return users

    def leaderboard(self, limit: int = 8) -> list[dict[str, Any]]:
        users = self.list_users()

        def key(u: dict[str, Any]) -> tuple:
            s = u.get("stats", {})
            q = max(1, s.get("questions", 0))
            acc = s.get("correct", 0) / q
            return (s.get("wins", 0), s.get("best_position", 0), acc, s.get("correct", 0))

        users.sort(key=key, reverse=True)
        return users[:limit]

    # -- Progreso -----------------------------------------------------------
    def _get_mutable(self, username: str) -> dict[str, Any] | None:
        return self.data["users"].get(self.normalize(username))

    def record_answer(
        self,
        username: str,
        correct: bool,
        position: int,
        streak: int,
    ) -> None:
        if not username:
            return
        with self._lock:
            doc = self._get_mutable(username)
            if not doc:
                return
            stats = doc.setdefault("stats", _default_stats())
            stats["questions"] = stats.get("questions", 0) + 1
            if correct:
                stats["correct"] = stats.get("correct", 0) + 1
                stats["best_streak"] = max(stats.get("best_streak", 0), streak)
            else:
                stats["wrong"] = stats.get("wrong", 0) + 1
            stats["best_position"] = max(stats.get("best_position", 1), position)
            doc["last_run"] = {
                "position": position,
                "lives": doc.get("last_run", {}).get("lives", C.START_LIVES),
                "streak": streak,
                "updated_at": utc_now(),
            }
            self.save()

    def update_run(self, username: str, position: int, lives: int, streak: int) -> None:
        if not username:
            return
        with self._lock:
            doc = self._get_mutable(username)
            if not doc:
                return
            doc["last_run"] = {
                "position": position,
                "lives": lives,
                "streak": streak,
                "updated_at": utc_now(),
            }
            stats = doc.setdefault("stats", _default_stats())
            stats["best_position"] = max(stats.get("best_position", 1), position)
            self.save()

    def bump_stat(self, username: str, key: str, amount: int = 1) -> None:
        if not username:
            return
        with self._lock:
            doc = self._get_mutable(username)
            if not doc:
                return
            stats = doc.setdefault("stats", _default_stats())
            stats[key] = stats.get(key, 0) + amount
            self.save()

    def record_match(
        self,
        username: str,
        *,
        result: str,
        rank: int,
        position: int,
        correct: int,
        wrong: int,
        duration: float,
        players: int,
        mode: str = "local",
    ) -> None:
        if not username:
            return
        with self._lock:
            doc = self._get_mutable(username)
            if not doc:
                return
            # correct/wrong/questions ya se contabilizan respuesta a respuesta en
            # record_answer(); aquí solo cerramos la partida para no duplicar.
            stats = doc.setdefault("stats", _default_stats())
            stats["games"] = stats.get("games", 0) + 1
            if result == "win":
                stats["wins"] = stats.get("wins", 0) + 1
            stats["best_position"] = max(stats.get("best_position", 1), position)
            stats["play_seconds"] = stats.get("play_seconds", 0) + int(duration)
            entry = {
                "date": utc_now(),
                "mode": mode,
                "players": players,
                "rank": rank,
                "position": position,
                "correct": correct,
                "wrong": wrong,
                "duration": int(duration),
                "result": result,
            }
            history = doc.setdefault("history", [])
            history.insert(0, entry)
            del history[24:]
            self.save()

    def unlock_achievement(self, username: str, achievement_id: str) -> bool:
        if not username:
            return False
        with self._lock:
            doc = self._get_mutable(username)
            if not doc:
                return False
            achievements = doc.setdefault("achievements", [])
            if achievement_id in achievements:
                return False
            achievements.append(achievement_id)
            self.save()
            return True


class SettingsStore:
    """Preferencias locales (sonido, música, etc.)."""

    def __init__(self, path: Path = C.SETTINGS_PATH) -> None:
        self.path = Path(path)
        self.data = {"sound": True, "music": True}
        self._load()

    def _load(self) -> None:
        if _is_web():
            data = _web_read("integralia_web_settings_v1")
        else:
            if not self.path.exists():
                self.save()
                return
            try:
                with self.path.open("r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except Exception:
                data = None
        if isinstance(data, dict):
            self.data.update(
                {
                    "sound": bool(data.get("sound", True)),
                    "music": bool(data.get("music", True)),
                }
            )

    def save(self) -> None:
        if _is_web():
            _web_write("integralia_web_settings_v1", self.data)
            return
        try:
            _atomic_write_json(self.path, self.data)
        except Exception:
            pass

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()
