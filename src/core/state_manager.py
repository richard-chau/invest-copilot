import sqlite3
import os
from datetime import datetime

class StateManager:
    def __init__(self, db_path="data/state.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Positions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS positions (
                account_id TEXT,
                symbol TEXT,
                qty REAL,
                avg_price REAL,
                strategy TEXT,
                last_updated TIMESTAMP,
                PRIMARY KEY (account_id, symbol)
            )
        ''')
        
        # Orders table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                account_id TEXT,
                symbol TEXT,
                qty REAL,
                side TEXT,
                status TEXT,
                strategy TEXT,
                created_at TIMESTAMP
            )
        ''')
        
        # Risk / Account Daily Metrics
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS account_metrics (
                account_id TEXT PRIMARY KEY,
                equity REAL,
                daily_pnl REAL,
                max_drawdown REAL,
                last_updated TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()

    def update_position(self, account_id, symbol, qty, avg_price, strategy):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO positions (account_id, symbol, qty, avg_price, strategy, last_updated)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (account_id, symbol, qty, avg_price, strategy, datetime.now()))
        conn.commit()
        conn.close()

    def get_positions(self, strategy=None):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        if strategy:
            cursor.execute("SELECT * FROM positions WHERE strategy = ?", (strategy,))
        else:
            cursor.execute("SELECT * FROM positions")
        rows = cursor.fetchall()
        conn.close()
        return rows

# Global Instance
state_manager = StateManager()
