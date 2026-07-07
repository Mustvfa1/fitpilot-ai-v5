import os
import json
import re
import time
import base64
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN eksik.")

TG_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
DATA_FILE = Path("data.json")

TARGET = {"cal": 2750, "protein": 200, "carb": 330, "fat": 70, "water_l": 4.0}

LOCAL_FOOD_DB = {
    "yumurta": {"cal":75,"protein":6,"carb":1,"fat":5},
    "muz": {"cal":105,"protein":1,"carb":27,"fat":0},
    "whey": {"cal":120,"protein":24,"carb":3,"fat":2},
    "protein tozu": {"cal":120,"protein":24,"carb":3,"fat":2},
    "yulaf": {"cal":389,"protein":17,"carb":66,"fat":7},
    "tavuk": {"cal":165,"protein":31,"carb":0,"fat":4},
    "tavuk göğsü": {"cal":165,"protein":31,"carb":0,"fat":4},
    "pirinç": {"cal":130,"protein":3,"carb":28,"fat":0},
    "pilav": {"cal":165,"protein":3,"carb":31,"fat":3},
    "bulgur": {"cal":83,"protein":3,"carb":19,"fat":0},
    "makarna": {"cal":158,"protein":6,"carb":31,"fat":1},
    "patates": {"cal":87,"protein":2,"carb":20,"fat":0},
    "yoğurt": {"cal":61,"protein":3.5,"carb":5,"fat":3},
    "süzme yoğurt": {"cal":100,"protein":8,"carb":4,"fat":5},
    "lor": {"cal":90,"protein":17,"carb":3,"fat":1},
    "dana": {"cal":220,"protein":26,"carb":0,"fat":12},
    "kıyma": {"cal":250,"protein":25,"carb":0,"fat":17},
    "ton balığı": {"cal":130,"protein":29,"carb":0,"fat":1},
    "lahmacun": {"cal":450,"protein":18,"carb":55,"fat":18},
    "tost": {"cal":350,"protein":18,"carb":35,"fat":15},
    "döner": {"cal":650,"protein":35,"carb":65,"fat":25},
    "tavuk döner": {"cal":520,"protein":35,"carb":55,"fat":18},
    "iskender": {"cal":1050,"protein":45,"carb":95,"fat":55},
    "pizza": {"cal":285,"protein":12,"carb":36,"fat":10},
    "hamburger": {"cal":550,"protein":25,"carb":45,"fat":30},
    "ayran": {"cal":80,"protein":5,"carb":6,"fat":4},
}

WORKOUTS = {
    0: "Pazartesi — Üst Vücut\n• SM Incline Bench Press 3x6-8-10 RPT\n• Weighted Pull-Up 3x6-8-10 RPT\n• Machine Shoulder Press 3x8-10\n• Seated Cable Row 2x10 + RP\n• DB Lateral Raise 3x12 + RP\n• Rope Pushdown 2x12 + RP\n• EZ Bar Curl 2x12 + RP\n• 15 dk kardiyo",
    1: "Salı — Alt Vücut\n• Back Squat 3x6-8-10 RPT\n• Leg Extension 2x12 + RP\n• Leg Curl 2x12 + RP\n• Walking Lunge 2x20\n• Adductor + Abductor SS\n• Seated Calf Raise 4x15\n• 15 dk kardiyo",
    2: "Çarşamba — Dinlenme\n• Hafif yürüyüş / esneme",
    3: "Perşembe — Omuz + Triceps\n• Machine Shoulder Press 2x8-10 RPT\n• Front Raise 2x10 + DS\n• Lateral Raise 3x12 + RP\n• Reverse Pec Deck 3x15\n• Triceps Rope Pushdown 3x12 + RP\n• 15 dk kardiyo",
    4: "Cuma — Sırt + Biceps\n• Reverse Grip Lat Pulldown 3x6-8-10 RPT\n• Chest Supported DB Row 3x8-10\n• Wide Grip Cable Row 3x10\n• Straight Arm Pulldown 2x12 + RP\n• Reverse EZ Bar Curl 3x12 + RP\n• 15 dk kardiyo",
    5: "Cumartesi — Göğüs\n• SM Incline Bench Press 3x6-8-10 RPT\n• Machine Pec Deck 3x10\n• Machine Chest Press 2x12 + RP\n• Cable Fly + Push-Up SS 3x12\n• 15 dk kardiyo",
    6: "Pazar — Dinlenme\n• Hafif yürüyüş / esneme",
}

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"FitPilot AI V5 is running"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, fmt, *args):
        return

