import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Tuple

import matplotlib

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
import mplfinance as mpf
import pandas as pd

# Sigurohemi që të lexojë modulet e projektit
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    import ccxt
    from intelligence.rag_pipeline import RAGPipeline
    from intelligence.reasoning_engine import ReasoningEngine
    from intelligence.vector_store import VectorStore
    from portfolio.paper_trader import PaperTrader
except ImportError as e:
    print(f"Gabim gjatë importimit të moduleve: {e}")


class DebuggingEnterpriseUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Debugging Enterprise - Desktop UI")
        self.root.geometry("1150x850")

        self.bg_color = "#122625"
        self.fg_color = "#ffffff"
        self.accent_color = "#20b2aa"
        self.box_bg = "#1b3534"
        self.mint_glow = "#48d1cc"

        self.root.configure(bg=self.bg_color)

        self.canvas: Optional[FigureCanvasTkAgg] = None
        self._is_closing = False
        self._fetch_lock = threading.Lock()
        self._refresh_job: Optional[str] = None

        self.rag: Optional[RAGPipeline] = None
        self.reasoning: Optional[ReasoningEngine] = None
        self.trader: Optional[PaperTrader] = None
        self.exchange: Optional[Any] = None

        self.init_backend_systems()
        self.create_widgets()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        initial_symbol = self.symbol_entry.get().strip().upper() or "BTC/USDT"
        self.request_chart_update(initial_symbol)
        self.start_realtime_updates()

    def init_backend_systems(self) -> None:
        try:
            docs_dir = os.path.join(BASE_DIR, "knowledge_base", "raw_documents")
            persist_dir = os.path.join(BASE_DIR, "knowledge_base", "processed_chunks")
            vector_store = VectorStore(docs_dir=docs_dir, persist_dir=persist_dir)
            self.rag = RAGPipeline(vector_store=vector_store)
            self.reasoning = ReasoningEngine(self.rag)
            state_file = os.path.join(BASE_DIR, "portfolio", "portfolio_state.json")
            self.trader = PaperTrader(state_file=state_file)
            self.exchange = ccxt.binance({"enableRateLimit": True})
        except Exception as e:
            print(f"Gabim në inicimin e backend: {e}")

    def create_widgets(self) -> None:
        title_label = tk.Label(
            self.root,
            text="Debugging Intelligence Hub",
            font=("Georgia", 16, "bold"),
            bg=self.bg_color,
            fg=self.mint_glow,
        )
        title_label.pack(pady=8)

        control_frame = tk.Frame(self.root, bg=self.bg_color)
        control_frame.pack(pady=5)

        tk.Label(
            control_frame,
            text="Simboli:",
            bg=self.bg_color,
            fg=self.fg_color,
            font=("Arial", 10, "bold"),
        ).pack(side=tk.LEFT, padx=5)
        self.symbol_entry = tk.Entry(
            control_frame,
            font=("Arial", 11),
            width=12,
            bg=self.box_bg,
            fg=self.fg_color,
            insertbackground=self.fg_color,
        )
        self.symbol_entry.insert(0, "BTC/USDT")
        self.symbol_entry.pack(side=tk.LEFT, padx=5)

        tk.Label(
            control_frame,
            text="Strategjia:",
            bg=self.bg_color,
            fg=self.fg_color,
            font=("Arial", 10, "bold"),
        ).pack(side=tk.LEFT, padx=5)
        self.strat_entry = tk.Entry(
            control_frame,
            font=("Arial", 11),
            width=10,
            bg=self.box_bg,
            fg=self.fg_color,
            insertbackground=self.fg_color,
        )
        self.strat_entry.insert(0, "SFP")
        self.strat_entry.pack(side=tk.LEFT, padx=5)

        analyze_btn = tk.Button(
            control_frame,
            text="Analizo Setup",
            bg=self.accent_color,
            fg=self.bg_color,
            font=("Arial", 10, "bold"),
            activebackground=self.mint_glow,
            cursor="hand2",
            command=self.run_analysis,
        )
        analyze_btn.pack(side=tk.LEFT, padx=12)

        main_container = tk.Frame(self.root, bg=self.bg_color)
        main_container.pack(fill="both", expand=True, padx=10, pady=5)

        left_pane = tk.Frame(main_container, bg=self.bg_color)
        left_pane.pack(side=tk.LEFT, fill="both", expand=False)

        self.output_text = tk.Text(
            left_pane,
            height=12,
            width=50,
            bg=self.box_bg,
            fg="#7fffd4",
            font=("Consolas", 9),
            bd=0,
        )
        self.output_text.pack(pady=2)
        self.output_text.insert(
            tk.END, "Sistemi Debugging u ngarkua me sukses. Gati për përdorim...\n"
        )

        portfolio_frame = tk.LabelFrame(
            left_pane,
            text=" Live Portfolio & PnL ",
            bg=self.bg_color,
            fg=self.mint_glow,
            font=("Georgia", 10, "bold"),
        )
        portfolio_frame.pack(pady=4, fill="x")

        self.portfolio_live_text = tk.Text(
            portfolio_frame,
            height=5,
            width=48,
            bg=self.box_bg,
            fg="#ffff00",
            font=("Consolas", 9),
            bd=0,
        )
        self.portfolio_live_text.pack(pady=2, padx=2)

        trade_frame = tk.Frame(left_pane, bg=self.bg_color)
        trade_frame.pack(pady=6)

        long_btn = tk.Button(
            trade_frame,
            text="LONG ($1k)",
            bg="#2e8b57",
            fg=self.fg_color,
            font=("Arial", 9, "bold"),
            cursor="hand2",
            command=lambda: self.execute_trade("LONG"),
        )
        long_btn.pack(side=tk.LEFT, padx=3)

        portfolio_btn = tk.Button(
            trade_frame,
            text="Portofol Log",
            bg="#008b8b",
            fg=self.fg_color,
            font=("Arial", 9, "bold"),
            cursor="hand2",
            command=self.show_portfolio,
        )
        portfolio_btn.pack(side=tk.LEFT, padx=3)

        close_btn = tk.Button(
            trade_frame,
            text="Mbyll Poz",
            bg="#cd5c5c",
            fg=self.fg_color,
            font=("Arial", 9, "bold"),
            cursor="hand2",
            command=self.close_positions,
        )
        close_btn.pack(side=tk.LEFT, padx=3)

        self.chart_frame = tk.Frame(
            main_container, bg=self.box_bg, width=550, height=500
        )
        self.chart_frame.pack(side=tk.RIGHT, fill="both", expand=True, padx=5)

    def _append_output(self, text: str) -> None:
        if self._is_closing or not self.root.winfo_exists():
            return
        self.output_text.insert(tk.END, text)
        self.output_text.see(tk.END)

    def _calculate_rsi(self, candles: List[List[Any]], period: int = 14) -> float:
        if not candles or len(candles) < period + 1:
            return 50.0
        closes = [float(c[4]) for c in candles if len(c) > 4 and c[4] is not None]
        if len(closes) < period + 1:
            return 50.0

        gains, losses = [], []
        for i in range(1, len(closes)):
            change = closes[i] - closes[i - 1]
            if change > 0:
                gains.append(change)
                losses.append(0.0)
            else:
                gains.append(0.0)
                losses.append(abs(change))

        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        if avg_loss == 0.0:
            return 100.0 if avg_gain > 0.0 else 50.0
        rs = avg_gain / avg_loss
        return 100.0 - (100.0 / (1.0 + rs))

    def fetch_real_indicators(self, symbol: str) -> Dict[str, Dict[str, Any]]:
        default_indicators: Dict[str, Dict[str, Any]] = {
            "htf_4h": {"trend": "NEUTRAL", "rsi": 50.0},
            "ltf_15m": {"trend": "NEUTRAL", "rsi": 50.0},
        }
        if not self.exchange:
            return default_indicators

        try:
            with self._fetch_lock:
                candles_4h = self.exchange.fetch_ohlcv(symbol, timeframe="4h", limit=50)
                candles_15m = self.exchange.fetch_ohlcv(symbol, timeframe="15m", limit=50)

            rsi_4h = self._calculate_rsi(candles_4h)
            trend_4h = (
                "BULLISH"
                if candles_4h and float(candles_4h[-1][4]) > float(candles_4h[0][4])
                else "BEARISH"
            )

            rsi_15m = self._calculate_rsi(candles_15m)
            trend_15m = (
                "BULLISH"
                if candles_15m and float(candles_15m[-1][4]) > float(candles_15m[0][4])
                else "BEARISH"
            )

            return {
                "htf_4h": {"trend": trend_4h, "rsi": round(rsi_4h, 2)},
                "ltf_15m": {"trend": trend_15m, "rsi": round(rsi_15m, 2)},
            }
        except Exception as e:
            print(f"Gabim gjatë marrjes së qirinjve realë: {e}")
            return default_indicators

    def request_chart_update(self, symbol: str) -> None:
        clean_symbol = (symbol or "BTC/USDT").strip().upper()
        if not self.exchange or self._is_closing:
            return

        def _worker() -> None:
            try:
                with self._fetch_lock:
                    raw_candles = self.exchange.fetch_ohlcv(
                        clean_symbol, timeframe="1h", limit=60
                    )
                if not raw_candles:
                    return

                df = pd.DataFrame(
                    raw_candles,
                    columns=["Timestamp", "Open", "High", "Low", "Close", "Volume"],
                )
                df["Timestamp"] = pd.to_datetime(df["Timestamp"], unit="ms")
                df.set_index("Timestamp", inplace=True)

                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(0, lambda: self._render_chart_ui(clean_symbol, df))
            except Exception as e:
                print(f"Gabim gjatë tërheqjes së qirinjve për grafikun: {e}")

        threading.Thread(target=_worker, daemon=True).start()

    def _render_chart_ui(self, symbol: str, df: pd.DataFrame) -> None:
        if self._is_closing or not self.root.winfo_exists():
            return
        fig = None
        try:
            market_colors = mpf.make_marketcolors(
                up="#20b2aa",
                down="#cd5c5c",
                edge="inherit",
                wick="inherit",
                volume="in",
            )
            mint_style = mpf.make_mpf_style(
                base_mpf_style="nightclouds", marketcolors=market_colors
            )

            fig, _ = mpf.plot(
                df,
                type="candle",
                style=mint_style,
                volume=True,
                returnfig=True,
                figsize=(6, 5),
                panel_ratios=(3, 1),
                title=f"\n{symbol} - Live Chart",
            )

            for widget in self.chart_frame.winfo_children():
                widget.destroy()

            self.canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
            self.canvas.draw()
            self.canvas.get_tk_widget().pack(fill="both", expand=True)
        except Exception as e:
            print(f"Gabim gjatë vizatimit të grafikut: {e}")
        finally:
            if fig is not None:
                plt.close(fig)

    def run_analysis(self) -> None:
        symbol = self.symbol_entry.get().strip().upper() or "BTC/USDT"
        strategy = self.strat_entry.get().strip().upper() or "SFP"

        if not self.exchange or not self.reasoning:
            messagebox.showerror("Gabim", "Sistemet e analizës nuk janë inicializuar.")
            return

        self._append_output(f"\nDuke analizuar {symbol} ({strategy})...\n")

        def _worker() -> None:
            try:
                with self._fetch_lock:
                    ticker = self.exchange.fetch_ticker(symbol)
                price = float(ticker["last"])
                indicators = self.fetch_real_indicators(symbol)
                report = self.reasoning.evaluate_setup(symbol, strategy, price, indicators)

                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(0, lambda: self._append_output(report + "\n"))
                    self.request_chart_update(symbol)
            except Exception as e:
                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(
                        0,
                        lambda err=e: messagebox.showerror(
                            "Gabim", f"Ndodhi një gabim gjatë analizës: {err}"
                        ),
                    )

        threading.Thread(target=_worker, daemon=True).start()

    def execute_trade(self, side: str) -> None:
        symbol = self.symbol_entry.get().strip().upper() or "BTC/USDT"
        clean_side = side.upper()
        if not self.exchange or not self.trader:
            messagebox.showerror("Gabim", "PaperTrader ose Bursa nuk është e gatshme.")
            return

        def _worker() -> None:
            try:
                with self._fetch_lock:
                    ticker = self.exchange.fetch_ticker(symbol)
                price = float(ticker["last"])
                amount_usd = 1000.0
                sl = price * 0.985 if clean_side == "LONG" else price * 1.015
                tp = price * 1.030 if clean_side == "LONG" else price * 0.970

                msg = self.trader.open_position(
                    symbol, clean_side, price, amount_usd, sl, tp
                )
                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(0, lambda: self._append_output(f"\n[Paper Trade] {msg}\n"))
            except Exception as e:
                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(
                        0,
                        lambda err=e: messagebox.showerror(
                            "Gabim", f"Nuk u realizua pozicioni: {err}"
                        ),
                    )

        threading.Thread(target=_worker, daemon=True).start()

    def show_portfolio(self) -> None:
        if not self.trader:
            messagebox.showerror("Gabim", "PaperTrader nuk është i gatshëm.")
            return

        def _worker() -> None:
            try:
                balance = float(self.trader.balance)
                positions = list(self.trader.positions)
                summary = "\n=== GJETJET E PORTOFOLIT ===\n"
                summary += f"Balanca e lirë: ${balance:,.2f} | Pozicione: {len(positions)}\n"

                for pos in positions:
                    sym = str(pos.get("symbol", "BTC/USDT"))
                    side = str(pos.get("side", "LONG"))
                    entry_price = float(pos.get("entry_price", 0.0))
                    try:
                        if self.exchange:
                            with self._fetch_lock:
                                current_price = float(self.exchange.fetch_ticker(sym)["last"])
                        else:
                            current_price = entry_price
                    except Exception:
                        current_price = entry_price

                    if entry_price > 0:
                        pnl_percent = (
                            ((current_price - entry_price) / entry_price) * 100.0
                            if side == "LONG"
                            else ((entry_price - current_price) / entry_price) * 100.0
                        )
                    else:
                        pnl_percent = 0.0

                    sign = "+" if pnl_percent >= 0 else ""
                    summary += (
                        f" -> [{pos.get('id', '?')}] {sym} {side} | "
                        f"Hyrja: ${entry_price:,.2f} | PnL: {sign}{pnl_percent:.2f}%\n"
                    )
                summary += "------------------------------\n"

                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(0, lambda: self._append_output(summary))
            except Exception as e:
                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(
                        0,
                        lambda err=e: messagebox.showerror(
                            "Gabim", f"Nuk u lexua portofoli: {err}"
                        ),
                    )

        threading.Thread(target=_worker, daemon=True).start()

    def close_positions(self) -> None:
        if not self.trader:
            return

        def _worker() -> None:
            try:
                positions_copy = list(self.trader.positions)
                closed_count = 0
                for pos in positions_copy:
                    pid = pos.get("id")
                    sym = str(pos.get("symbol", "BTC/USDT"))
                    entry_price = float(pos.get("entry_price", 0.0))
                    try:
                        if self.exchange:
                            with self._fetch_lock:
                                exit_price = float(self.exchange.fetch_ticker(sym)["last"])
                        else:
                            exit_price = entry_price
                    except Exception:
                        exit_price = entry_price

                    if pid is not None and exit_price > 0:
                        self.trader.close_position(int(pid), exit_price)
                        closed_count += 1

                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(
                        0,
                        lambda: self._append_output(
                            f"\n[Paper Trade] U mbyllën {closed_count} pozicione.\n"
                        ),
                    )
            except Exception as e:
                if not self._is_closing and self.root.winfo_exists():
                    self.root.after(
                        0,
                        lambda err=e: messagebox.showerror(
                            "Gabim", f"Nuk u arrit të mbylleshin pozicionet: {err}"
                        ),
                    )

        threading.Thread(target=_worker, daemon=True).start()

    def _compute_live_portfolio_text(self) -> Tuple[str, str]:
        active_symbol = (self.symbol_entry.get().strip().upper() or "BTC/USDT")
        if not self.trader:
            return "PaperTrader jo aktiv...", active_symbol

        balance = float(self.trader.balance)
        positions = list(self.trader.positions)
        live_text = f"Balanca: ${balance:,.2f}  |  Hapura: {len(positions)}\n"

        if positions:
            for pos in positions:
                symbol = str(pos.get("symbol", "BTC/USDT"))
                side = str(pos.get("side", "LONG"))
                entry_price = float(pos.get("entry_price", 0.0))
                try:
                    if self.exchange:
                        with self._fetch_lock:
                            current_price = float(self.exchange.fetch_ticker(symbol)["last"])
                    else:
                        current_price = entry_price
                except Exception:
                    current_price = entry_price

                if entry_price > 0:
                    pnl_percent = (
                        ((current_price - entry_price) / entry_price) * 100.0
                        if side == "LONG"
                        else ((entry_price - current_price) / entry_price) * 100.0
                    )
                else:
                    pnl_percent = 0.0

                sign = "+" if pnl_percent >= 0 else ""
                live_text += (
                    f"[{symbol}] {side} | Hyrja: ${entry_price:,.2f} | "
                    f"PnL: {sign}{pnl_percent:.2f}%\n"
                )
        else:
            live_text += "Nuk ka pozicione të hapura..."

        return live_text, active_symbol

    def start_realtime_updates(self) -> None:
        counter = [0]

        def schedule_next() -> None:
            if not self._is_closing and self.root.winfo_exists():
                self._refresh_job = self.root.after(3000, tick)

        def tick() -> None:
            if self._is_closing or not self.root.winfo_exists():
                return

            def _bg_poll() -> None:
                try:
                    live_text, active_symbol = self._compute_live_portfolio_text()
                    counter[0] += 1
                    should_chart = counter[0] >= 4
                    if should_chart:
                        counter[0] = 0

                    if not self._is_closing and self.root.winfo_exists():
                        self.root.after(
                            0,
                            lambda txt=live_text, sym=active_symbol, upd=should_chart: self._apply_realtime_ui(
                                txt, sym, upd
                            ),
                        )
                except Exception:
                    pass
                finally:
                    if not self._is_closing and self.root.winfo_exists():
                        self.root.after(0, schedule_next)

            threading.Thread(target=_bg_poll, daemon=True).start()

        self._refresh_job = self.root.after(1500, tick)

    def _apply_realtime_ui(
        self, live_text: str, active_symbol: str, should_update_chart: bool
    ) -> None:
        if self._is_closing or not self.root.winfo_exists():
            return
        try:
            self.portfolio_live_text.delete("1.0", tk.END)
            self.portfolio_live_text.insert(tk.END, live_text)
            if should_update_chart:
                self.request_chart_update(active_symbol)
        except Exception:
            pass

    def on_close(self) -> None:
        self._is_closing = True
        if self._refresh_job is not None:
            try:
                self.root.after_cancel(self._refresh_job)
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass


if __name__ == "__main__":
    root = tk.Tk()
    app = DebuggingEnterpriseUI(root)
    root.mainloop()