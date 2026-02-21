"""Position management with stop-loss and take-profit logic."""
import asyncio
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, date, timezone
from loguru import logger

# Force close positions this many seconds before market ends
TIME_EXIT_BUFFER = 60


@dataclass
class Position:
    """Represents an open position."""
    token_id: str
    entry_price: float
    amount: float
    signal_price: float  # BTC price when signal triggered
    entry_time: float
    stop_loss_price: float
    market_end_time: Optional[str] = None  # ISO format end time
    take_profit_price: float = 0.88
    partial_exit_done: bool = False


class PositionManager:
    """Manages open positions with risk controls."""

    def __init__(
        self,
        trader,
        take_profit: float = 0.88,
        stop_loss_ratio: float = 0.5,
        max_positions: int = 3,
        daily_loss_limit: float = 50.0
    ):
        """Initialize position manager.

        Args:
            trader: PolymarketTrader instance
            take_profit: Take profit price level
            stop_loss_ratio: Stop loss percentage (e.g., 0.5 = 50% retracement)
            max_positions: Maximum concurrent positions
            daily_loss_limit: Maximum daily loss in USDC before halting trades
        """
        self.trader = trader
        self.take_profit = take_profit
        self.stop_loss_ratio = stop_loss_ratio
        self.max_positions = max_positions
        self.daily_loss_limit = daily_loss_limit

        self.positions: Dict[str, Position] = {}
        self.closed_positions = []
        self.total_pnl = 0.0
        self._lock = asyncio.Lock()

        # Daily loss tracking
        self._daily_pnl = 0.0
        self._current_date = date.today()
        self._trading_halted = False

    def _check_daily_reset(self):
        """Reset daily PnL counter at midnight."""
        today = date.today()
        if today != self._current_date:
            logger.info(f"New day: resetting daily PnL (was ${self._daily_pnl:.2f})")
            self._daily_pnl = 0.0
            self._current_date = today
            self._trading_halted = False

    def _record_pnl(self, pnl: float):
        """Record PnL and check daily loss limit."""
        self._check_daily_reset()
        self.total_pnl += pnl
        self._daily_pnl += pnl

        if self._daily_pnl <= -self.daily_loss_limit:
            self._trading_halted = True
            logger.warning(
                f"DAILY LOSS LIMIT REACHED: ${self._daily_pnl:.2f} "
                f"(limit: -${self.daily_loss_limit:.2f}). Trading halted."
            )

    @property
    def daily_pnl(self) -> float:
        """Get current daily PnL."""
        self._check_daily_reset()
        return self._daily_pnl

    @property
    def is_trading_halted(self) -> bool:
        """Check if trading is halted due to daily loss limit."""
        self._check_daily_reset()
        return self._trading_halted

    def add_position(
        self,
        token_id: str,
        entry_price: float,
        amount: float,
        signal_price: float,
        market_end_time: Optional[str] = None
    ):
        """Add a new position.

        Args:
            token_id: Market token ID
            entry_price: Entry price for the position
            amount: Number of shares
            signal_price: BTC price when signal triggered
        """
        # Calculate stop loss based on signal price
        stop_loss_price = signal_price * (1 - self.stop_loss_ratio)

        position = Position(
            token_id=token_id,
            entry_price=entry_price,
            amount=amount,
            signal_price=signal_price,
            entry_time=datetime.now().timestamp(),
            stop_loss_price=stop_loss_price,
            take_profit_price=self.take_profit,
            market_end_time=market_end_time
        )

        self.positions[token_id] = position

        logger.info(
            f"Position opened: {amount:.2f} shares @ ${entry_price:.4f} | "
            f"Stop loss: ${stop_loss_price:.2f} | "
            f"Take profit: ${self.take_profit:.4f}"
        )

    async def check_exit_conditions(
        self,
        token_id: str,
        current_poly_price: float,
        current_btc_price: float
    ) -> Optional[str]:
        """Check if position should be closed.

        Args:
            token_id: Token ID to check
            current_poly_price: Current Polymarket price
            current_btc_price: Current BTC price

        Returns:
            Exit reason if position closed, None otherwise
        """
        async with self._lock:
            return await self._check_exit_conditions_locked(
                token_id, current_poly_price, current_btc_price
            )

    async def _check_exit_conditions_locked(
        self,
        token_id: str,
        current_poly_price: float,
        current_btc_price: float
    ) -> Optional[str]:
        """Exit condition logic (must be called under self._lock)."""
        if token_id not in self.positions:
            return None

        pos = self.positions[token_id]

        # Take profit: Price reached target, sell 50%
        if current_poly_price >= self.take_profit and not pos.partial_exit_done and pos.amount > 0:
            sell_amount = pos.amount * 0.5

            logger.info(f"Take profit triggered: selling {sell_amount:.2f} shares @ ${current_poly_price:.4f}")

            result = await self.trader.sell_position(
                token_id=token_id,
                amount=sell_amount,
                min_price=self.take_profit * 0.98  # 2% slippage tolerance
            )

            if result:
                pos.amount -= sell_amount
                pos.partial_exit_done = True

                # Calculate PnL for this exit
                pnl = (self.take_profit - pos.entry_price) * sell_amount
                self._record_pnl(pnl)

                logger.bind(TRADE=True).info(
                    f"Partial exit successful: PnL = ${pnl:.2f}"
                )

                return "TAKE_PROFIT_50"

        # Stop loss: BTC price retraced below stop loss
        if current_btc_price <= pos.stop_loss_price and pos.amount > 0:
            logger.warning(
                f"Stop loss triggered: BTC ${current_btc_price:.2f} <= ${pos.stop_loss_price:.2f}"
            )

            result = await self.trader.sell_position(
                token_id=token_id,
                amount=pos.amount,
                min_price=current_poly_price * 0.95  # Accept 5% slippage for quick exit
            )

            if result:
                # Calculate PnL
                pnl = (current_poly_price - pos.entry_price) * pos.amount
                self._record_pnl(pnl)

                logger.bind(TRADE=True).info(
                    f"Stop loss exit: PnL = ${pnl:.2f}"
                )

                # Close position
                self.closed_positions.append(pos)
                del self.positions[token_id]

                return "STOP_LOSS"

        # Time-based exit: Force close before market ends
        if pos.market_end_time and pos.amount > 0:
            try:
                end_time = datetime.fromisoformat(pos.market_end_time.replace('Z', '+00:00'))
                remaining = (end_time - datetime.now(timezone.utc)).total_seconds()

                if remaining < TIME_EXIT_BUFFER:
                    logger.warning(
                        f"Time exit triggered: {remaining:.0f}s remaining before market end"
                    )

                    result = await self.trader.sell_position(
                        token_id=token_id,
                        amount=pos.amount,
                        min_price=current_poly_price * 0.90  # Accept 10% slippage for urgent exit
                    )

                    if result:
                        pnl = (current_poly_price - pos.entry_price) * pos.amount
                        self._record_pnl(pnl)

                        logger.bind(TRADE=True).info(
                            f"Time exit: PnL = ${pnl:.2f}"
                        )

                        self.closed_positions.append(pos)
                        del self.positions[token_id]

                        return "TIME_EXIT"
            except (ValueError, TypeError):
                pass  # Invalid end time format, skip time check

        return None

    def can_open_position(self) -> bool:
        """Check if new position can be opened.

        Returns:
            True if within position limits and daily loss limit not reached
        """
        if self.is_trading_halted:
            return False
        return len(self.positions) < self.max_positions

    def get_active_position_count(self) -> int:
        """Get number of active positions."""
        return len(self.positions)

    def get_total_pnl(self) -> float:
        """Get total realized PnL."""
        return self.total_pnl

    def get_position_summary(self) -> Dict[str, Any]:
        """Get summary of all positions.

        Returns:
            Summary dictionary
        """
        return {
            'active_positions': len(self.positions),
            'total_pnl': self.total_pnl,
            'positions': [
                {
                    'token_id': pos.token_id,
                    'entry_price': pos.entry_price,
                    'amount': pos.amount,
                    'unrealized_pnl': 0.0  # Would need current price to calculate
                }
                for pos in self.positions.values()
            ]
        }