def start_health_server():
    port = int(os.getenv("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    print(f"Health server running on port {port}")
    server.serve_forever()

def today_key():
    return datetime.now().strftime("%Y-%m-%d")

def load_data():
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def get_day(chat_id):
    data = load_data()
    cid = str(chat_id)
    day = today_key()
    data.setdefault(cid, {})
    data[cid].setdefault(day, {"foods": [], "water": 0, "weight": None, "pending_photo": None})
    save_data(data)
    return data, data[cid][day]

def empty():
    return {"cal": 0, "protein": 0, "carb": 0, "fat": 0}

def add(a, b):
    for k in a:
        a[k] += float(b.get(k, 0) or 0)

def totals(day):
    t = empty()
    for f in day.get("foods", []):
        add(t, f)
    return t

def remaining(day):
    t = totals(day)
    return {k: TARGET[k] - t[k] for k in ["cal", "protein", "carb", "fat"]}

def fmt(m):
    return f"{round(m['cal'])} kcal | P {round(m['protein'])}g | K {round(m['carb'])}g | Y {round(m['fat'])}g"

def send_message(chat_id, text):
    try:
        requests.post(f"{TG_API}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=30)
    except Exception as e:
        print("send error:", repr(e))

def clean_text(text):
    return (text or "").lower().replace("ğ","g").replace("ü","u").replace("ş","s").replace("ı","i").replace("ö","o").replace("ç","c")

def local_parse(text):
    lower = clean_text(text)
    found = []
    spans = []
    aliases = {clean_text(k): k for k in LOCAL_FOOD_DB}

    for cname, real_name in sorted(aliases.items(), key=lambda x: len(x[0]), reverse=True):
        vals = LOCAL_FOOD_DB[real_name]
        pattern = r"(?:(\d+(?:[.,]\d+)?)\s*(g|gr|gram|adet|dilim|olcek|ölçek|porsiyon|kutu|orta)?\s*)?" + re.escape(cname)
        for m in re.finditer(pattern, lower):
            start, end = m.span()
            if any(not (end <= a or start >= b) for a, b in spans):
                continue
            amount_raw = m.group(1)
            unit = m.group(2) or ""
            amount = float(amount_raw.replace(",", ".")) if amount_raw else 1.0

            if unit in ["g", "gr", "gram"]:
                mult = amount / 100
            else:
                mult = amount

            item = {
                "name": f"{amount:g} {unit} {real_name}".strip(),
                "cal": vals["cal"] * mult,
                "protein": vals["protein"] * mult,
                "carb": vals["carb"] * mult,
                "fat": vals["fat"] * mult,
            }
            found.append(item)
            spans.append((start, end))

    total = empty()
    for item in found:
        add(total, item)
    return found, total

def extract_output_text(data):
    if data.get("output_text"):
        return data["output_text"]
    parts = []
    for item in data.get("output", []):
        for c in item.get("content", []):
            if "text" in c:
                parts.append(c["text"])
    return "\n".join(parts)

def openai_items_from_text(text):
    if not OPENAI_API_KEY:
        return None

    prompt = f"""
Sen Türkçe bir fitness kalori takip asistanısın.
Kullanıcının yediğini doğal dilden analiz et.
Yaklaşık kalori ve makroları hesapla.
Sadece JSON döndür, başka hiçbir açıklama yazma.

JSON formatı:
{{
  "items":[
    {{"name":"yemek adı ve porsiyon tahmini","cal":0,"protein":0,"carb":0,"fat":0}}
  ],
  "confidence":"low|medium|high",
  "note":"çok kısa not"
}}

Kullanıcı hedefi:
2750 kcal, 200g protein, 330g karbonhidrat, 70g yağ.
Kullanıcı metni: {text}
""".strip()

    return call_openai_food(prompt)

def openai_items_from_image(image_bytes, caption=""):
    if not OPENAI_API_KEY:
        return None

    b64 = base64.b64encode(image_bytes).decode("utf-8")
    data_url = f"data:image/jpeg;base64,{b64}"

    prompt = f"""
Bu yemek fotoğrafını analiz et.
Görseldeki yemekleri, tahmini porsiyonları, kaloriyi ve makroları hesapla.
Türkiye porsiyonlarını düşün.
Emin değilsen makul tahmin yap, confidence alanını düşür.
Sadece JSON döndür.

JSON formatı:
{{
  "items":[
    {{"name":"yemek adı ve porsiyon tahmini","cal":0,"protein":0,"carb":0,"fat":0}}
  ],
  "confidence":"low|medium|high",
  "note":"çok kısa not"
}}

Kullanıcının fotoğraf açıklaması: {caption}
""".strip()

    try:
        res = requests.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": OPENAI_MODEL,
                "input": [{
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt},
                        {"type": "input_image", "image_url": data_url}
                    ]
                }]
            },
            timeout=60
        )
        res.raise_for_status()
        out = extract_output_text(res.json())
        return parse_ai_json(out)
    except Exception as e:
        print("openai image error:", repr(e))
        return None

