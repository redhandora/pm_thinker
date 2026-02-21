"""Polymarket market scanner for BTC 5-minute prediction markets."""
import aiohttp
from typing import Optional, Dict, Any
from datetime import datetime, timedelta, timezone
from loguru import logger


class PolymarketScanner:
    """Scanner for finding active BTC 5-minute prediction markets."""

    def __init__(self):
        """Initialize market scanner."""
        self.api_base = "https://clob.polymarket.com"
        self.gamma_api = "https://gamma-api.polymarket.com"
        self.current_market = None
        self.last_scan_time = 0
        self.scan_interval = 30  # seconds

    async def find_btc_5min_market(self) -> Optional[Dict[str, Any]]:
        """Find currently active BTC 5-minute prediction market.

        Returns:
            Market information dict or None if not found
        """
        try:
            async with aiohttp.ClientSession() as session:
                # Search for active markets
                url = f"{self.gamma_api}/markets"
                params = {
                    "active": "true",
                    "closed": "false",
                    "limit": 100
                }

                async with session.get(url, params=params) as resp:
                    if resp.status != 200:
                        logger.error(f"Failed to fetch markets: {resp.status}")
                        return None

                    markets = await resp.json()

                # Filter for BTC 5-minute markets
                for market in markets:
                    if self._is_btc_5min_market(market):
                        market_info = self._extract_market_info(market)
                        if market_info:
                            logger.info(
                                f"Found BTC 5min market: {market_info['question']} | "
                                f"Price: {market_info['current_price']:.4f} | "
                                f"Ends: {market_info['end_time']}"
                            )
                            self.current_market = market_info
                            return market_info

                logger.warning("No active BTC 5-minute market found")
                return None

        except Exception as e:
            logger.error(f"Error scanning markets: {e}")
            return None

    def _is_btc_5min_market(self, market: Dict[str, Any]) -> bool:
        """Check if market is a BTC 5-minute prediction market.

        Args:
            market: Market data from API

        Returns:
            True if this is a BTC 5-minute market
        """
        try:
            question = market.get('question', '').lower()

            # Check for BTC/Bitcoin keywords
            if 'bitcoin' not in question and 'btc' not in question:
                return False

            # Check for price prediction keywords
            if 'price' not in question and 'above' not in question and 'below' not in question:
                return False

            # Check end time (should be within next 10 minutes)
            end_date_str = market.get('end_date_iso')
            if not end_date_str:
                return False

            end_time = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
            now = datetime.now(timezone.utc)
            time_diff = (end_time - now).total_seconds()

            # Market should end in 0-10 minutes
            return 0 < time_diff < 600

        except Exception as e:
            logger.debug(f"Error checking market: {e}")
            return False

    def _extract_market_info(self, market: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract relevant information from market data.

        Args:
            market: Raw market data

        Returns:
            Processed market information
        """
        try:
            # Get YES token (usually first token)
            tokens = market.get('tokens', [])
            if not tokens:
                return None

            yes_token = tokens[0]

            return {
                'condition_id': market.get('condition_id'),
                'token_id': yes_token.get('token_id'),
                'question': market.get('question'),
                'current_price': float(yes_token.get('price', 0)),
                'end_time': market.get('end_date_iso'),
                'market_slug': market.get('market_slug'),
                'volume': float(market.get('volume', 0)),
                'liquidity': float(market.get('liquidity', 0))
            }

        except (KeyError, ValueError, TypeError) as e:
            logger.error(f"Error extracting market info: {e}")
            return None

    async def get_market_orderbook(self, token_id: str) -> Optional[Dict[str, Any]]:
        """Get orderbook for a specific token.

        Args:
            token_id: Token ID to query

        Returns:
            Orderbook data
        """
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.api_base}/book"
                params = {"token_id": token_id}

                async with session.get(url, params=params) as resp:
                    if resp.status != 200:
                        return None

                    orderbook = await resp.json()
                    return orderbook

        except Exception as e:
            logger.error(f"Error fetching orderbook: {e}")
            return None
