import time, re, random, os, json, requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from bs4 import BeautifulSoup

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
GROQ_KEY = os.environ.get("GROQ_API_KEY")
OPENROUTER_KEY = os.environ.get("OPENROUTER_API_KEY")
HAFIZA = "gorulenler.txt"
KUTU = chr(96) * 3
BEKLEME_SURESI = 30

def gorulenleri_yukle():
    if os.path.exists(HAFIZA):
        return set(open(HAFIZA, encoding="utf-8").read().splitlines())
    return set()

def gorulenleri_kaydet(g):
    open(HAFIZA, "w", encoding="utf-8").write("\n".join(sorted(g)))

AKTIF_GROQ_MODEL = ""

def groq_model_bul():
    global AKTIF_GROQ_MODEL
    if AKTIF_GROQ_MODEL:
        return AKTIF_GROQ_MODEL
    try:
        r = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {GROQ_KEY}"},
            timeout=15
        )
        if r.status_code == 200:
            modeller = [
                m["id"] for m in r.json().get("data", [])
                if ("llama" in m["id"].lower() or "gpt-oss" in m["id"].lower())
                and not any(x in m["id"].lower() for x in ["guard", "vision", "llava", "prompt", "qwen"])
            ]
            for tercih in ["70b", "32b", "versatile", "instant", "8b", "20b", "120b"]:
                for m in modeller:
                    if tercih in m.lower():
                        AKTIF_GROQ_MODEL = m
                        print("🤖 Groq güçlü metin modeli seçildi:", AKTIF_GROQ_MODEL)
                        return AKTIF_GROQ_MODEL
            if modeller:
                AKTIF_GROQ_MODEL = modeller[0]
                return AKTIF_GROQ_MODEL
    except Exception as e:
        print("Groq model listesi alınamadı:", e)
    return "openai/gpt-oss-120b"

def yapay_zekaya_sor(prompt):
    if GROQ_KEY and "BURAYA" not in GROQ_KEY:
        secilen_model = groq_model_bul()
        for deneme in range(2):
            try:
                r = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": secilen_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.6,
                        "max_tokens": 350
                    },
                    timeout=30
                )
                if r.status_code == 200:
                    cevap = (r.json()["choices"][0]["message"].get("content") or "").strip()
                    if cevap:
                        return cevap
                elif r.status_code == 429:
                    print(f"⏳ Groq Rate Limit (429). {BEKLEME_SURESI} sn bekleniyor... (Deneme {deneme+1}/2)")
                    time.sleep(BEKLEME_SURESI)
                    continue
                else:
                    print(f"Groq yanıt vermedi (Kod: {r.status_code}) - {r.text[:120]}")
                    break
            except Exception as e:
                print("Groq bağlantı hatası:", e)
                break

    if OPENROUTER_KEY and "BURAYA" not in OPENROUTER_KEY:
        print("DEBUG: OpenRouter deneniyor...")
        yedek_modeller = ["openrouter/free", "qwen/qwen-2.5-72b-instruct:free", "deepseek/deepseek-chat:free"]
        for model in yedek_modeller:
            print(f"DEBUG: OpenRouter model {model} deneniyor...")
            try:
                r = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENROUTER_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.6,
                        "max_tokens": 350
                    },
                    timeout=45
                )
                if r.status_code == 200:
                    cevap = (r.json()["choices"][0]["message"].get("content") or "").strip()
                    if cevap:
                        return cevap
                elif r.status_code == 429:
                    print(f"⏳ OpenRouter ({model}) Rate Limit. {BEKLEME_SURESI} sn bekleniyor...")
                    time.sleep(BEKLEME_SURESI)
                else:
                    print(f"DEBUG: OpenRouter {model} yanıt kodu: {r.status_code} - {r.text[:120]}")
            except Exception as e:
                print(f"OpenRouter ({model}) hatası:", e)
    else:
        print("DEBUG: OPENROUTER_KEY boş veya geçersiz, OpenRouter atlanıyor.")
    return ""

def telegram_at(mesaj, link=""):
    if not TOKEN or "BURAYA" in TOKEN:
        print("Telegram TOKEN eksik!")
        return False
    base = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    veri = {
        "chat_id": CHAT_ID,
        "text": mesaj,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }
    if link and link.startswith("http"):
        veri["reply_markup"] = json.dumps({
            "inline_keyboard": [[{"text": "🔗 Soruya Git ve Yanıtla", "url": link}]]
        })
    for deneme in range(3):
        try:
            r = requests.post(base, data=veri, timeout=15)
            if r.status_code == 200:
                return True
            else:
                print(f"Telegram hata kodu: {r.status_code} - {r.text[:200]}")
        except Exception as e:
            print(f"Telegram deneme {deneme+1} hatası:", e)
            time.sleep(2)
    return False

