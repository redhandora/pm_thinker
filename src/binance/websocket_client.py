"""Binance WebSocket client for real-time market data."""
import asyncio
import websockets
import json
from typing import Callable, Optional
from loguru import logger


class BinanceWebSocketClient:
    """WebSocket client for Binance market data streams."""

    def __init__(self, symbol: str = "btcusdt", stream_type: str = "aggTrade"):
        """Initialize WebSocket client.

        Args:
            symbol: Trading pair symbol (e.g., 'btcusdt')
            stream_type: Stream type ('aggTrade', 'kline_1m', etc.)
        """
        self.symbol = symbol.lower()
        self.stream_type = stream_type
        self.url = f"wss://stream.binance.com:9443/ws/{self.symbol}@{stream_type}"
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.running = False

    async def connect(self, callback: Callable):
        """Connect to WebSocket and start receiving data.

        Args:
            callback: Async function to handle incoming messages
        """
        self.running = True
        retry_count = 0
        max_retries = 5

        while self.running and retry_count < max_retries:
            try:
                logger.info(f"Connecting to Binance WebSocket: {self.url}")
                async with websockets.connect(self.url) as ws:
                    self.ws = ws
                    logger.info("Connected to Binance WebSocket")
                    retry_count = 0  # Reset on successful connection

                    while self.running:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=30.0)
                            data = json.loads(msg)
                            await callback(data)
                        except asyncio.TimeoutError:
                            # Send ping to keep connection alive
                            await ws.ping()
                            continue
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to decode message: {e}")
                            continue

            except websockets.exceptions.ConnectionClosed:
                logger.warning("WebSocket connection closed, reconnecting...")
                retry_count += 1
                await asyncio.sleep(min(retry_count * 2, 30))
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
                retry_count += 1
                await asyncio.sleep(min(retry_count * 2, 30))

        if retry_count >= max_retries:
            logger.error("Max retries reached, stopping WebSocket client")

    async def disconnect(self):
        """Disconnect from WebSocket."""
        self.running = False
        if self.ws:
            await self.ws.close()
            logger.info("Disconnected from Binance WebSocket")
