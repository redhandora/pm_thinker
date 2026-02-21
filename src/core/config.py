"""Configuration management module."""
import os
import yaml
from pathlib import Path
from dotenv import load_dotenv
from typing import Dict, Any


class Config:
    """Configuration manager for the arbitrage system."""

    def __init__(self, config_path: str = "config/config.yaml"):
        """Initialize configuration.

        Args:
            config_path: Path to YAML configuration file
        """
        # Load environment variables
        load_dotenv()

        # Load YAML config
        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        with open(config_file, 'r') as f:
            self._config = yaml.safe_load(f)

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by dot-notation key.

        Args:
            key: Configuration key (e.g., 'binance.symbol')
            default: Default value if key not found

        Returns:
            Configuration value
        """
        keys = key.split('.')
        value = self._config

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default

        return value if value is not None else default

    @property
    def binance_symbol(self) -> str:
        return self.get('binance.symbol', 'btcusdt')

    @property
    def binance_stream_type(self) -> str:
        return self.get('binance.stream_type', 'aggTrade')

    @property
    def volume_threshold(self) -> float:
        return self.get('signal.volume_threshold', 2.0)

    @property
    def price_threshold(self) -> float:
        return self.get('signal.price_threshold', 0.003)

    @property
    def lookback_seconds(self) -> int:
        return self.get('signal.lookback_seconds', 60)

    @property
    def trigger_window(self) -> int:
        return self.get('signal.trigger_window', 5)

    @property
    def chain_id(self) -> int:
        return self.get('polymarket.chain_id', 137)

    @property
    def max_entry_price(self) -> float:
        return self.get('polymarket.max_entry_price', 0.75)

    @property
    def take_profit(self) -> float:
        return self.get('polymarket.take_profit', 0.88)

    @property
    def stop_loss_ratio(self) -> float:
        return self.get('polymarket.stop_loss_ratio', 0.5)

    @property
    def trade_amount(self) -> float:
        return self.get('trading.trade_amount', 10)

    @property
    def max_slippage(self) -> float:
        return self.get('trading.max_slippage', 0.02)

    @property
    def max_positions(self) -> int:
        return self.get('risk.max_positions', 3)

    @property
    def daily_loss_limit(self) -> float:
        return self.get('risk.daily_loss_limit', 50)

    @property
    def polygon_rpc_url(self) -> str:
        url = os.getenv('POLYGON_RPC_URL')
        if not url:
            raise ValueError("POLYGON_RPC_URL not set in environment")
        return url

    @property
    def polygon_rpc_backup(self) -> str:
        return os.getenv('POLYGON_RPC_BACKUP', 'https://polygon-rpc.com')

    @property
    def private_key(self) -> str:
        key = os.getenv('PRIVATE_KEY')
        if not key:
            raise ValueError("PRIVATE_KEY not set in environment")
        return key
