"""Unit tests for signal detector."""
import pytest
from src.binance.signal_detector import SignalDetector


def test_signal_detector_initialization():
    """Test signal detector initialization."""
    detector = SignalDetector(
        volume_threshold=2.0,
        price_threshold=0.003,
        lookback_seconds=60,
        trigger_window=5
    )

    assert detector.volume_threshold == 2.0
    assert detector.price_threshold == 0.003
    assert detector.lookback_seconds == 60
    assert detector.trigger_window == 5


def test_no_signal_with_insufficient_data():
    """Test that no signal is generated with insufficient data."""
    detector = SignalDetector(volume_threshold=2.0, price_threshold=0.003)

    # Process only a few trades
    for i in range(5):
        signal = detector.process_trade({
            'T': i * 1000,
            'p': '50000',
            'q': '0.1'
        })
        assert signal is None


def test_volume_spike_detection():
    """Test detection of volume spike with price movement."""
    detector = SignalDetector(volume_threshold=2.0, price_threshold=0.003)

    # Simulate 60 seconds of normal trading
    base_time = 1000000000000  # milliseconds
    for i in range(60):
        detector.process_trade({
            'T': base_time + i * 1000,
            'p': '50000',
            'q': '0.1'
        })

    # Simulate volume spike with price increase
    for i in range(5):
        signal = detector.process_trade({
            'T': base_time + (60 + i) * 1000,
            'p': str(50000 + i * 50),  # Price increasing
            'q': '0.5'  # 5x volume
        })

    # Should detect bullish signal
    assert signal is not None
    assert signal['signal'] == 'BULLISH'
    assert signal['volume_ratio'] > 2.0
    assert signal['price_change'] > 0.003


def test_bearish_signal_detection():
    """Test detection of bearish signal."""
    detector = SignalDetector(volume_threshold=2.0, price_threshold=0.003)

    # Simulate normal trading
    base_time = 1000000000000
    for i in range(60):
        detector.process_trade({
            'T': base_time + i * 1000,
            'p': '50000',
            'q': '0.1'
        })

    # Simulate volume spike with price decrease
    for i in range(5):
        signal = detector.process_trade({
            'T': base_time + (60 + i) * 1000,
            'p': str(50000 - i * 50),  # Price decreasing
            'q': '0.5'
        })

    # Should detect bearish signal
    assert signal is not None
    assert signal['signal'] == 'BEARISH'


def test_signal_cooldown():
    """Test that signals respect cooldown period."""
    detector = SignalDetector(volume_threshold=2.0, price_threshold=0.003)
    detector.signal_cooldown = 10  # 10 second cooldown

    # Generate first signal
    base_time = 1000000000000
    for i in range(60):
        detector.process_trade({
            'T': base_time + i * 1000,
            'p': '50000',
            'q': '0.1'
        })

    for i in range(5):
        signal = detector.process_trade({
            'T': base_time + (60 + i) * 1000,
            'p': str(50000 + i * 50),
            'q': '0.5'
        })

    assert signal is not None

    # Try to generate another signal immediately (should be blocked)
    for i in range(5):
        signal2 = detector.process_trade({
            'T': base_time + (65 + i) * 1000,
            'p': str(50250 + i * 50),
            'q': '0.5'
        })

    assert signal2 is None  # Should be blocked by cooldown


def test_invalid_trade_data():
    """Test handling of invalid trade data."""
    detector = SignalDetector()

    # Missing fields
    signal = detector.process_trade({})
    assert signal is None

    # Invalid price
    signal = detector.process_trade({
        'T': 1000000000000,
        'p': 'invalid',
        'q': '0.1'
    })
    assert signal is None


def test_reset():
    """Test detector reset functionality."""
    detector = SignalDetector()

    # Add some data
    for i in range(10):
        detector.process_trade({
            'T': i * 1000,
            'p': '50000',
            'q': '0.1'
        })

    assert len(detector.trade_history) > 0

    # Reset
    detector.reset()

    assert len(detector.trade_history) == 0
    assert len(detector.recent_trades) == 0
    assert detector.last_signal_time == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