def call_openai_food(prompt):
    try:
        res = requests.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
            json={"model": OPENAI_MODEL, "input": prompt},
            timeout=45
        )
        res.raise_for_status()
        out = extract_output_text(res.json())
        return parse_ai_json(out)
    except Exception as e:
        print("openai text error:", repr(e))
        return None

def parse_ai_json(out):
    try:
        match = re.search(r"\{.*\}", out, re.S)
        if not match:
            return None
        parsed = json.loads(match.group(0))
        items = []
        total = empty()
        for item in parsed.get("items", []):
            clean = {
                "name": str(item.get("name", "Öğün")),
                "cal": float(item.get("cal", 0) or 0),
                "protein": float(item.get("protein", 0) or 0),
                "carb": float(item.get("carb", 0) or 0),
                "fat": float(item.get("fat", 0) or 0),
                "confidence": parsed.get("confidence", "medium"),
                "note": parsed.get("note", "")
            }
            items.append(clean)
            add(total, clean)
        if items:
            return items, total, parsed.get("confidence", "medium"), parsed.get("note", "")
    except Exception as e:
        print("json parse error:", repr(e), out[:500])
    return None

def add_items_to_day(chat_id, items, source="AI"):
    data, day = get_day(chat_id)
    for item in items:
        item["source"] = source
    day["foods"].extend(items)
    save_data(data)
    return day

def reply_after_add(day, items, prefix="✅ Ekledim"):
    t, rem = totals(day), remaining(day)
    msg = prefix + ":\n"
    for item in items:
        msg += f"• {item['name']}: {fmt(item)}\n"

    conf = items[0].get("confidence")
    note = items[0].get("note")
    if conf or note:
        msg += f"\nTahmin güveni: {conf or 'medium'}"
        if note:
            msg += f"\nNot: {note}"

    msg += f"\n\n📊 Toplam: {fmt(t)}"
    msg += f"\n🎯 Kalan: {fmt(rem)}\n\n"

    if rem["cal"] < 0:
        msg += "⚠️ Kaloriyi aştın. Kalan gün ekstra atıştırma yapma."
    elif rem["fat"] < 0:
        msg += "⚠️ Yağ hedefini aştın. Kalan öğünleri yağsız protein + salata yap."
    elif rem["protein"] > 70:
        msg += "🥩 Protein geride. Tavuk, whey, lor veya yoğurt ekle."
    else:
        msg += "🟢 Gidiş iyi."
    return msg

def recommendation(chat_id):
    _, day = get_day(chat_id)
    rem = remaining(day)
    if OPENAI_API_KEY:
        prompt = f"""
Sen Mustafa'nın kişisel fitness koçusun.
Hedef: 2750 kcal, 200 protein, 330 karbonhidrat, 70 yağ.
Bugün kalan makrolar: {json.dumps(rem, ensure_ascii=False)}
Türkçe, pratik, gramajlı 2-3 öğün öner.
Kısa yaz.
"""
        try:
            res = requests.post(
                "https://api.openai.com/v1/responses",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
                json={"model": OPENAI_MODEL, "input": prompt},
                timeout=45
            )
            res.raise_for_status()
            return extract_output_text(res.json())
        except Exception as e:
            print("recommend ai error:", repr(e))

    # fallback
    if rem["protein"] > 80:
        return f"Protein geride. 200g tavuk + 180g pirinç + salata öneririm.\nKalan: {fmt(rem)}"
    if rem["cal"] < 300:
        return f"Kalori az kaldı. 200g yoğurt veya lor + salata iyi olur.\nKalan: {fmt(rem)}"
    return f"Dengen iyi. 200g tavuk/dana + patates + yoğurt iyi gider.\nKalan: {fmt(rem)}"

