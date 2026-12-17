"""Persist scheduled trading state across processes on the same machine."""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class TradingState:
    def __init__(self, directory, mode, profiles):
        if mode not in {"paper", "live"}:
            raise ValueError(f"지원하지 않는 거래 모드: {mode}")
        self.directory = Path(directory)
        self.path = self.directory / f"{mode}.json"
        self.lock_path = self.directory / f"{mode}.lock.sqlite3"
        self.account_ids = {market: profile["account_id"] for market, profile in profiles.items()}
        self.data = {}

    @contextmanager
    def lock(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.lock_path, timeout=0)) as connection:
            try:
                connection.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                    raise
                raise RuntimeError(f"거래가 이미 실행 중입니다: {self.lock_path}") from exc
            yield

    def load(self):
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.data = {}
        if not isinstance(self.data, dict):
            raise ValueError(f"잘못된 거래 상태 파일: {self.path}")
        if not isinstance(self.pending_orders, list):
            raise ValueError(f"잘못된 미확인 주문 목록: {self.path}")

    def save(self):
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        temp.replace(self.path)

    def account(self, market):
        return self.data.setdefault("accounts", {}).setdefault(market, {}).setdefault(self.account_ids[market], {})

    @property
    def pending_orders(self):
        return self.data.get("pending_orders", [])

    def begin_order(self, signal, quantity):
        self.data.setdefault("pending_orders", []).append(
            {
                "market": signal["market"], "account_id": self.account_ids[signal["market"]],
                "ticker": signal["ticker"], "action": signal.get("action", "BUY"), "quantity": quantity,
                "timestamp": signal.get("timestamp"),
            }
        )
        self.save()

    def finish_orders(self):
        del self.data["pending_orders"]
        self.save()