def rss_kur(sorgu, hl, gl, ceid):
    kok = "https://news.google.com/rss/search?q="
    return f"{kok}{sorgu}&hl={hl}&gl={gl}&ceid={ceid}"

def chiebukuro_tara():
    print("🇯🇵 Yahoo!知恵袋 taranıyor...")
    url = "https://chiebukuro.yahoo.co.jp/search?p=カッパドキア&ei=UTF-8"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ja,en;q=0.9"
    }
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code != 200:
            print(f"Chiebukuro yanıt vermedi (Kod: {r.status_code})")
            return []
        soup = BeautifulSoup(r.content, "lxml")
        sorular = []
        for a in soup.find_all("a", href=True):
            if "/q" in a["href"] and ("カッパドキア" in a.text or "ギョレメ" in a.text):
                baslik = a.text.strip()
                href = a["href"]
                if href.startswith("http"):
                    link = href
                else:
                    link = "https://chiebukuro.yahoo.co.jp" + href
                if baslik and link:
                    sorular.append({"baslik": baslik, "link": link})
        benzersiz = {s["link"]: s for s in sorular}.values()
        print(f"✅ Chiebukuro: {len(benzersiz)} soru bulundu.")
        return list(benzersiz)
    except Exception as e:
        print(f"Chiebukuro tarama hatası: {e}")
        return []

