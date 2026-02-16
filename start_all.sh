#!/bin/bash
echo "🌟 Starting Invest-Copilot Full Stack..."

# 1. Start Backend API
echo "🔌 Starting Backend API on port 8000..."
python3 server.py &

# 2. Start Trading Engine
echo "🤖 Starting Trading Engine (with Safety Backtest)..."
python3 main.py &

# 3. Final instruction
echo "✅ Backend and Engine are running in background."
echo "🔗 Access API at: http://localhost:8000/api/account"
echo "📊 Dashboard is ready. (To view full UI, run a local web server in 'dashboard' folder)"
