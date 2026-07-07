FitPilot AI V5 - Tam AI + Fotoğraf Tanıma

Bu sürüm:
- Telegram text mesajlarını AI ile kalori/makroya çevirir.
- Yemek fotoğrafı gönderince görselden tahmin yapar.
- /durum, /su, /kilo, /antrenman, /plan, /reset komutları var.
- Render Web Service port hatası için health server içerir.

GitHub'a 3 dosyayı ana dizine yükle:
- bot.py
- requirements.txt
- README.md

Render:
Build Command:
pip install -r requirements.txt

Start Command:
python bot.py

Environment Variables:
TELEGRAM_BOT_TOKEN = BotFather token
OPENAI_API_KEY = OpenAI API key
OPENAI_MODEL = gpt-4.1-mini

Not:
OPENAI_API_KEY olmazsa tam AI ve fotoğraf tanıma çalışmaz.
