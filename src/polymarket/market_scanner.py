"""Polymarket market scanner for BTC 5-minute prediction markets."""
import aiohttp
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from loguru import logger

# Minimum seconds before market end to consider it tradeable
MIN_TIME_REMAINING = 60


class PolymarketScanner:
    """Scanner for finding active BTC 5-minute prediction markets."""

    def __init__(self):
        self.api_base = "https://clob.polymarket.com"
        self.gamma_api = "https://gamma-api.polymarket.com"
        self.current_market = None
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create a reusable aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def find_btc_5min_market(self) -> Optional[Dict[str, Any]]:
        """Find currently active BTC 5-minute prediction market."""
        try:
            session = await self._get_session()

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
        """Check if market is a BTC 5-minute prediction market."""
        try:
            question = market.get('question', '').lower()

            # Check for BTC/Bitcoin keywords
            if 'bitcoin' not in question and 'btc' not in question:
                return False

            # Check for price prediction keywords
            price_keywords = ('price', 'above', 'below', 'reach', 'hit', 'over', 'under')
            if not any(kw in question for kw in price_keywords):
                return False

            # Check end time
            end_date_str = market.get('end_date_iso')
            if not end_date_str:
                return False

            end_time = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
            now = datetime.now(timezone.utc)
            time_diff = (end_time - now).total_seconds()

            # Must have at least MIN_TIME_REMAINING seconds left, and end within 10 minutes
            return MIN_TIME_REMAINING < time_diff < 600

        except Exception as e:
            logger.debug(f"Error checking market: {e}")
            return False

    @staticmethod
    def _find_yes_token(tokens: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Find the YES token from a list of market tokens.

        Searches by outcome field first, falls back to first token.
        """
        for token in tokens:
            outcome = token.get('outcome', '').upper()
            if outcome == 'YES':
                return token

        # Fallback: first token (legacy behavior)
        return tokens[0] if tokens else None

    def _extract_market_info(self, market: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract relevant information from market data."""
        try:
            tokens = market.get('tokens', [])
            if not tokens:
                return None

            yes_token = self._find_yes_token(tokens)
            if not yes_token:
                return None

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
        """Get orderbook for a specific token."""
        try:
            session = await self._get_session()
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
