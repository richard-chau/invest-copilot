import os, requests, sqlite3
from datadog import initialize, statsd
from dotenv import load_dotenv

load_dotenv()

class Core:
    def __init__(self):
        # Use the specific endpoint provided by the user
        self.bark_base_url = "https://api.day.app/NQ5De3LhhX5vwxo38R5MB9"
        initialize(api_key=os.getenv("DD_API_KEY"), app_key=os.getenv("DD_APP_KEY"))
        self._init_db()

    def _init_db(self):
        os.makedirs("data", exist_ok=True)
        with sqlite3.connect("data/state.db") as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, val REAL)")

    def notify(self, title, msg, p0=False):
        print(f"[{title}] {msg}")
        if p0:
            try:
                # Bark API format: https://api.day.app/key/title/body
                url = f"{self.bark_base_url}/{title}/{msg}"
                requests.get(url, timeout=5)
            except Exception as e:
                print(f"Bark Error: {e}")
        statsd.event(title, msg)

    def snapshot(self, category, df):
        """Record decision context into DuckDB for post-mortem."""
        import duckdb
        try:
            with duckdb.connect("data/invest_copilot.db") as conn:
                # Store the signal context as a table or append
                table_name = f"snapshot_{category.lower()}"
                conn.execute(f"CREATE TABLE IF NOT EXISTS {table_name} AS SELECT * FROM df LIMIT 0")
                conn.execute(f"INSERT INTO {table_name} SELECT * FROM df")
        except Exception as e:
            print(f"Snapshot Error: {e}")

    def risk_check(self, amount, daily_pnl):
        if amount > 5000 or daily_pnl < -500:
            self.notify("RISK_BLOCK", "Limit exceeded", p0=True)
            return False
        return True

core = Core()
