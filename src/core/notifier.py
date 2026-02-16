import os
import requests
from datadog import initialize, statsd
from dotenv import load_dotenv

load_dotenv()

class Notifier:
    def __init__(self):
        # Bark setup
        self.bark_token = os.getenv("BARK_DEVICE_TOKEN")
        self.bark_url = f"https://api.day.app/{self.bark_token}"

        # Telegram setup
        self.tele_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.tele_chat_id = os.getenv("TELEGRAM_CHAT_ID")

        # Datadog setup
        options = {
            'api_key': os.getenv("DD_API_KEY"),
            'app_key': os.getenv("DD_APP_KEY")
        }
        initialize(**options)

    def notify_bark(self, title: str, body: str, group: str = "InvestCopilot", level: str = "active"):
        """P0: Bark for critical iOS push."""
        if not self.bark_token:
            return
        params = {
            "title": title,
            "body": body,
            "group": group,
            "level": level # active, timeSensitive, or passive
        }
        try:
            requests.get(self.bark_url, params=params, timeout=5)
        except Exception as e:
            print(f"Bark failed: {e}")

    def notify_telegram(self, message: str):
        """P1: Telegram for trade logs and flow."""
        if not (self.tele_token and self.tele_chat_id):
            return
        url = f"https://api.telegram.org/bot{self.tele_token}/sendMessage"
        payload = {"chat_id": self.tele_chat_id, "text": message}
        try:
            requests.post(url, json=payload, timeout=5)
        except Exception as e:
            print(f"Telegram failed: {e}")

    def metric(self, name: str, value: float, tags: list = None):
        """P2: Datadog for metrics/dashboards."""
        statsd.gauge(name, value, tags=tags)

    def event(self, title: str, text: str, alert_type: str = "info", tags: list = None):
        """Send important event to Datadog timeline."""
        statsd.event(title, text, alert_type=alert_type, tags=tags)

# Global Instance
notifier = Notifier()

if __name__ == "__main__":
    # Test notification
    print("Testing Bark...")
    notifier.notify_bark("MVP Test", "System Initialized - Nervous System OK")
