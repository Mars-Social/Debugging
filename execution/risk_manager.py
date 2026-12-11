import logging
from typing import Any, Dict

logger = logging.getLogger("DebuggingEngine.RiskManager")


class RiskManager:
    def __init__(self, max_account_risk_pct: float = 2.0, max_leverage: float = 10.0):
        if max_account_risk_pct <= 0:
            raise ValueError("max_account_risk_pct duhet të jetë më i madh se 0.")
        if max_leverage <= 0:
            raise ValueError("max_leverage duhet të jetë më i madh se 0.")

        self.max_account_risk_pct = float(max_account_risk_pct)
        self.max_leverage = float(max_leverage)

    def validate_trade(
        self,
        balance: float,
        entry_price: float,
        stop_loss: float,
        amount_usd: float,
        leverage: float = 1.0,
    ) -> Dict[str, Any]:
        if balance <= 0:
            return {
                "approved": False,
                "reason": "Balanca e llogarisë duhet të jetë më e madhe se 0.",
            }

        if entry_price <= 0:
            return {
                "approved": False,
                "reason": "Çmimi i hyrjes (entry_price) duhet të jetë më i madh se 0.",
            }

        if amount_usd <= 0:
            return {
                "approved": False,
                "reason": "Vlera e pozicionit (amount_usd) duhet të jetë më e madhe se 0.",
            }

        if leverage <= 0:
            return {
                "approved": False,
                "reason": "Leverage duhet të jetë më e madhe se 0.",
            }

        if leverage > self.max_leverage:
            return {
                "approved": False,
                "reason": f"Leverage {leverage}x e kalon limitin e lejuar prej {self.max_leverage}x.",
            }

        if stop_loss <= 0:
            return {
                "approved": False,
                "reason": "Stop Loss është i detyrueshëm për çdo pozicion.",
            }

        if abs(entry_price - stop_loss) <= 0:
            return {
                "approved": False,
                "reason": "Stop Loss nuk mund të jetë i barabartë me çmimin e hyrjes.",
            }

        risk_per_unit = abs(entry_price - stop_loss)
        units = amount_usd / entry_price
        total_risk_usd = risk_per_unit * units

        max_allowed_risk = balance * (self.max_account_risk_pct / 100.0)

        if total_risk_usd > max_allowed_risk:
            logger.warning(
                f"Urdhri refuzua nga Risk Manager: Rreziku prej ${total_risk_usd:.2f} "
                f"e kalon limitin prej ${max_allowed_risk:.2f}."
            )
            return {
                "approved": False,
                "reason": (
                    f"Risku i llogaritur (${total_risk_usd:.2f}) e kalon limitin maksimal "
                    f"të lejuar prej {self.max_account_risk_pct}% (${max_allowed_risk:.2f}). "
                    f"Ulni vlerën e pozicionit ose afroni Stop Loss."
                ),
            }

        logger.info("Urdhri kaloi me sukses kontrollin e Risk Manager.")
        return {
            "approved": True,
            "risk_usd": round(total_risk_usd, 2),
            "allowed_risk_usd": round(max_allowed_risk, 2),
        }