def tara():
    print("Bulut Radarı: Japonya, UAE, Katar, AUS, SG/MY, CAN, Quora, UK ve USA taranıyor...")
    gorulenler = gorulenleri_yukle()
    yeni_eklendi = False
    gonderilen_firsat_sayisi = 0

    # --- 1. KULVAR: YAHOO! CHIEBUKURO SCRAPER ---
    chiebukuro_sorular = chiebukuro_tara()
    for soru in chiebukuro_sorular:
        baslik = soru["baslik"]
        link = soru["link"]
        kimlik = link
        if kimlik in gorulenler or baslik in gorulenler:
            continue
        gorulenler.update([kimlik, baslik])
        yeni_eklendi = True

        print(f"🔍 İnceleniyor [Yahoo!知恵袋]: {baslik[:50]}...")
        time.sleep(1)
        onay = yapay_zekaya_sor(
            f"Is this a real question or request for advice from a traveler about Turkey/Cappadocia (itinerary, hotels, balloons, transport, shopping, safety, culture)? "
            f"Reply 'YES' if it is a genuine travel-related question, even if it is a travel experience sharing that invites discussion. "
            f"Reply 'NO' ONLY if it is clearly unrelated (news, politics, universities, residence permits, medical emergencies, looking for friends). "
            f"Reply ONLY 'YES' or 'NO'.\nTitle: {baslik}"
        ).upper()

        if "YES" in onay:
            print("🎯 FIRSAT BULUNDU:", baslik)
            temiz_baslik = baslik.replace("*", "").replace("_", "")
            cevap = yapay_zekaya_sor(
                f"You are a polite, trustworthy local resident living in Goreme, Cappadocia. "
                f"Reply in polite Japanese (Desu/Masu form, 3-4 sentences, no links, no sales pitch). "
                f"Answer the traveller's specific question accurately based on the travel month they mention (do NOT assume December unless they are traveling now). "
                f"End politely by mentioning that you live in Goreme and they are welcome to message you anytime for live local weather or transport updates.\n"
                f"Title: {baslik}"
            )
            tr_ozet = yapay_zekaya_sor(f"Translate this Japanese text into natural Turkish in 2 sentences:\n{cevap}")
            temiz_cevap = cevap.replace("`", "")
            if telegram_at(
                f"🎯 *YENİ TURİST FIRSATI* | Yahoo!知恵袋\n\n"
                f"📌 {temiz_baslik}\n\n"
                f"🇹🇷 *Türkçe Anlamı:* {tr_ozet}\n\n"
                f"👇 *Japonca Yanıt (Dokun ve Kopyala):*\n"
                f"{KUTU}\n{temiz_cevap}\n{KUTU}",
                link=link
            ):
                gonderilen_firsat_sayisi += 1
                print(f"✅ Telegram'a gönderildi. Toplam: {gonderilen_firsat_sayisi}")
            else:
                print("⚠️ Telegram gönderimi BAŞARISIZ oldu!")
        elif onay.strip() == "":
            print(f"⚠️ YZ Cevap Vermedi (tekrar denenecek): {baslik[:50]}...")
            gorulenler.discard(kimlik)
            gorulenler.discard(baslik)
        else:
            print(f"❌ YZ Reddetti: {baslik[:50]}... | Cevap: {onay}")

    # --- 2. KULVAR: MEVCUT RSS KAYNAKLARI ---
    rss_kaynaklari = [
        ("🇯🇵 Japan-Chiebukuro/4travel", rss_kur("(site:chiebukuro.yahoo.co.jp+OR+site:4travel.jp+OR+site:tripadvisor.jp)+(カッパドキア+OR+ギョレメ)+when:30d", "ja", "JP", "JP:ja")),
        ("🇯🇵 Japan-TurkeyTravel", rss_kur("(site:chiebukuro.yahoo.co.jp+OR+site:4travel.jp)+(トルコ旅行+気球+OR+カイセリ空港+OR+ネヴシェヒル空港)+when:30d", "ja", "JP", "JP:ja")),
        ("🌐 TripAdvisor-Global/US", rss_kur("site:tripadvisor.com+(Cappadocia+OR+Goreme)+when:14d", "en-US", "US", "US:en")),
        ("🇬🇧 TripAdvisor-UK", rss_kur("site:tripadvisor.co.uk+(Cappadocia+OR+Goreme)+when:14d", "en-GB", "GB", "GB:en")),
        ("🌐 TripAdvisor-Forum-US", rss_kur("site:tripadvisor.com+inurl:ShowTopic+(Cappadocia+OR+Goreme)+when:30d", "en-US", "US", "US:en")),
        ("🇬🇧 TripAdvisor-Forum-UK", rss_kur("site:tripadvisor.co.uk+inurl:ShowTopic+(Cappadocia+OR+Goreme)+when:30d", "en-GB", "GB", "GB:en")),
        ("🇦🇺 AUS-Whirlpool/TA-Forum", rss_kur("(site:forums.whirlpool.net.au+OR+(site:tripadvisor.com.au+inurl:ShowTopic))+(Cappadocia+OR+Goreme+OR+Turkey)+when:30d", "en-AU", "AU", "AU:en")),
        ("🇸🇬🇲🇾 SG/MY-LocalForums", rss_kur("(site:forums.hardwarezone.com.sg+OR+site:forum.lowyat.net)+(Cappadocia+OR+Goreme+OR+Turkey)+when:30d", "en-SG", "SG", "SG:en")),
        ("🇨🇦 CAN-TripAdvisor-Forum", rss_kur("site:tripadvisor.ca+inurl:ShowTopic+(Cappadocia+OR+Goreme)+when:30d", "en-CA", "CA", "CA:en")),
        ("🇦🇺 AUS-Whirlpool/TA", rss_kur("(site:forums.whirlpool.net.au+OR+site:tripadvisor.com.au)+(Cappadocia+OR+Goreme+OR+Turkey)+when:30d", "en-AU", "AU", "AU:en")),
        ("🇨🇦 CAN-TripAdvisor", rss_kur("site:tripadvisor.ca+(Cappadocia+OR+Goreme)+when:30d", "en-CA", "CA", "CA:en")),
        ("🌍 Global-Quora", rss_kur("site:quora.com+(Cappadocia+OR+Goreme)+when:30d", "en", "US", "US:en")),
        ("🇦🇪 UAE-Reddit", rss_kur("site:reddit.com+(Cappadocia+OR+Goreme+OR+Turkey)+when:7d", "en-AE", "AE", "AE:en")),
        ("🇶🇦 Qatar-Reddit", rss_kur("site:reddit.com+(Cappadocia+OR+Goreme+OR+Turkey)+when:7d", "en-QA", "QA", "QA:en")),
        ("🇬🇧 UK-Reddit Cappadocia", rss_kur("site:reddit.com+Cappadocia+when:7d", "en-GB", "GB", "GB:en")),
        ("🇬🇧 UK-Reddit Holiday/Layover", rss_kur("site:reddit.com+Turkey+holiday+OR+layover+when:7d", "en-GB", "GB", "GB:en")),
        ("🇺🇸 USA-Reddit Turkey/Cappadocia", rss_kur("site:reddit.com+Cappadocia+OR+Turkey+vacation+when:7d", "en-US", "US", "US:en")),
        ("🇺🇸 USA-Reddit Flights/Layover", rss_kur("site:reddit.com+Istanbul+layover+OR+JFK+OR+LAX+Turkey+when:7d", "en-US", "US", "US:en")),
        ("🇺🇸 Fodor's Forum", rss_kur("site:fodors.com/community+(Cappadocia+OR+Goreme)+when:30d", "en-US", "US", "US:en")),
        ("🇺🇸 Rick Steves Forum", rss_kur("site:community.ricksteves.com+(Cappadocia+OR+Goreme)+when:30d", "en-US", "US", "US:en")),
        ("🇫🇷 Routard Forum", rss_kur("site:routard.com/forums+(Cappadoce+OR+Goreme)+when:30d", "fr", "FR", "FR:fr")),
        ("🌍 Reddit r/travel", rss_kur("site:reddit.com/r/travel+(Cappadocia+OR+Goreme)+when:14d", "en", "US", "US:en")),
        ("🌍 Reddit r/Cappadocia", rss_kur("site:reddit.com/r/Cappadocia+when:14d", "en", "US", "US:en")),
    ]

    yasakli_kelimeler = [
        "scammed", "baggage", "carry-on", "racquet", "787", "777",
        "upgrade", "refund", "cancelled", "broken laptop",
        "the 5 best", "the 10 best", "updated 2026 prices", "all you should know before"
    ]

    yer_kelimeleri = [
        "cappadocia", "kapadokya", "goreme", "turkey", "türkiye", "istanbul",
        "kayseri", "nevsehir", "カッパドキア", "ギョレメ", "トルコ", "イスタンブール"
    ]

    for kaynak_adi, rss_url in rss_kaynaklari:
        rastgele_id = random.randint(1000, 9999)
        basliklar = {
            "User-Agent": f"Desktop:GoremeTravelGuide_{rastgele_id}:v4.0 (by /u/cappadocia_advisor_{rastgele_id})",
            "Accept-Language": "en-US,en;q=0.9"
        }

        try:
            yanit = requests.get(rss_url, headers=basliklar, timeout=15)
            if yanit.status_code != 200 or not yanit.text.strip():
                print(f"{kaynak_adi}: Yanıt alınamadı (Kod: {yanit.status_code}), geçiliyor...")
                time.sleep(2)
                continue

            kok = ET.fromstring(yanit.content)
            girdiler = [el for el in kok.iter() if el.tag.endswith("entry") or el.tag.endswith("item")]
            print(f"✅ {kaynak_adi}: {len(girdiler)} kayıt bulundu.")
        except Exception as e:
            print(f"Hata ({kaynak_adi}):", e)
            time.sleep(2)
            continue

        for entry in girdiler:
            kimlik, baslik, link, ham_metin = "", "", "", ""
            for cocuk in entry:
                if cocuk.tag.endswith("id") or cocuk.tag.endswith("guid"):
                    kimlik = cocuk.text or ""
                elif cocuk.tag.endswith("title"):
                    baslik = cocuk.text or ""
                elif cocuk.tag.endswith("link"):
                    link = cocuk.attrib.get("href", "") or (cocuk.text or "")
                elif cocuk.tag.endswith("content") or cocuk.tag.endswith("description"):
                    ham_metin = cocuk.text or ""

            if not kimlik:
                kimlik = link or baslik
            if not kimlik or kimlik in gorulenler or baslik in gorulenler:
                continue
            if any(x in baslik.lower() for x in yasakli_kelimeler):
                continue

            gorulenler.update([kimlik, baslik])
            yeni_eklendi = True

            metin = re.sub("<[^<]+?>", "", ham_metin)[:500]
            birlesik = (baslik + " " + metin).lower()

            if not any(k in birlesik for k in yer_kelimeleri):
                continue

            print(f"🔍 İnceleniyor [{kaynak_adi}]: {baslik[:50]}...")
            time.sleep(1)

            onay = yapay_zekaya_sor(
                f"Is this a real question or request for advice from a traveler about Turkey/Cappadocia (itinerary, hotels, balloons, transport, shopping, safety, culture)? "
                f"Reply 'YES' if it is a genuine travel-related question, even if it is a travel experience sharing that invites discussion. "
                f"Reply 'NO' ONLY if it is clearly unrelated (news, politics, universities, residence permits, medical emergencies, looking for friends). "
                f"Reply ONLY 'YES' or 'NO'.\nTitle: {baslik}\nText: {metin}"
            ).upper()

            if "YES" in onay:
                print("🎯 FIRSAT BULUNDU:", baslik)
                temiz_baslik = baslik.replace("*", "").replace("_", "")
                if "Japan" in kaynak_adi:
                    cevap = yapay_zekaya_sor(
                        f"You are a polite, trustworthy local resident living in Goreme, Cappadocia. "
                        f"Reply in polite Japanese (Desu/Masu form, 3-4 sentences, no links, no sales pitch). "
                        f"Answer the traveller's specific question accurately based on the travel month they mention (do NOT assume December unless they are traveling now). "
                        f"End politely by mentioning that you live in Goreme and they are welcome to message you anytime for live local weather or transport updates.\n"
                        f"Title: {baslik}\nText: {metin}"
                    )
                    tr_ozet = yapay_zekaya_sor(f"Translate this Japanese text into natural Turkish in 2 sentences:\n{cevap}")
                    temiz_cevap = cevap.replace("`", "")
                    if telegram_at(
                        f"🎯 *YENİ TURİST FIRSATI* | {kaynak_adi}\n\n"
                        f"📌 {temiz_baslik}\n\n"
                        f"🇹🇷 *Türkçe Anlamı:* {tr_ozet}\n\n"
                        f"👇 *Japonca Yanıt (Dokun ve Kopyala):*\n"
                        f"{KUTU}\n{temiz_cevap}\n{KUTU}",
                        link=link
                    ):
                        gonderilen_firsat_sayisi += 1
                        print(f"✅ Telegram'a gönderildi. Toplam: {gonderilen_firsat_sayisi}")
                    else:
                        print("⚠️ Telegram gönderimi BAŞARISIZ oldu!")
                else:
                    dil_stili = "American English" if "USA" in kaynak_adi else "British English"
                    cevap = yapay_zekaya_sor(
                        f"You are a real, down-to-earth local resident living in Goreme town center, Cappadocia. "
                        f"Speak naturally like a helpful neighbor, never like a brochure or travel agency. "
                        f"Write a warm, direct reply in {dil_stili} (3-4 sentences, no links, no sales pitch). "
                        f"CRITICAL: Read the traveller's travel dates carefully! If they mention April or spring, talk about spring weather/blooms—NEVER say 'Welcome to Goreme in December' or talk about winter unless they are visiting in winter. "
                        f"End naturally by mentioning that you live right here in Goreme and are happy to chat live via DM if they want an on-the-ground sanity check on their route or local conditions:\n"
                        f"Title: {baslik}\nText: {metin}"
                    )
                    temiz_cevap = cevap.replace("`", "")
                    if telegram_at(
                        f"🎯 *YENİ TURİST FIRSATI* | {kaynak_adi}\n\n"
                        f"📌 {temiz_baslik}\n\n"
                        f"👇 *Kopyalamak için metne dokunun:*\n"
                        f"{KUTU}\n{temiz_cevap}\n{KUTU}",
                        link=link
                    ):
                        gonderilen_firsat_sayisi += 1
                        print(f"✅ Telegram'a gönderildi. Toplam: {gonderilen_firsat_sayisi}")
                    else:
                        print("⚠️ Telegram gönderimi BAŞARISIZ oldu!")
                time.sleep(2)
            elif onay.strip() == "":
                print(f"⚠️ YZ Cevap Vermedi (tekrar denenecek): {baslik[:50]}...")
                gorulenler.discard(kimlik)
                gorulenler.discard(baslik)
            else:
                print(f"❌ YZ Reddetti: {baslik[:50]}... | Cevap: {onay}")

        time.sleep(2)

    simdi_utc = datetime.now(timezone.utc)
    rapor_anahtari = f"GUNLUK_RAPOR_{simdi_utc.strftime('%Y-%m-%d')}"

    if 6 <= simdi_utc.hour < 9 and rapor_anahtari not in gorulenler:
        telegram_at(
            "📡 *Günlük Bulut Radarı Raporu*\n\n"
            "✅ Sisteminiz GitHub bulut sunucularında sorunsuz ve 7/24 aktif olarak çalışıyor.\n"
            f"📊 *Bu taramada gönderilen fırsat sayısı:* {gonderilen_firsat_sayisi}\n"
            "🌍 9 pazar (Japonya, BAE, Katar, Avustralya, Singapur/Malezya, Kanada, Quora, UK, USA) her 20 dakikada bir taranmaya devam ediyor."
        )
        gorulenler.add(rapor_anahtari)
        yeni_eklendi = True

    if yeni_eklendi:
        gorulenleri_kaydet(gorulenler)

if __name__ == "__main__":
    tara()