def handle_command(chat_id, text):
    cmd = text.split()[0].lower()
    args = text.split()[1:]
    data, day = get_day(chat_id)

    if cmd == "/start":
        ai_status = "AÇIK ✅" if OPENAI_API_KEY else "KAPALI ❌ (OPENAI_API_KEY ekle)"
        return (
            f"FitPilot AI V5 hazır 🟢\nAI durumu: {ai_status}\n\n"
            "Yaz:\n"
            "• annem menemen yaptı 3 dilim ekmekle yedim\n"
            "• 2 lahmacun 1 ayran\n"
            "• bugün ne yesem\n"
            "• yemek fotoğrafı gönder\n\n"
            "Komutlar:\n/durum\n/su\n/kilo 91.4\n/antrenman\n/plan\n/reset\n\n"
            f"Hedef: {TARGET['cal']} kcal | P {TARGET['protein']}g | K {TARGET['carb']}g | Y {TARGET['fat']}g"
        )

    if cmd == "/durum":
        t, rem = totals(day), remaining(day)
        return f"📊 Bugünkü durum\n\nAlınan: {fmt(t)}\nKalan: {fmt(rem)}\nSu: {day.get('water',0)} / {TARGET['water_l']} L"

    if cmd == "/su":
        day["water"] = round(float(day.get("water", 0)) + 0.5, 1)
        save_data(data)
        return f"💧 Su eklendi: {day['water']} / {TARGET['water_l']} L"

    if cmd == "/kilo":
        if not args:
            return "Örnek: /kilo 91.4"
        day["weight"] = args[0]
        save_data(data)
        return f"⚖️ Kilo kaydedildi: {args[0]} kg"

    if cmd == "/antrenman":
        return "🏋️ Bugünkü antrenman:\n\n" + WORKOUTS[datetime.now().weekday()]

    if cmd == "/plan":
        return (
            "📋 Günlük örnek plan\n\n"
            "1) 100g yulaf + whey + muz\n"
            "2) 200g tavuk + 180g pirinç + salata\n"
            "3) 1 whey + 1 muz\n"
            "4) 200g dana/tavuk + 300g patates + yoğurt"
        )

    if cmd == "/reset":
        data[str(chat_id)][today_key()] = {"foods": [], "water": 0, "weight": None, "pending_photo": None}
        save_data(data)
        return "Bugünkü kayıtlar sıfırlandı ✅"

    return "Bu komutu bilmiyorum. /start yaz."

def handle_text(chat_id, text):
    lower = clean_text(text)

    if any(x in lower for x in ["bugun ne yesem", "ne yesem", "ne yemeliyim", "ne yiyim", "menu hazirla"]):
        return recommendation(chat_id)

    # Önce AI, yoksa lokal fallback
    ai_result = openai_items_from_text(text)
    if ai_result:
        items, total, confidence, note = ai_result
        day = add_items_to_day(chat_id, items, "AI-text")
        return reply_after_add(day, items, "🤖 AI ile hesapladım ve ekledim")

    found, _ = local_parse(text)
    if found:
        day = add_items_to_day(chat_id, found, "local")
        return reply_after_add(day, found, "✅ Lokal veritabanıyla ekledim")

    if not OPENAI_API_KEY:
        return (
            "Şu an tam AI kapalı. OPENAI_API_KEY eklenmediği için her şeyi anlayamam.\n"
            "Render > Environment kısmına OPENAI_API_KEY ekleyince doğal dil + fotoğraf tanıma açılır."
        )

    return "Bunu anlayamadım. Biraz daha açık yaz veya fotoğraf gönder."

def get_file_bytes(file_id):
    info = requests.get(f"{TG_API}/getFile", params={"file_id": file_id}, timeout=30).json()
    file_path = info["result"]["file_path"]
    url = f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{file_path}"
    return requests.get(url, timeout=60).content

def handle_photo(chat_id, message):
    if not OPENAI_API_KEY:
        return "Fotoğraf tanıma için OPENAI_API_KEY gerekiyor. Render > Environment kısmına ekle."

    photos = message.get("photo", [])
    if not photos:
        return "Fotoğrafı alamadım."
    file_id = photos[-1]["file_id"]
    caption = message.get("caption", "")

    try:
        image_bytes = get_file_bytes(file_id)
        result = openai_items_from_image(image_bytes, caption)
        if not result:
            return "Fotoğrafı analiz edemedim. Daha net çek veya açıklama ekle."
        items, total, confidence, note = result
        day = add_items_to_day(chat_id, items, "AI-photo")
        return reply_after_add(day, items, "📸 Fotoğraftan tahmin edip ekledim")
    except Exception as e:
        print("photo handle error:", repr(e))
        return "Fotoğraf analizinde hata oldu. Render logs'a bakmak gerekebilir."

def process_update(update):
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return
    chat_id = msg["chat"]["id"]

    if "photo" in msg:
        reply = handle_photo(chat_id, msg)
        send_message(chat_id, reply)
        return

    if "text" in msg:
        text = msg["text"].strip()
        if text.startswith("/"):
            reply = handle_command(chat_id, text)
        else:
            reply = handle_text(chat_id, text)
        send_message(chat_id, reply)

def run_polling():
    print("FitPilot AI V5 polling başladı...")
    offset = None
    while True:
        try:
            params = {"timeout": 45}
            if offset is not None:
                params["offset"] = offset
            r = requests.get(f"{TG_API}/getUpdates", params=params, timeout=60)
            r.raise_for_status()
            for update in r.json().get("result", []):
                offset = update["update_id"] + 1
                process_update(update)
        except Exception as e:
            print("polling error:", repr(e))
            time.sleep(5)

if __name__ == "__main__":
    threading.Thread(target=start_health_server, daemon=True).start()
    run_polling()
