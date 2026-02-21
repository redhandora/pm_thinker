"""Polymarket trader using py-clob-client."""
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


class PolymarketTrader:
    """Trader for executing orders on Polymarket."""

    def __init__(self, private_key: str, chain_id: int = 137, host: str = "https://clob.polymarket.com"):
        """Initialize trader.

        Args:
            private_key: Polygon wallet private key
            chain_id: Chain ID (137 = Polygon Mainnet, 80002 = Amoy Testnet)
            host: CLOB API host
        """
        if ClobClient is None:
            raise ImportError("py-clob-client not installed. Run: pip install py-clob-client")

        self.private_key = private_key
        self.chain_id = chain_id
        self.host = host
        self.client = None
        self._initialized = False

    def initialize(self):
        """Initialize the CLOB client."""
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

    async def buy_yes_token(
        self,
        token_id: str,
        amount_usdc: float,
        max_price: float = 0.75
    ) -> Optional[Dict[str, Any]]:
        """Buy YES token for a market.

        Args:
            token_id: Market token ID
            amount_usdc: Amount to invest in USDC
            max_price: Maximum acceptable price (slippage protection)

        Returns:
            Order result or None if failed
        """
        if not self._initialized:
            self.initialize()

        try:
            # Calculate size (number of shares)
            size = amount_usdc / max_price

            # Create order
            order = OrderArgs(
                token_id=token_id,
                price=max_price,
                size=size,
                side="BUY",
                order_type=OrderType.GTC  # Good Till Cancelled
            )

            logger.bind(TRADE=True).info(
                f"Placing BUY order: {size:.2f} shares @ ${max_price:.4f} = ${amount_usdc:.2f}"
            )

            result = await self.client.create_order(order)

            logger.bind(TRADE=True).info(f"Order placed: {result}")
            return result

        except Exception as e:
            logger.error(f"Failed to buy YES token: {e}")
            return None

    async def sell_position(
        self,
        token_id: str,
        amount: float,
        min_price: float = 0.88
    ) -> Optional[Dict[str, Any]]:
        """Sell position.

        Args:
            token_id: Market token ID
            amount: Number of shares to sell
            min_price: Minimum acceptable price

        Returns:
            Order result or None if failed
        """
        if not self._initialized:
            self.initialize()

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

            result = await self.client.create_order(order)

            logger.bind(TRADE=True).info(f"Order placed: {result}")
            return result

        except Exception as e:
            logger.error(f"Failed to sell position: {e}")
            return None

    async def get_balance(self) -> Optional[float]:
        """Get USDC balance.

        Returns:
            USDC balance or None if failed
        """
        if not self._initialized:
            self.initialize()

        try:
            balance = await self.client.get_balance()
            return float(balance)
        except Exception as e:
            logger.error(f"Failed to get balance: {e}")
            return None

    async def get_positions(self) -> Optional[Dict[str, Any]]:
        """Get current positions.

        Returns:
            Positions data or None if failed
        """
        if not self._initialized:
            self.initialize()

        try:
            positions = await self.client.get_positions()
            return positions
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            return None

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order.

        Args:
            order_id: Order ID to cancel

        Returns:
            True if successful
        """
        if not self._initialized:
            self.initialize()

        try:
            await self.client.cancel_order(order_id)
            logger.info(f"Cancelled order: {order_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to cancel order: {e}")
            return False
