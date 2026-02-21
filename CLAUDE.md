# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Binance-signal-driven Polymarket arbitrage system that monitors BTC price volume breakouts on Binance and executes automated trades on Polymarket's 5-minute prediction markets. The system is event-driven, async-based, and designed for low-latency trading.

## Development Commands

### Setup and Installation
```bash
# Initial setup (creates venv, installs dependencies)
./setup.sh

# Manual installation
pip install -r requirements.txt

# Configure environment
cp config/.env.example .env
# Edit .env with POLYGON_RPC_URL and PRIVATE_KEY
```

### Running the Bot
```bash
# Dry-run mode (no real trades, recommended for testing)
python src/main.py --dry-run

# Production mode (executes real trades)
python src/main.py

# Custom config file
python src/main.py --config path/to/config.yaml
```

### Testing
```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_signal_detector.py -v

# Run with coverage
pytest --cov=src tests/

# Run single test
pytest tests/test_signal_detector.py::test_volume_spike_detection -v
```

### Monitoring
```bash
# View real-time logs
tail -f logs/trades.log      # Trade execution
tail -f logs/signals.log     # Signal detection
tail -f logs/errors.log      # Errors
tail -f logs/performance.log # Performance metrics

# View all logs
tail -f logs/*.log
```

## Architecture

### Data Flow
```
Binance WebSocket → Signal Detector → Market Scanner → Trader → Position Manager
                         ↓                                ↓
                    Metrics System                   Risk Controls
                         ↓                                ↓
                    Logger System                    Exit Logic
```

### Core Components

**1. Signal Detection Pipeline (`src/binance/`)**
- `websocket_client.py`: Maintains persistent WebSocket connection to Binance with auto-reconnect (5 retries, 30s timeout)
- `signal_detector.py`: Implements volume breakout algorithm using two deque buffers:
  - `trade_history`: 60-second baseline (maxlen=600)
  - `recent_trades`: 5-second trigger window (maxlen=50)
  - Detects when `volume_ratio > 2.0` AND `price_change > 0.003`
  - 10-second cooldown prevents duplicate signals

**2. Trading Execution (`src/polymarket/`)**
- `market_scanner.py`: Polls Polymarket Gamma API every 30s for active 5-min BTC markets
  - Filters by: "bitcoin"/"btc" in title, "price"/"above"/"below" keywords, ends in 0-10 minutes
- `trader.py`: Wraps py-clob-client for order execution
  - Must call `initialize()` before first use
  - Uses GTC (Good Till Cancelled) orders
- `position_manager.py`: Tracks positions with two exit strategies:
  - Take profit: Sell 50% at 0.88 price
  - Stop loss: Sell 100% if BTC retraces 50% from signal price

**3. Configuration System (`src/core/config.py`)**
- Three-layer hierarchy: Environment variables → YAML config → Code defaults
- Sensitive data (PRIVATE_KEY, POLYGON_RPC_URL) MUST be in `.env`, never in YAML
- Access via dot notation: `config.get('binance.symbol')`

**4. Logging System (`src/core/logger.py`)**
- Four categorized log files with loguru filters:
  - `trades.log`: Tagged with `TRADE=True` extra
  - `signals.log`: Tagged with `SIGNAL=True` extra
  - `errors.log`: Level ERROR and above
  - `performance.log`: Tagged with `PERF=True` extra
- Use helper functions: `log_trade()`, `log_signal()`, `log_performance()`

### Async Architecture

The bot runs three concurrent tasks in the main event loop:
1. **WebSocket receiver** (high priority): Processes every trade message
2. **Market scanner** (medium priority): Runs every 30 seconds
3. **Display updater** (low priority): Refreshes Rich UI every 1 second

All I/O operations are async. Never use blocking calls in the main event loop.

## Critical Implementation Details

