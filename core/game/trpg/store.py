# -*- coding: utf-8 -*-
"""AI TRPG のキャラシート保存（ユーザー×テーマパック単位、JSON ファイル）。

game_restore と同じ流儀: メモリ主体、tmp→replace の原子差し替え、
壊れたファイルでも起動を止めない。シートはセッションをまたいで残る。
"""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
from pathlib import Path

from core.support import data_paths

logger = logging.getLogger(__name__)

_DEFAULT_PATH = data_paths.data_path("trpg_characters.json")


def default_path() -> Path:
    return Path(os.environ.get("TRPG_CHARACTERS_PATH") or _DEFAULT_PATH)


class CharacterStore:
    def __init__(self, path: Path | str | None = None):
        self._path = Path(path) if path is not None else default_path()
        self._lock = threading.RLock()
        self._data: dict[str, dict] = self._load()

    def _load(self) -> dict[str, dict]:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except Exception:
            logger.exception("trpg store: キャラシートの読み込みに失敗しました。空から始めます")
            return {}
        if not isinstance(raw, dict):
            return {}
        return {str(k): v for k, v in raw.items() if isinstance(v, dict)}

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(self._path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._path)
        except Exception:
            logger.exception("trpg store: キャラシートの保存に失敗しました")

    @staticmethod
    def _key(user_id: int, pack_id: str) -> str:
        return f"{int(user_id)}:{pack_id}"

    def get(self, user_id: int, pack_id: str) -> dict | None:
        with self._lock:
            value = self._data.get(self._key(user_id, pack_id))
            return copy.deepcopy(value) if isinstance(value, dict) else None

    def put(self, user_id: int, character: dict) -> None:
        with self._lock:
            self._data[self._key(user_id, character["pack_id"])] = copy.deepcopy(character)
            self._save()

    def delete(self, user_id: int, pack_id: str) -> bool:
        with self._lock:
            key = self._key(user_id, pack_id)
            if key not in self._data:
                return False
            del self._data[key]
            self._save()
            return True


_store: CharacterStore | None = None
_store_lock = threading.Lock()


def get_store() -> CharacterStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = CharacterStore()
        return _store


def reset_store(path: Path | str | None = None) -> CharacterStore:
    global _store
    with _store_lock:
        _store = CharacterStore(path)
        return _store
