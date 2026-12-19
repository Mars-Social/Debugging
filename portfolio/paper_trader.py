import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger("DebuggingCore")
PORTFOLIO_FILE = Path("portfolio/portfolio_state.json")


class PaperTrader:
    def __init__(
        self,
        initial_balance: float = 100000.0,
        state_file: Path = PORTFOLIO_FILE,
    ):
        self.initial_balance = float(initial_balance)
        self.state_file = Path(state_file)
        self.balance: float = self.initial_balance
        self.positions: List[Dict[str, Any]] = []
        self._next_id: int = 1
        self.load_state()

    def _recompute_next_id(self) -> None:
        max_existing = 0
        for p in self.positions:
            try:
                pid = int(p.get("id", 0))
                if pid > max_existing:
                    max_existing = pid
            except (TypeError, ValueError):
                continue
        self._next_id = max(self._next_id, max_existing + 1)

    def load_state(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.state_file.exists():
            return

        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict):
                raw_balance = data.get("balance", self.initial_balance)
                self.balance = float(raw_balance)
                raw_positions = data.get("positions", [])
                self.positions = raw_positions if isinstance(raw_positions, list) else []
                saved_next_id = data.get("next_id", 1)
                try:
                    self._next_id = max(1, int(saved_next_id))
                except (TypeError, ValueError):
                    self._next_id = 1
                self._recompute_next_id()
                logger.info("Gjendja e portofolit u ngarkua me sukses nga skedari lokal.")
        except Exception as e:
            logger.error(f"Gabim gjatë leximit të gjendjes së portofolit: {e}")

    def save_state(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self._recompute_next_id()
        payload = {
            "balance": round(float(self.balance), 4),
            "next_id": self._next_id,
            "positions": self.positions,
        }
        tmp_path = self.state_file.with_suffix(self.state_file.suffix + ".tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=4, ensure_ascii=False)
            os.replace(tmp_path, self.state_file)
        except Exception as e:
            logger.error(f"Gabim gjatë ruajtjes së portofolit: {e}")
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def open_position(
        self,
        symbol: str,
        side: str,
        entry_price: float,
        amount_usd: float,
        sl: float,
        tp: float,
        leverage: float = 1.0
    ) -> str:
        clean_symbol = str(symbol or "").upper().strip()
        clean_side = str(side or "").upper().strip()

        if not clean_symbol:
            return "Simboli nuk mund të jetë bosh."
        if clean_side not in ("LONG", "SHORT"):
            return "Drejtimi duhet të jetë LONG ose SHORT."

        entry_val = float(entry_price)
        amount_val = float(amount_usd)
        sl_val = float(sl)
        tp_val = float(tp)

        if entry_val <= 0:
            return "Çmimi i hyrjes duhet të jetë më i madh se 0."
        if amount_val <= 0:
            return "Vlera në USD duhet të jetë më e madhe se 0."
        if amount_val > self.balance:
            return (
                f"Balancë e pamjaftueshme! Balanca aktuale: ${self.balance:,.2f}, "
                f"Kërkohet: ${amount_val:,.2f}"
            )

        self.balance -= amount_val
        self._recompute_next_id()
        position_id = self._next_id
        self._next_id += 1

        position: Dict[str, Any] = {
            "id": position_id,
            "symbol": clean_symbol,
            "side": clean_side,
            "entry_price": entry_val,
            "amount_usd": amount_val,
            "stop_loss": sl_val,
            "take_profit": tp_val,
            "leverage": float(leverage),
        }
        self.positions.append(position)
        self.save_state()
        return (
            f"Pozicioni u hap me sukses! [ID: {position_id}] | {clean_side} {clean_symbol} "
            f"@ ${entry_val:,.2f} | Vlera: ${amount_val:,.2f}"
        )

    def close_position(self, position_id: int, exit_price: float) -> str:
        try:
            target_id = int(position_id)
            exit_val = float(exit_price)
        except (TypeError, ValueError):
            return "ID e pozicionit ose çmimi i daljes nuk është i vlefshëm."

        if exit_val <= 0:
            return "Çmimi i daljes duhet të jetë më i madh se 0."

        target_pos = None
        for p in self.positions:
            if p.get("id") == target_id:
                target_pos = p
                break

        if not target_pos:
            return f"Pozicioni me ID {target_id} nuk u gjet ose nuk ekziston."

        self.positions.remove(target_pos)

        entry = float(target_pos["entry_price"])
        amount = float(target_pos["amount_usd"])
        side = str(target_pos["side"]).upper()

        if entry <= 0:
            return f"Çmimi i hyrjes i pavlefshëm për pozicionin [ID: {target_id}]."

        if side == "LONG":
            pnl_percentage = (exit_val - entry) / entry
            pnl_percentage *= float(target_pos.get("leverage", 1.0))
        else:
            pnl_percentage = (entry - exit_val) / entry
            pnl_percentage *= float(target_pos.get("leverage", 1.0))

        pnl_usd = amount * pnl_percentage
        returned_balance = max(0.0, amount + pnl_usd)
        self.balance = max(0.0, self.balance + returned_balance)
        self.save_state()

        return (
            f"Pozicioni [ID: {target_id}] u mbyll.\n"
            f"  - Çmimi i Daljes: ${exit_val:,.2f}\n"
            f"  - PnL: ${pnl_usd:+,.2f} ({pnl_percentage * 100:+.2f}%)\n"
            f"  - Balanca e Re: ${self.balance:,.2f}"
        )

    def get_portfolio_status(self) -> str:
        status = "\n=== GJENDJA E PORTOFOLIT (PAPER TRADING) ===\n"
        status += f"Balanca e Disponueshme: ${self.balance:,.2f}\n"
        status += f"Pozicione të Hapura: {len(self.positions)}\n"
        if self.positions:
            status += "Lista e Pozicioneve:\n"
            for p in self.positions:
                status += (
                    f"  - [ID: {p['id']}] {p['side']} {p['symbol']} | "
                    f"Hyrja: ${float(p['entry_price']):,.2f} | Vlera: ${float(p['amount_usd']):,.2f} | "
                    f"SL: ${float(p['stop_loss']):,.2f} | TP: ${float(p['take_profit']):,.2f}\n"
                )
        status += "--------------------------------------------"
        return status
