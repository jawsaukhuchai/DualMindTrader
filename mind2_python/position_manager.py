try:
    import MetaTrader5 as mt5
except ModuleNotFoundError:
    mt5 = None

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from mind2_python.safe_print import safe_print

logger = logging.getLogger("PositionManager")
logger.setLevel(logging.INFO)


class PositionManager:
    """Unified Position Manager for DualMindTrader"""

    _shared_instance: Optional["PositionManager"] = None

    def __init__(self):
        # state ใช้จำลอง positions เวลาไม่มี MT5
        self.state = {
            "positions": {},
            "orders_count": {},
            "last_order_time": {},
        }

    # =====================================================
    # Singleton Instance
    # =====================================================
    @classmethod
    def _instance(cls):
        if cls._shared_instance is None:
            cls._shared_instance = cls()
        return cls._shared_instance

    # =====================================================
    # Health Monitor
    # =====================================================
    health_state: Dict[str, Any] = {
        "balance": 0.0,
        "equity": 0.0,
        "margin_level": 0.0,
        "timestamp": None,
    }

    @classmethod
    def update_health(cls, account: Dict[str, Any]):
        cls.health_state.update({
            "balance": account.get("balance", 0.0),
            "equity": account.get("equity", 0.0),
            "margin_level": account.get("margin_level", 0.0),
            "timestamp": datetime.utcnow().isoformat(),
        })
        safe_print(f"💹 Health updated: {cls.health_state}")

    @classmethod
    def get_health(cls):
        return dict(cls.health_state)

    # =====================================================
    # Position Operations (Simulation-safe)
    # =====================================================
    def open_position(self, symbol: str, lot: float, price: float = 0.0, sl: float = 0.0, tp: float = 0.0, comment: str = ""):
        """Simulate opening a position (for tests / fallback)"""
        pos = {
            "ticket": len(self.state["positions"].get(symbol, [])) + 1,
            "symbol": symbol,
            "lot": lot,
            "price_open": price,
            "sl": sl,
            "tp": tp,
            "comment": comment,
            "time": datetime.utcnow().isoformat(),
        }
        self.state["positions"].setdefault(symbol, []).append(pos)
        return pos

    def close_position(self, symbol: str, ticket: Optional[int] = None):
        """Simulate closing a position"""
        if symbol not in self.state["positions"]:
            return False
        if ticket is None:
            self.state["positions"][symbol].clear()
            return True
        self.state["positions"][symbol] = [
            p for p in self.state["positions"][symbol] if p.get("ticket") != ticket
        ]
        return True

    # =====================================================
    # Fetch / Summaries
    # =====================================================
    @classmethod
    def get_open_positions(cls, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return mock or MT5 positions"""
        inst = cls._instance()
        if mt5 is None:
            if symbol:
                return inst.state["positions"].get(symbol, [])
            return [p for lst in inst.state["positions"].values() for p in lst]

        try:
            if symbol:
                return mt5.positions_get(symbol=symbol) or []
            return mt5.positions_get() or []
        except Exception as e:
            safe_print(f"[PositionManager] ⚠️ get_open_positions failed: {e}", log_level="warning")
            return []

    @classmethod
    def get_open_positions_summary(cls) -> Dict[str, Any]:
        """Aggregate mock positions"""
        positions = cls.get_open_positions()
        summary = {"total": len(positions), "symbols": {}, "lots": 0.0}
        for p in positions:
            s = p.get("symbol")
            summary["symbols"].setdefault(s, 0)
            summary["symbols"][s] += 1
            summary["lots"] += p.get("lot", 0)
        return summary

    @classmethod
    def summary(cls) -> Dict[str, Any]:
        """Return high-level summary for tests"""
        inst = cls._instance()
        return {
            "positions": inst.state["positions"],
            "orders_count": inst.state["orders_count"],
            "last_order_time": inst.state["last_order_time"],
            "health": cls.health_state,
        }

    # =====================================================
    # Comment Parsing (used by tests)
    # =====================================================
    @staticmethod
    def _parse_comment(comment: str) -> Tuple[Optional[str], Optional[float], Optional[float]]:
        """
        Parse comment string like:
          "series-2|0.8|0.6" → ("series-2", 0.8, 0.6)
        """
        if not comment:
            return None, None, None
        try:
            parts = comment.split("|")
            if len(parts) == 3:
                return parts[0], float(parts[1]), float(parts[2])
            elif len(parts) == 2:
                return parts[0], float(parts[1]), None
            elif len(parts) == 1:
                return parts[0], None, None
        except Exception:
            return None, None, None
        return None, None, None

    # =====================================================
    # Compute SL/TP mock for testing
    # =====================================================
    @staticmethod
    def compute_sl_tp(entry_price: float, atr: float, direction: str = "BUY") -> Tuple[float, float]:
        """Simple ATR-based SL/TP calculator"""
        if direction == "BUY":
            return entry_price - 1.5 * atr, entry_price + 3 * atr
        return entry_price + 1.5 * atr, entry_price - 3 * atr

    # =====================================================
    # Keep your existing update_position, get_health etc.
    # =====================================================

