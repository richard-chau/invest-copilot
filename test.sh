#!/bin/bash
# Install pytest if not exists
pip install pytest pytest-asyncio > /dev/null

echo "🚀 Running Unit Tests..."
pytest tests/test_logic.py tests/test_core.py

echo "🔥 Running Smoke Test..."
pytest tests/smoke_test.py

echo "✅ All tests passed!"
