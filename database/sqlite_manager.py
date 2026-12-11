import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("DebuggingDatabase")


class SQLiteManager:
    def __init__(self, db_path: str = "database/debugging_terminal.db"):
        self.db_path = Path(db_path)
        logger.info(f"Initializing ACID-compliant Local Database at {self.db_path}...")
        self._ensure_database_directory()
        self.init_tables()

    def _ensure_database_directory(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self.db_path,
            timeout=15.0,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def init_tables(self) -> None:
        conn = self.get_connection()
        try:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    order_type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    price REAL,
                    status TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ai_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    analysis_text TEXT NOT NULL,
                    signal TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            logger.info("Tabelat e bazës së të dhënave u inicializuan me sukses.")
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Gabim gjatë inicializimit të tabelave: {e}")
            raise
        finally:
            conn.close()

    def save_trade(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: float,
        price: Optional[float],
        status: str,
    ) -> int:
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO trades (symbol, side, order_type, amount, price, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol.strip().upper(),
                    side.strip().upper(),
                    order_type.strip().upper(),
                    float(amount),
                    float(price) if price is not None else None,
                    status.strip().upper(),
                ),
            )
            conn.commit()
            trade_id = int(cursor.lastrowid)
            logger.info(f"Tregtia u ruajt në SQLite: {symbol} - {side} (ID={trade_id})")
            return trade_id
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Gabim gjatë ruajtjes së tregtisë për {symbol}: {e}")
            raise
        finally:
            conn.close()

    def get_trades(self, limit: int = 50) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, symbol, side, order_type, amount, price, status, timestamp
                FROM trades
                ORDER BY id DESC
                LIMIT ?
                """,
                (safe_limit,),
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def save_ai_log(self, symbol: str, analysis_text: str, signal: str) -> int:
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO ai_logs (symbol, analysis_text, signal)
                VALUES (?, ?, ?)
                """,
                (symbol.strip().upper(), analysis_text.strip(), signal.strip().upper()),
            )
            conn.commit()
            return int(cursor.lastrowid)
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Gabim gjatë ruajtjes së logut AI për {symbol}: {e}")
            raise
        finally:
            conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    db = SQLiteManager()
