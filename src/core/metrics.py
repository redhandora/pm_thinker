"""Real-time metrics tracking module."""
from dataclasses import dataclass, field
from typing import List, Dict
from datetime import datetime
import time


@dataclass
class Metrics:
    """Real-time system metrics."""

    # Connection metrics
    binance_ws_latency: float = 0.0
    rpc_latency: float = 0.0
    last_binance_update: float = 0.0

    # Market data
    current_btc_price: float = 0.0
    current_poly_price: float = 0.0

    # Signal metrics
    signals_detected: int = 0
    last_signal_time: float = 0.0
    signal_strength: float = 0.0

    # Trading metrics
    trades_executed: int = 0
    trades_successful: int = 0
    trades_failed: int = 0

    # Position metrics
    active_positions: int = 0
    total_pnl: float = 0.0
    daily_pnl: float = 0.0

    # Performance
    uptime_start: float = field(default_factory=time.time)

    def update_binance_price(self, price: float):
        """Update Binance BTC price."""
        self.current_btc_price = price
        self.last_binance_update = time.time()

    def update_poly_price(self, price: float):
        """Update Polymarket price."""
        self.current_poly_price = price

    def record_signal(self, strength: float):
        """Record signal detection."""
        self.signals_detected += 1
        self.last_signal_time = time.time()
        self.signal_strength = strength

    def record_trade(self, success: bool):
        """Record trade execution."""
        self.trades_executed += 1
        if success:
            self.trades_successful += 1
        else:
            self.trades_failed += 1

    def update_pnl(self, pnl: float):
        """Update PnL."""
        self.total_pnl = pnl
        self.daily_pnl = pnl  # TODO: Reset daily at midnight

    @property
    def uptime_seconds(self) -> float:
        """Get uptime in seconds."""
        return time.time() - self.uptime_start

    @property
    def success_rate(self) -> float:
        """Calculate trade success rate."""
        if self.trades_executed == 0:
            return 0.0
        return self.trades_successful / self.trades_executed * 100

    @property
    def binance_connected(self) -> bool:
        """Check if Binance connection is active."""
        return (time.time() - self.last_binance_update) < 5.0

    def to_dict(self) -> Dict:
        """Convert metrics to dictionary."""
        return {
            'binance_ws_latency': f"{self.binance_ws_latency:.2f}ms",
            'rpc_latency': f"{self.rpc_latency:.2f}ms",
            'btc_price': f"${self.current_btc_price:.2f}",
            'poly_price': f"{self.current_poly_price:.4f}",
            'signals_detected': self.signals_detected,
            'signal_strength': f"{self.signal_strength:.2f}",
            'trades_executed': self.trades_executed,
            'success_rate': f"{self.success_rate:.1f}%",
            'active_positions': self.active_positions,
            'total_pnl': f"${self.total_pnl:.2f}",
            'daily_pnl': f"${self.daily_pnl:.2f}",
            'uptime': f"{self.uptime_seconds:.0f}s",
            'binance_status': '🟢' if self.binance_connected else '🔴'
        }
