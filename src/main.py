"""Main arbitrage bot application."""
import asyncio
import sys
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from loguru import logger

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from core.config import Config
from core.metrics import Metrics
from core.logger import setup_logger, log_trade, log_signal
from binance.websocket_client import BinanceWebSocketClient
from binance.signal_detector import SignalDetector
from polymarket.market_scanner import PolymarketScanner
from polymarket.trader import PolymarketTrader
from polymarket.position_manager import PositionManager


console = Console()


class ArbitrageBot:
    """Main arbitrage bot orchestrator."""

    def __init__(self, config: Config, dry_run: bool = False):
        """Initialize bot.

        Args:
            config: Configuration object
            dry_run: If True, don't execute real trades
        """
        self.config = config
        self.dry_run = dry_run
        self.metrics = Metrics()

        # Initialize components
        self.signal_detector = SignalDetector(
            volume_threshold=config.volume_threshold,
            price_threshold=config.price_threshold,
            lookback_seconds=config.lookback_seconds,
            trigger_window=config.trigger_window
        )

        self.scanner = PolymarketScanner()

        # Initialize trader (only if not dry run)
        if not dry_run:
            self.trader = PolymarketTrader(
                private_key=config.private_key,
                chain_id=config.chain_id
            )
            self.position_manager = PositionManager(
                trader=self.trader,
                take_profit=config.take_profit,
                stop_loss_ratio=config.stop_loss_ratio,
                max_positions=config.max_positions,
                daily_loss_limit=config.daily_loss_limit
            )
        else:
            self.trader = None
            self.position_manager = None
            logger.info("Running in DRY RUN mode - no real trades will be executed")

        self.running = False
        self.current_market = None

    async def on_binance_trade(self, trade_data: dict):
        """Handle incoming Binance trade data.

        Args:
            trade_data: Trade data from WebSocket
        """
        try:
            # Update metrics
            price = float(trade_data.get('p', 0))
            self.metrics.update_binance_price(price)

            # Process signal
            signal = self.signal_detector.process_trade(trade_data)

            if signal and signal['signal'] == "BULLISH":
                self.metrics.record_signal(signal['strength'])
                log_signal(
                    f"BULLISH signal: Volume {signal['volume_ratio']:.2f}x, "
                    f"Price change {signal['price_change']*100:.2f}%, "
                    f"BTC ${signal['current_price']:.2f}"
                )

                # Execute trade if conditions met
                await self.execute_trade(signal)

            # Check exit conditions for open positions
            if self.position_manager and self.current_market:
                for token_id in list(self.position_manager.positions.keys()):
                    await self.position_manager.check_exit_conditions(
                        token_id=token_id,
                        current_poly_price=self.metrics.current_poly_price,
                        current_btc_price=self.metrics.current_btc_price
                    )

        except Exception as e:
            logger.error(f"Error processing trade: {e}")

    async def execute_trade(self, signal: dict):
        """Execute trade based on signal.

        Args:
            signal: Signal dictionary from detector
        """
        try:
            # Check if we can open new position (includes daily loss limit check)
            if self.position_manager and not self.position_manager.can_open_position():
                if self.position_manager.is_trading_halted:
                    logger.warning(
                        f"Trading halted: daily loss ${self.position_manager.daily_pnl:.2f} "
                        f"exceeds limit -${self.config.daily_loss_limit:.2f}"
                    )
                else:
                    logger.warning(f"Max positions reached ({self.config.max_positions})")
                return

            # Find active market
            market = await self.scanner.find_btc_5min_market()
            if not market:
                logger.warning("No active BTC 5-minute market found")
                return

            self.current_market = market
            self.metrics.update_poly_price(market['current_price'])

            # Check price conditions
            if market['current_price'] >= self.config.max_entry_price:
                logger.info(
                    f"Market price too high: {market['current_price']:.4f} >= {self.config.max_entry_price}"
                )
                return

            # Check liquidity
            if market.get('liquidity', 0) < self.config.trade_amount * 2:
                logger.warning(f"Insufficient liquidity: ${market.get('liquidity', 0):.2f}")
                return

            logger.info(
                f"Executing trade: {market['question']} | "
                f"Price: {market['current_price']:.4f} | "
                f"Amount: ${self.config.trade_amount}"
            )

            if self.dry_run:
                logger.info("[DRY RUN] Would execute BUY order here")
                self.metrics.record_trade(success=True)
                return

            # Execute buy order
            result = await self.trader.buy_yes_token(
                token_id=market['token_id'],
                amount_usdc=self.config.trade_amount,
                max_price=self.config.max_entry_price
            )

            if result:
                # Record position
                self.position_manager.add_position(
                    token_id=market['token_id'],
                    entry_price=market['current_price'],
                    amount=result.get('size', 0),
                    signal_price=signal['current_price'],
                    market_end_time=market.get('end_time')
                )

                self.metrics.record_trade(success=True)
                self.metrics.active_positions = self.position_manager.get_active_position_count()

                log_trade(
                    f"BUY executed: {result.get('size', 0):.2f} shares @ "
                    f"${market['current_price']:.4f}"
                )
            else:
                self.metrics.record_trade(success=False)
                logger.error("Trade execution failed")

        except Exception as e:
            logger.error(f"Error executing trade: {e}")
            self.metrics.record_trade(success=False)

    async def periodic_market_scan(self):
        """Periodically scan for active markets."""
        while self.running:
            try:
                market = await self.scanner.find_btc_5min_market()
                if market:
                    self.current_market = market
                    self.metrics.update_poly_price(market['current_price'])
            except Exception as e:
                logger.error(f"Error in market scan: {e}")

            await asyncio.sleep(30)

    def generate_display(self) -> Layout:
        """Generate rich display layout.

        Returns:
            Rich Layout object
        """
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="body"),
            Layout(name="footer", size=7)
        )

        # Header
        mode = "[red]DRY RUN[/red]" if self.dry_run else "[green]LIVE[/green]"
        layout["header"].update(
            Panel(
                f"[bold cyan]Polymarket Arbitrage Bot[/bold cyan] | Mode: {mode}",
                style="bold white on blue"
            )
        )

        # Body - Metrics table
        table = Table(title="Real-time Metrics", show_header=True, header_style="bold magenta")
        table.add_column("Metric", style="cyan", width=25)
        table.add_column("Value", style="yellow", width=30)

        metrics_dict = self.metrics.to_dict()
        for key, value in metrics_dict.items():
            table.add_row(key.replace('_', ' ').title(), str(value))

        layout["body"].update(Panel(table, title="[bold]System Status[/bold]"))

        # Footer - Current market
        if self.current_market:
            market_info = (
                f"[bold]Current Market:[/bold]\n"
                f"Question: {self.current_market.get('question', 'N/A')}\n"
                f"Price: ${self.current_market.get('current_price', 0):.4f}\n"
                f"Volume: ${self.current_market.get('volume', 0):.2f}\n"
                f"Ends: {self.current_market.get('end_time', 'N/A')}"
            )
        else:
            market_info = "[yellow]No active market found[/yellow]"

        layout["footer"].update(Panel(market_info, title="[bold]Market Info[/bold]"))

        return layout

    async def run(self):
        """Start the bot."""
        self.running = True

        logger.info("Starting Polymarket Arbitrage Bot")
        logger.info(f"Config: Volume threshold={self.config.volume_threshold}x, "
                   f"Price threshold={self.config.price_threshold*100}%")

        # Initialize trader
        if not self.dry_run:
            try:
                self.trader.initialize()
                balance = await self.trader.get_balance()
                logger.info(f"Wallet balance: ${balance:.2f} USDC")

                if balance < self.config.trade_amount:
                    logger.error(f"Insufficient balance: ${balance:.2f} < ${self.config.trade_amount}")
                    return
            except Exception as e:
                logger.error(f"Failed to initialize trader: {e}")
                return

        # Start background tasks
        market_scan_task = asyncio.create_task(self.periodic_market_scan())

        # Start WebSocket with live display
        ws_client = BinanceWebSocketClient(
            symbol=self.config.binance_symbol,
            stream_type=self.config.binance_stream_type
        )

        display_task = None
        try:
            with Live(self.generate_display(), refresh_per_second=1, console=console) as live:
                async def update_display():
                    while self.running:
                        live.update(self.generate_display())
                        await asyncio.sleep(1)

                display_task = asyncio.create_task(update_display())

                # Start WebSocket connection
                await ws_client.connect(self.on_binance_trade)

        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.running = False
            if display_task is not None:
                display_task.cancel()
            market_scan_task.cancel()
            await ws_client.disconnect()
            await self.scanner.close()

            logger.info("Bot stopped")
            logger.info(f"Final metrics: {self.metrics.to_dict()}")


async def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Polymarket Arbitrage Bot")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in dry-run mode (no real trades)"
    )
    parser.add_argument(
        "--config",
        default="config/config.yaml",
        help="Path to config file"
    )

    args = parser.parse_args()

    # Setup logging
    setup_logger()

    try:
        # Load configuration
        config = Config(args.config)

        # Create and run bot
        bot = ArbitrageBot(config, dry_run=args.dry_run)
        await bot.run()

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
