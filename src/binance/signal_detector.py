"""Signal detection module for volume breakout patterns."""
from collections import deque
from typing import Optional, Dict, Any
from loguru import logger


class SignalDetector:
    """Detects volume breakout signals from trade data."""

    def __init__(
        self,
        volume_threshold: float = 2.0,
        price_threshold: float = 0.003,
        lookback_seconds: int = 60,
        trigger_window: int = 5
    ):
        """Initialize signal detector.

        Args:
            volume_threshold: Volume multiplier for breakout (e.g., 2.0 = 200%)
            price_threshold: Minimum price change ratio (e.g., 0.003 = 0.3%)
            lookback_seconds: Historical window for baseline calculation
            trigger_window: Recent window for signal detection
        """
        self.volume_threshold = volume_threshold
        self.price_threshold = price_threshold
        self.lookback_seconds = lookback_seconds
        self.trigger_window = trigger_window

        # Trade history buffers
        self.trade_history = deque(maxlen=lookback_seconds * 10)  # ~10 trades/sec
        self.recent_trades = deque(maxlen=trigger_window * 10)

        # Last signal time — uses Binance server timestamps for consistency
        self.last_signal_time = 0.0
        self.signal_cooldown = 10  # seconds
        self._latest_trade_time = 0.0  # Track latest Binance timestamp

    def process_trade(self, trade_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming trade data and check for signals.

        Args:
            trade_data: Trade data from Binance WebSocket

        Returns:
            Signal dictionary if detected, None otherwise
        """
        try:
            # Extract trade information
            timestamp = trade_data.get('T', trade_data.get('E', 0)) / 1000  # ms to seconds
            price = float(trade_data.get('p', 0))
            volume = float(trade_data.get('q', 0))

            if price == 0 or volume == 0:
                return None

            # Add to history
            trade = {
                'time': timestamp,
                'price': price,
                'volume': volume
            }

            self.trade_history.append(trade)
            self.recent_trades.append(trade)
            self._latest_trade_time = timestamp

            # Clean old trades from recent buffer using Binance timestamps
            while self.recent_trades and (timestamp - self.recent_trades[0]['time']) > self.trigger_window:
                self.recent_trades.popleft()

            # Check for signal
            return self._check_signal()

        except (KeyError, ValueError, TypeError) as e:
            logger.error(f"Error processing trade data: {e}")
            return None

    def _check_signal(self) -> Optional[Dict[str, Any]]:
        """Check if current conditions trigger a signal.

        Returns:
            Signal dictionary if conditions met, None otherwise
        """
        # Need sufficient history
        if len(self.trade_history) < self.lookback_seconds or len(self.recent_trades) < 3:
            return None

        # Cooldown check (using Binance server time)
        if self._latest_trade_time - self.last_signal_time < self.signal_cooldown:
            return None

        # Calculate baseline average volume (per second)
        total_volume = sum(t['volume'] for t in self.trade_history)
        time_span = self.trade_history[-1]['time'] - self.trade_history[0]['time']
        if time_span == 0:
            return None
        avg_volume_per_sec = total_volume / time_span

        # Calculate recent volume
        recent_volume = sum(t['volume'] for t in self.recent_trades)
        recent_time_span = self.recent_trades[-1]['time'] - self.recent_trades[0]['time']
        if recent_time_span == 0:
            return None
        recent_volume_per_sec = recent_volume / recent_time_span

        # Volume ratio
        volume_ratio = recent_volume_per_sec / avg_volume_per_sec if avg_volume_per_sec > 0 else 0

        # Price change
        prices = [t['price'] for t in self.recent_trades]
        min_price = min(prices)
        max_price = max(prices)
        price_change = (max_price - min_price) / min_price if min_price > 0 else 0

        # Check if signal conditions met
        if volume_ratio > self.volume_threshold and price_change > self.price_threshold:
            # Determine direction using VWAP comparison
            # VWAP of first half vs second half of recent trades
            recent_list = list(self.recent_trades)
            mid = len(recent_list) // 2
            first_half = recent_list[:mid] if mid > 0 else recent_list[:1]
            second_half = recent_list[mid:]

            def vwap(trades):
                total_value = sum(t['price'] * t['volume'] for t in trades)
                total_vol = sum(t['volume'] for t in trades)
                return total_value / total_vol if total_vol > 0 else 0

            vwap_first = vwap(first_half)
            vwap_second = vwap(second_half)
            last_price = prices[-1]

            direction = "BULLISH" if vwap_second > vwap_first else "BEARISH"

            self.last_signal_time = self._latest_trade_time

            signal = {
                'signal': direction,
                'volume_ratio': volume_ratio,
                'price_change': price_change,
                'current_price': last_price,
                'timestamp': self._latest_trade_time,
                'strength': volume_ratio * price_change  # Combined strength metric
            }

            logger.bind(SIGNAL=True).info(
                f"Signal detected: {direction} | "
                f"Volume: {volume_ratio:.2f}x | "
                f"Price change: {price_change*100:.2f}% | "
                f"Price: ${last_price:.2f}"
            )

            return signal

        return None

    def reset(self):
        """Reset detector state."""
        self.trade_history.clear()
        self.recent_trades.clear()
        self.last_signal_time = 0.0
        self._latest_trade_time = 0.0