### Signal Detection Algorithm
```python
# Baseline: average volume per second over 60s
baseline_volume_per_sec = sum(trade_history volumes) / time_span

# Recent: average volume per second over 5s
recent_volume_per_sec = sum(recent_trades volumes) / time_span

# Trigger conditions
volume_ratio = recent_volume_per_sec / baseline_volume_per_sec
price_change = (max_price - min_price) / min_price

if volume_ratio > threshold AND price_change > threshold:
    signal = "BULLISH" if last_price > first_price else "BEARISH"
```

### Position Exit Logic
```python
# Stop loss calculation
stop_loss_price = signal_price * (1 - stop_loss_ratio / 100)

# Exit conditions checked on EVERY WebSocket update:
# 1. Take profit: current_poly_price >= 0.88 → sell 50%
# 2. Stop loss: current_btc_price <= stop_loss_price → sell 100%
```

### Configuration Tuning
Key parameters in `config/config.yaml`:
- `signal.volume_threshold`: Lower = more signals (aggressive), Higher = fewer signals (conservative)
- `signal.price_threshold`: Minimum price movement to confirm breakout
- `polymarket.max_entry_price`: Never buy above this (default 0.75)
- `risk.max_positions`: Hard limit on concurrent positions

## Security Requirements

1. **Never commit sensitive data**: `.env` is in `.gitignore`, keep it that way
2. **Wallet isolation**: System includes balance check that raises error if wallet > 0.1 MATIC
3. **Private key format**: Must be 0x-prefixed, 66 characters (validated in config.py)
4. **Optional encryption**: Use `src/core/wallet.py` to encrypt private keys with Fernet

## Common Modifications

### Adding a New Signal Type
1. Create new detector class in `src/binance/` inheriting from base pattern
2. Implement `process_trade()` and `_check_signal()` methods
3. Update `ArbitrageBot.__init__()` to instantiate detector
4. Add configuration parameters to `config/config.yaml`

### Supporting New Markets (ETH, SOL)
1. Add new scanner method in `market_scanner.py` (e.g., `find_eth_5min_market()`)
2. Update filter logic in `_is_btc_5min_market()` or create new filter method
3. Modify `execute_trade()` to handle multiple market types
4. Consider creating market-specific position managers

### Changing Exit Strategy
Modify `position_manager.py::check_exit_conditions()`:
- Current logic: 50% at take_profit, 100% at stop_loss
- Alternative: Trailing stop, time-based exit, or dynamic targets

## Testing Strategy

- **Unit tests**: Focus on signal detection logic (see `tests/test_signal_detector.py`)
- **Integration tests**: Use `--dry-run` mode to test full pipeline without real trades
- **Production testing**: Start with small amounts (10-50 USDC) in dedicated test wallet

When writing tests for async code, use `pytest-asyncio` and mark with `@pytest.mark.asyncio`.

## Troubleshooting

### WebSocket Connection Issues
- Check `self.running` flag in `websocket_client.py`
- Verify retry logic hasn't exceeded max_retries (5)
- Ensure no firewall blocking wss://stream.binance.com:9443

### No Signals Detected
- Verify `trade_history` buffer has >= 60 items
- Check if market volatility meets thresholds
- Confirm signal cooldown hasn't blocked detection

### Trade Execution Failures
- Ensure trader is initialized: `trader.initialize()` called
- Check wallet USDC balance >= trade_amount
- Verify RPC node is responding (check rpc_latency metric)
- Review `logs/errors.log` for py-clob-client exceptions

### Market Scanner Returns None
- Polymarket may not have active 5-min BTC markets at all times
- Check API endpoint: https://gamma-api.polymarket.com/markets
- Verify filter conditions match current market naming conventions

## Performance Considerations

- **Memory**: Fixed-size deques prevent unbounded growth
- **Network**: WebSocket is persistent; avoid creating new connections
- **RPC calls**: Batch when possible, use paid tier (Alchemy/Infura) for production
- **Logging**: Categorized logs prevent I/O bottlenecks from single file writes

## Documentation

- `README.md`: User-facing quick start
- `USAGE.md`: Detailed operational guide
- `ARCHITECTURE.md`: Deep technical documentation (read this for implementation details)
- `QUICKREF.md`: Command reference card
