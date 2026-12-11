import logging
import sqlite3
from typing import Any, Dict, List, Optional

from database.sqlite_manager import SQLiteManager

logger = logging.getLogger("DebuggingModels")


class DatabaseModels:
    def __init__(self, db_manager: Optional[SQLiteManager] = None):
        self.db_manager = db_manager or SQLiteManager()
        logger.info("Initializing Object-Relational Mapping & Data Models...")
        self._ensure_advanced_tables()

    def _ensure_advanced_tables(self) -> None:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS portfolio (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    asset TEXT NOT NULL UNIQUE,
                    balance REAL NOT NULL CHECK (balance >= 0),
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            logger.info("Tabelat e avancuara të modeleve u verifikuan me sukses.")
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Gabim gjatë krijimit të tabelave në SQLite: {e}")
            raise
        finally:
            conn.close()

    def update_portfolio_balance(self, asset: str, balance: float) -> None:
        normalized_asset = asset.strip().upper()
        if not normalized_asset:
            raise ValueError("Emri i asetit nuk mund të jetë bosh.")

        numeric_balance = float(balance)
        if numeric_balance < 0:
            raise ValueError(f"Balanca për {normalized_asset} nuk mund të jetë negative: {numeric_balance}")

        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO portfolio (asset, balance, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(asset) DO UPDATE SET
                    balance = excluded.balance,
                    updated_at = CURRENT_TIMESTAMP
            """, (normalized_asset, numeric_balance))
            conn.commit()
            logger.info(f"Portofoli u përditësuar: {normalized_asset} -> {numeric_balance}")
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Gabim gjatë përditësimit të portofolit për {normalized_asset}: {e}")
            raise
        finally:
            conn.close()

    def get_portfolio(self) -> List[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, asset, balance, updated_at
                FROM portfolio
                ORDER BY asset ASC
            """)
            rows = cursor.fetchall()
            return [
                {
                    "id": row[0],
                    "asset": row[1],
                    "balance": float(row[2]),
                    "updated_at": row[3],
                }
                for row in rows
            ]
        finally:
            conn.close()

    def set_setting(self, key: str, value: str) -> None:
        clean_key = key.strip()
        if not clean_key:
            raise ValueError("Çelësi i cilësimit nuk mund të jetë bosh.")

        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_settings (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
            """, (clean_key, str(value)))
            conn.commit()
            logger.info(f"Cilësimi u ruajt: {clean_key}")
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Gabim gjatë ruajtjes së cilësimit '{clean_key}': {e}")
            raise
        finally:
            conn.close()

    def get_setting(self, key: str, default: Optional[str] = None) -> Optional[str]:
        clean_key = key.strip()
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM user_settings WHERE key = ?", (clean_key,))
            row = cursor.fetchone()
            return row[0] if row else default
        finally:
            conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    models = DatabaseModels()
    models.update_portfolio_balance("USDT", 10000.0)
