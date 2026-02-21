"""Polymarket trader using py-clob-client."""
import asyncio
from typing import Optional, Dict, Any
from loguru import logger

try:
    from py_clob_client.client import ClobClient
    from py_clob_client.clob_types import OrderArgs, OrderType
except ImportError:
    logger.warning("py-clob-client not installed, trader will not work")
    ClobClient = None
    OrderArgs = None
    OrderType = None

# Default timeout for API calls (seconds)
API_TIMEOUT = 15


class PolymarketTrader:
    """Trader for executing orders on Polymarket."""

    def __init__(self, private_key: str, chain_id: int = 137, host: str = "https://clob.polymarket.com"):
        if ClobClient is None:
            raise ImportError("py-clob-client not installed. Run: pip install py-clob-client")

        self.private_key = private_key
        self.chain_id = chain_id
        self.host = host
        self.client = None
        self._initialized = False

    def initialize(self):
        """Initialize the CLOB client (synchronous)."""
        try:
            self.client = ClobClient(
                key=self.private_key,
                chain_id=self.chain_id,
                host=self.host
            )
            self._initialized = True
            logger.info(f"Initialized Polymarket trader on chain {self.chain_id}")
        except Exception as e:
            logger.error(f"Failed to initialize trader: {e}")
            raise

    def _ensure_initialized(self):
        if not self._initialized:
            self.initialize()

    async def _run_sync(self, func, *args, timeout: float = API_TIMEOUT):
        """Run a synchronous ClobClient method in a thread with timeout.

        Args:
            func: Sync callable to execute
            *args: Arguments to pass
            timeout: Timeout in seconds

        Returns:
            Result from the sync call
        """
        return await asyncio.wait_for(
            asyncio.to_thread(func, *args),
            timeout=timeout
        )

    async def buy_yes_token(
        self,
        token_id: str,
        amount_usdc: float,
        max_price: float = 0.75
    ) -> Optional[Dict[str, Any]]:
        """Buy YES token for a market."""
        self._ensure_initialized()

        try:
            size = amount_usdc / max_price

            order = OrderArgs(
                token_id=token_id,
                price=max_price,
                size=size,
                side="BUY",
                order_type=OrderType.GTC
            )

            logger.bind(TRADE=True).info(
                f"Placing BUY order: {size:.2f} shares @ ${max_price:.4f} = ${amount_usdc:.2f}"
            )

            result = await self._run_sync(self.client.create_order, order)

            logger.bind(TRADE=True).info(f"Order placed: {result}")
            return result

        except asyncio.TimeoutError:
            logger.error(f"BUY order timed out after {API_TIMEOUT}s")
            return None
        except Exception as e:
            logger.error(f"Failed to buy YES token: {e}")
            return None

    async def sell_position(
        self,
        token_id: str,
        amount: float,
        min_price: float = 0.88
    ) -> Optional[Dict[str, Any]]:
        """Sell position."""
        self._ensure_initialized()

        try:
            order = OrderArgs(
                token_id=token_id,
                price=min_price,
                size=amount,
                side="SELL",
                order_type=OrderType.GTC
            )

            logger.bind(TRADE=True).info(
                f"Placing SELL order: {amount:.2f} shares @ ${min_price:.4f}"
            )

            result = await self._run_sync(self.client.create_order, order)

            logger.bind(TRADE=True).info(f"Order placed: {result}")
            return result

        except asyncio.TimeoutError:
            logger.error(f"SELL order timed out after {API_TIMEOUT}s")
            return None
        except Exception as e:
            logger.error(f"Failed to sell position: {e}")
            return None

    async def get_balance(self) -> Optional[float]:
        """Get USDC balance."""
        self._ensure_initialized()

        try:
            balance = await self._run_sync(self.client.get_balance)
            return float(balance)
        except asyncio.TimeoutError:
            logger.error("get_balance timed out")
            return None
        except Exception as e:
            logger.error(f"Failed to get balance: {e}")
            return None

    async def get_positions(self) -> Optional[Dict[str, Any]]:
        """Get current positions."""
        self._ensure_initialized()

        try:
            positions = await self._run_sync(self.client.get_positions)
            return positions
        except asyncio.TimeoutError:
            logger.error("get_positions timed out")
            return None
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            return None

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order."""
        self._ensure_initialized()

        try:
            await self._run_sync(self.client.cancel_order, order_id)
            logger.info(f"Cancelled order: {order_id}")
            return True
        except asyncio.TimeoutError:
            logger.error(f"cancel_order timed out for {order_id}")
            return False
        except Exception as e:
            logger.error(f"Failed to cancel order: {e}")
            return False
