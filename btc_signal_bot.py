import requests
import json
import time
import os
from datetime import datetime

# ============================================
#   BURAYA ÖZ MƏLUMATLARINIZI YAZIN
# ============================================
TELEGRAM_TOKEN = "BURAYA_YENİ_TELEGRAM_TOKEN_YAZ"
CHAT_ID = "576868452"
ANTHROPIC_API_KEY = "BURAYA_ANTHROPIC_API_KEY_YAZ"
# ============================================

ALERT_THRESHOLD = 85
CHECK_INTERVAL = 300  # hər 5 dəqiqə


def get_btc_price():
    """CoinGecko-dan BTC qiyməti al"""
    try:
        url = "https://api.coingecko.com/api/v3/simple/price"
        params = {"ids": "bitcoin", "vs_currencies": "usd", "include_24hr_change": "true", "include_24hr_vol": "true", "include_high_low_24h": "true"}
        res = requests.get(url, params=params, timeout=10)
        data = res.json()["bitcoin"]
        return {
            "current": data["usd"],
            "change": data["usd_24h_change"],
            "high": data.get("usd_24h_high", data["usd"] * 1.02),
            "low": data.get("usd_24h_low", data["usd"] * 0.98),
        }
    except Exception as e:
        print(f"Qiymət xətası: {e}")
        return None


def get_signal_from_claude(btc):
    """Claude AI-dan siqnal al"""
    prompt = f"""You are a professional Bitcoin trading analyst.

BTC DATA:
- Price: ${btc['current']:,.2f}
- 24h Change: {btc['change']:.2f}%
- 24h High: ${btc['high']:,.2f}
- 24h Low: ${btc['low']:,.2f}

Analyze and return ONLY valid JSON, no extra text:
{{
  "action": "BUY",
  "confidence": 87,
  "entry_price": 103500,
  "stop_loss": 101200,
  "take_profit_1": 106000,
  "take_profit_2": 109000,
  "take_profit_3": 113000,
  "risk_reward": "1:2.8",
  "trend": "BULLISH",
  "risk_level": "MEDIUM",
  "reasoning": "Azerbaijani dilinde 2 cumle izah"
}}
Replace all values with your real analysis. action = BUY/SELL/HOLD only."""

    try:
        res = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"Content-Type": "application/json", "x-api-key": ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"},
            json={"model": "claude-sonnet-4-20250514", "max_tokens": 600, "messages": [{"role": "user", "content": prompt}]},
            timeout=30
        )
        text = res.json()["content"][0]["text"]
        json_str = text.strip()
        if "```" in json_str:
            json_str = json_str.split("```")[1].replace("json", "").strip()
        return json.loads(json_str)
    except Exception as e:
        print(f"Claude xətası: {e}")
        return None


def send_telegram(message):
    """Telegram mesajı göndər"""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        res = requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        if res.status_code == 200:
            print("✅ Telegram mesajı göndərildi")
        else:
            print(f"❌ Telegram xətası: {res.text}")
    except Exception as e:
        print(f"Telegram xətası: {e}")


def format_signal_message(sig, btc):
    """Telegram mesajını formatla"""
    action_icon = "🟢" if sig["action"] == "BUY" else "🔴" if sig["action"] == "SELL" else "🟡"
    trend_icon = "📈" if sig.get("trend") == "BULLISH" else "📉" if sig.get("trend") == "BEARISH" else "➡️"
    risk_icon = "🟢" if sig.get("risk_level") == "LOW" else "🟡" if sig.get("risk_level") == "MEDIUM" else "🔴"
    now = datetime.now().strftime("%d.%m.%Y %H:%M")

    return f"""
{action_icon} <b>BTC {sig['action']} SİQNALI</b>
━━━━━━━━━━━━━━━━━━
⏰ <b>Vaxt:</b> {now}
🎯 <b>Etibar:</b> {sig['confidence']}%
{trend_icon} <b>Trend:</b> {sig.get('trend','—')}
{risk_icon} <b>Risk:</b> {sig.get('risk_level','—')}

💰 <b>Cari Qiymət:</b> ${btc['current']:,.2f}
📥 <b>Giriş:</b> ${sig['entry_price']:,.2f}
🛑 <b>Stop Loss:</b> ${sig['stop_loss']:,.2f}
━━━━━━━━━━━━━━━━━━
🎯 <b>Hədəf 1:</b> ${sig['take_profit_1']:,.2f}
🎯 <b>Hədəf 2:</b> ${sig['take_profit_2']:,.2f}
🎯 <b>Hədəf 3:</b> ${sig['take_profit_3']:,.2f}
━━━━━━━━━━━━━━━━━━
📊 <b>Risk/Mükafat:</b> {sig.get('risk_reward','—')}

💬 <b>Analiz:</b>
{sig.get('reasoning','—')}

⚠️ <i>Bu məlumat məqsədi daşıyır. Maliyyə tövsiyəsi deyil.</i>
""".strip()


def main():
    print("🚀 BTC Signal Bot başladı...")
    send_telegram("🤖 <b>BTC Signal Bot aktiv oldu!</b>\nHər 5 dəqiqədə analiz ediləcək.\n85%+ siqnal gələndə xəbər verəcəyəm.")

    while True:
        try:
            now = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{now}] Analiz başlayır...")

            btc = get_btc_price()
            if not btc:
                print("BTC qiyməti alınmadı, 60 saniyə gözlənilir...")
                time.sleep(60)
                continue

            print(f"BTC: ${btc['current']:,.2f} ({btc['change']:+.2f}%)")

            sig = get_signal_from_claude(btc)
            if not sig:
                print("Siqnal alınmadı, növbəti dövrə keçilir...")
                time.sleep(CHECK_INTERVAL)
                continue

            print(f"Siqnal: {sig['action']} — {sig['confidence']}% etibar")

            if sig["confidence"] >= ALERT_THRESHOLD and sig["action"] != "HOLD":
                print(f"🔔 Yüksək etibar siqnalı! Telegram göndərilir...")
                msg = format_signal_message(sig, btc)
                send_telegram(msg)
            else:
                print(f"Etibar {sig['confidence']}% — hədd ({ALERT_THRESHOLD}%) keçilmədi, mesaj göndərilmir.")

        except Exception as e:
            print(f"Ümumi xəta: {e}")

        print(f"⏳ {CHECK_INTERVAL} saniyə gözlənilir...")
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
