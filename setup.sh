#!/bin/bash

# Quick start script for Polymarket Arbitrage Bot

echo "=== Polymarket Arbitrage Bot Setup ==="
echo ""

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found. Creating from template..."
    cp config/.env.example .env
    echo "✓ Created .env file"
    echo ""
    echo "Please edit .env and add your:"
    echo "  - POLYGON_RPC_URL (get from Alchemy/Infura)"
    echo "  - PRIVATE_KEY (test wallet only!)"
    echo ""
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "=== Setup Complete ==="
echo ""
echo "To run the bot:"
echo "  1. Test mode (recommended first):  python src/main.py --dry-run"
echo "  2. Live mode:                      python src/main.py"
echo ""
echo "To run tests:"
echo "  pytest tests/ -v"
echo ""
