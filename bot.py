#!/usr/bin/env python3
"""
Elektrik / Elektronik / Otomasyon / Mekatronik TEKNİSYEN ilan takip botu.

Taranan siteler:
  - Kariyer Kapısı (kariyerkapisi.gov.tr)
  - ilan.gov.tr (Personel Alımı)
  - İŞKUR e-Şube (Kamu + Özel sektör)
  - ÖSYM duyuruları (KPSS tercih kılavuzları dahil)
  - Resmî Gazete Çeşitli İlanlar
  - SBB Kamu İlanları (kamuilan.sbb.gov.tr)

Kullanım:
  python bot.py              -> bir kez tara (GitHub Actions bunu çalıştırır)
  python bot.py --loop 1800  -> 30 dakikada bir sürekli tara (kendi bilgisayarında)
  python bot.py --test       -> Telegram'a deneme mesajı gönder

Ayarlar (ortam değişkenleri):
  TELEGRAM_TOKEN   : BotFather'dan alınan token
  TELEGRAM_CHAT_ID : Senin Telegram kullanıcı ID'n
  ISKUR_OZEL       : "1" ise İŞKUR özel sektör ilanları da taranır (varsayılan 1)
"""
import io
import json
import os
import re
import sys
import time
import traceback
import urllib3
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from matcher import find_matches, normalize

TR = timezone(timedelta(hours=3))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE_DIR, "state.json")

# Kendi bilgisayarında/telefonunda çalıştırırken ayarlar "ayarlar.txt" dosyasından okunur
_cfg = os.path.join(BASE_DIR, "ayarlar.txt")
if os.path.exists(_cfg):
    with open(_cfg, encoding="utf-8-sig") as _f:
        for _line in _f:
            if "=" in _line and not _line.strip().startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())

TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
ISKUR_OZEL = os.environ.get("ISKUR_OZEL", "1") == "1"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
MAX_PDF_BYTES = 40 * 1024 * 1024

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def log(*a):
    print(datetime.now(TR).strftime("%H:%M:%S"), *a, flush=True)


# --------------------------------------------------------------------------- #
# HTTP yardımcıları
# --------------------------------------------------------------------------- #
def new_session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"})
    return s


def http(session, method, url, **kw):
    """Tekrar deneyen istek. Bazı devlet sitelerinin SSL zinciri eksik olduğundan,
    SSL hatasında (yalnızca okuma yapılan herkese açık sayfalar için) doğrulamasız tekrar dener."""
    kw.setdefault("timeout", 45)
    last = None
    for attempt in range(3):
        try:
            r = session.request(method, url, **kw)
            r.raise_for_status()
            return r
        except requests.exceptions.SSLError as e:
            last = e
            kw["verify"] = False
        except requests.RequestException as e:
            last = e
            if getattr(e, "response", None) is not None and e.response.status_code in (403, 404):
                break
            time.sleep(3 * (attempt + 1))
    raise last


def html_to_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return soup.get_text(" ", strip=True)


def pdf_to_text(data):
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as e:
        log("  PDF okunamadı:", e)
        return ""


def fetch_doc_text(session, url, **kw):
    """URL'deki belgeyi (PDF ya da HTML) metne çevirir."""
    r = http(session, "GET", url, stream=True, **kw)
    data = r.raw.read(MAX_PDF_BYTES + 1, decode_content=True)
    ctype = r.headers.get("content-type", "").lower()
    if data[:5] == b"%PDF-" or "pdf" in ctype:
        return pdf_to_text(data)
    enc = r.encoding or "utf-8"
    if "1254" in ctype or url.endswith(".htm"):
        enc = r.apparent_encoding or "windows-1254"
    return html_to_text(data.decode(enc, errors="replace"))


# Her kaynak bir "ilan" listesi döndürür:
#   {"id": benzersiz, "title": başlık, "url": link, "text": fn() -> tam metin}
# --------------------------------------------------------------------------- #
# 1) Kariyer Kapısı
# --------------------------------------------------------------------------- #
KK_API = "https://api.kariyerkapisi.gov.tr/api"
KK_HEADERS = {"Content-Type": "application/json", "Origin": "https://kariyerkapisi.gov.tr",
              "Referer": "https://kariyerkapisi.gov.tr/"}


def src_kariyerkapisi(s):
    r = http(s, "POST", KK_API + "/ilan/GetIseAlimPage", headers=KK_HEADERS,
             json={"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"})
    items = []
    for il in r.json().get("searchIlan", []):
        guid = il.get("guid")
        title = f'{il.get("kurumAdi", "")} - {il.get("ilanBaslik", "")}'
        if il.get("ilanTipi") == 1 and guid:
            url = f"https://kariyerkapisi.gov.tr/IlanDetay?i={guid}"
        else:
            url = il.get("basvuruLinki") or "https://kariyerkapisi.gov.tr/isealim"

        def text(il=il, guid=guid, title=title):
            parts = [title, il.get("ilanTuru") or ""]
            if il.get("ilanTipi") == 1 and guid:
                d = http(s, "POST", KK_API + "/ilan/GetIlanPreviewPublic",
                         headers=KK_HEADERS, json={"ilanGuid": guid}).json()
                parts.append(re.sub(r"\[/?[a-z]+[^\]]*\]", " ", d.get("ilanMetni") or ""))
                try:
                    alt = http(s, "POST", KK_API + "/altilan/GetAltIlanInfoByIlanIdPublic",
                               headers=KK_HEADERS, json={"ilanGuid": guid}).json()
                    parts.append(json.dumps(alt, ensure_ascii=False))
                except Exception:
                    pass
            return "\n".join(parts)

        items.append({"id": f"kk:{guid or title}", "title": title, "url": url, "text": text})
    return items


# --------------------------------------------------------------------------- #
# 2) ilan.gov.tr - Personel Alımı
# --------------------------------------------------------------------------- #
IG = "https://www.ilan.gov.tr"
IG_HEADERS = {"Content-Type": "application/json-patch+json", "Accept": "text/plain",
              "X-Requested-With": "XMLHttpRequest", "X-Request-Origin": "IGT-UI",
              "Origin": IG, "Referer": IG + "/ilan/tum-ilanlar/personel-alimi?ats=5"}


def src_ilangov(s):
    items = []
    for page in range(4):  # en yeni 80 ilan
        r = http(s, "POST", IG + "/api/api/services/app/Ad/AdsByFilter", headers=IG_HEADERS,
                 data=json.dumps({"keys": {"ats": [5]}, "skipCount": page * 20,
                                  "maxResultCount": 20}))
        ads = r.json()["result"]["ads"]
        for ad in ads:
            title = f'{ad.get("advertiserName", "")} - {ad.get("title", "")}'

            def text(ad=ad, title=title):
                d = http(s, "GET", IG + f'/api/api/services/app/AdDetail/GetAdDetail?id={ad["id"]}',
                         headers=IG_HEADERS).json()["result"]
                return title + "\n" + html_to_text(d.get("content") or "")

            items.append({"id": f'ig:{ad["id"]}', "title": title,
                          "url": IG + ad.get("urlStr", ""), "text": text})
        if len(ads) < 20:
            break
    return items


# --------------------------------------------------------------------------- #
# 3) İŞKUR e-Şube
# --------------------------------------------------------------------------- #
ISKUR = "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanAra.aspx"
ISKUR_DETAY = "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID={}&isyeriTuru={}"


def _form_fields(soup):
    form = soup.find("form")
    data = {}
    for el in form.find_all(["input", "select", "textarea"]):
        name = el.get("name")
        if not name or el.has_attr("disabled"):
            continue
        typ = (el.get("type") or "").lower()
        if typ in ("submit", "button", "image"):
            continue
        if typ in ("checkbox", "radio"):
            if el.has_attr("checked"):
                data[name] = el.get("value", "on")
            continue
        if el.name == "select":
            opt = el.find("option", selected=True)
            data[name] = opt.get("value", "") if opt else ""
        else:
            data[name] = el.get("value", "")
    return data


def _iskur_rows(soup):
    rows = []
    for a in soup.find_all("a", onclick=re.compile(r"PopupJobDetails")):
        m = re.search(r"PopupJobDetails\('(\d+)'\s*,\s*'([^']*)'", a["onclick"])
        if not m:
            continue
        tr = a.find_parent("tr")
        row_text = tr.get_text(" ", strip=True) if tr else a.get_text(" ", strip=True)
        rows.append((m.group(1), m.group(2), a.get_text(" ", strip=True), row_text))
    return rows


def _iskur_search(s, radio, keyword, max_pages):
    r = http(s, "GET", ISKUR)
    soup = BeautifulSoup(r.text, "html.parser")
    data = _form_fields(soup)
    data.update({"__EVENTTARGET": "ctl04$ctlAcikIsPageCommand$CommandItem_Search",
                 "__EVENTARGUMENT": "", "ctl04$ctlArananMetin2": keyword,
                 "ctl04$IsyeriTuruRadios": radio})
    for k in list(data):
        if k.endswith("hdnHizliAra"):
            data[k] = "0"
    found = {}
    for page in range(max_pages):
        r = http(s, "POST", ISKUR, data=data)
        soup = BeautifulSoup(r.text, "html.parser")
        rows = _iskur_rows(soup)
        for row in rows:
            found[row[0]] = row
        nxt = soup.find("a", id=re.compile(r"ctlDataPagerDetay_btnNext$"))
        if not rows or not nxt or not nxt.get("href", "").startswith("javascript:__doPostBack"):
            break
        data = _form_fields(soup)
        data.update({"__EVENTTARGET": "ctl04$ctlDataPagerDetay$btnNext", "__EVENTARGUMENT": ""})
    return list(found.values())


def src_iskur(s):
    rows = _iskur_search(s, "kamuRadio", "", 15)  # tüm kamu ilanları
    if ISKUR_OZEL:
        rows += _iskur_search(new_session(), "ozelSektorRadio", "teknisyen", 8)
    items, seen = [], set()
    for uid, tur, meslek, row_text in rows:
        if uid in seen:
            continue
        seen.add(uid)
        url = ISKUR_DETAY.format(uid, tur)
        title = row_text[:200]

        def text(url=url, row_text=row_text, tur=tur):
            if normalize(tur).startswith("kamu"):
                return row_text + "\n" + fetch_doc_text(s, url)
            return row_text  # özel sektör: meslek adı listede yazıyor, detay giriş istiyor

        items.append({"id": f"iskur:{uid}", "title": title, "url": url, "text": text,
                      "quick": row_text})
    return items


# --------------------------------------------------------------------------- #
# 4) ÖSYM duyuruları
# --------------------------------------------------------------------------- #
OSYM = "https://www.osym.gov.tr"
OSYM_ILGILI = re.compile(r"kpss|tercih|yerlestirme|personel|kadro|alim|ilan|sozlesmeli")
OSYM_KILAVUZ = re.compile(r"kpss.*(tercih kilavuzu|tercih alinmasi)")
OSYM_PDF = re.compile(r"tercih|ilan metni|personel|kadro|sozlesmeli|alim")


def src_osym(s):
    r = http(s, "GET", OSYM + "/Duyurular/Index")
    soup = BeautifulSoup(r.text, "html.parser")
    items = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        title = a.get_text(" ", strip=True)
        if not href.startswith("/") or href.startswith("/Duyurular") or len(title) < 15:
            continue
        ntitle = normalize(title)
        if not OSYM_ILGILI.search(ntitle):
            continue
        url = urljoin(OSYM, href)

        def text(url=url, title=title, ntitle=ntitle):
            d = http(s, "GET", url)
            dsoup = BeautifulSoup(d.text, "html.parser")
            parts = [title, html_to_text(d.text)]
            if not OSYM_PDF.search(ntitle):
                return "\n".join(parts)  # sınav sonucu vb. duyurularda PDF indirme
            for pa in dsoup.find_all("a", href=True):
                ph = pa["href"]
                if ph.lower().endswith(".pdf") and "dokuman.osym.gov.tr" in ph:
                    try:
                        parts.append(fetch_doc_text(s, urljoin(url, ph)))
                    except Exception as e:
                        log("  ÖSYM PDF alınamadı:", ph, e)
            return "\n".join(parts)

        items.append({"id": f"osym:{href}", "title": title, "url": url, "text": text,
                      "kilavuz": bool(OSYM_KILAVUZ.search(ntitle))})
    return items


# --------------------------------------------------------------------------- #
# 5) Resmî Gazete - Çeşitli İlanlar
# --------------------------------------------------------------------------- #
RG = "https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/{y}/{m}/{ymd}-4.htm"


def src_resmigazete(s):
    items = []
    today = datetime.now(TR).date()
    for back in range(3):
        d = today - timedelta(days=back)
        url = RG.format(y=d.year, m=f"{d.month:02d}", ymd=d.strftime("%Y%m%d"))
        try:
            r = http(s, "GET", url)
        except requests.HTTPError:
            continue  # o gün ilan bölümü yok
        r.encoding = "windows-1254"
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if not re.search(r"\d{8}-4-\d+\.(pdf|htm)$", href):
                continue
            full = urljoin(url, href)
            title = f'{d.strftime("%d.%m.%Y")} - {a.get_text(" ", strip=True)}'

            def text(full=full, title=title):
                return title + "\n" + fetch_doc_text(s, full)

            items.append({"id": f"rg:{href.split('/')[-1]}", "title": title, "url": full,
                          "text": text})
    return items


# --------------------------------------------------------------------------- #
# 6) SBB Kamu İlanları
# --------------------------------------------------------------------------- #
SBB = "https://kamuilan.sbb.gov.tr/"


def src_sbb(s):
    r = http(s, "GET", SBB)
    soup = BeautifulSoup(r.text, "html.parser")
    items, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"^ilanDetay\.aspx\?kod=")):
        title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        # Aynı ilan sayfada iki kez ve farklı kodla geçebiliyor; başlıkla tekilleştir
        key = normalize(re.sub(r"[()\s]+", " ", title)).strip()[:160]
        if not title or key in seen:
            continue
        seen.add(key)
        url = urljoin(SBB, a["href"])

        def text(url=url, title=title):
            return title + "\n" + fetch_doc_text(s, url)

        items.append({"id": f"sbb:{key}", "title": title, "url": url, "text": text})
    return items


SOURCES = [
    ("Kariyer Kapısı", src_kariyerkapisi),
    ("ilan.gov.tr", src_ilangov),
    ("İŞKUR", src_iskur),
    ("ÖSYM", src_osym),
    ("Resmî Gazete", src_resmigazete),
    ("SBB Kamu İlanları", src_sbb),
]


# --------------------------------------------------------------------------- #
# Durum (daha önce görülen ilanlar)
# --------------------------------------------------------------------------- #
def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            st = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        st = {}
    st.setdefault("seen", {})
    st.setdefault("errors", {})
    st.setdefault("stats", {"scanned": 0, "matched": 0})
    return st


def save_state(st):
    cutoff = (datetime.now(TR) - timedelta(days=150)).isoformat()
    st["seen"] = {k: v for k, v in st["seen"].items() if v >= cutoff}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=0, sort_keys=True)


# --------------------------------------------------------------------------- #
# Telegram
# --------------------------------------------------------------------------- #
def telegram(text):
    if not TOKEN or not CHAT_ID:
        log("[Telegram ayarlı değil] Mesaj:\n" + text)
        return
    for i in range(0, len(text), 3900):
        chunk = text[i:i + 3900]
        for _ in range(3):
            try:
                r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", timeout=30,
                                  data={"chat_id": CHAT_ID, "text": chunk, "parse_mode": "HTML",
                                        "disable_web_page_preview": "true"})
                if r.status_code == 429:
                    time.sleep(r.json().get("parameters", {}).get("retry_after", 5))
                    continue
                if not r.ok:
                    log("Telegram hatası:", r.status_code, r.text[:300])
                break
            except requests.RequestException as e:
                log("Telegram bağlantı hatası:", e)
                time.sleep(5)
        time.sleep(1)


def format_match(source, item, snippets, kilavuz=False):
    head = "📢 <b>ÖSYM TERCİH KILAVUZU YAYIMLANDI</b>" if kilavuz else "⚡ <b>YENİ TEKNİSYEN İLANI</b>"
    lines = [head, f"🏛 <b>Kaynak:</b> {escape(source)}", f"📄 {escape(item['title'][:300])}"]
    for sn in snippets:
        lines.append(f"🔎 <i>…{escape(sn)}…</i>")
    if kilavuz and not snippets:
        lines.append("ℹ️ Kılavuzdaki teknisyen kadrolarını (elektrik, elektronik vb.) kontrol et.")
    lines.append(f"🔗 {escape(item['url'])}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Ana tarama
# --------------------------------------------------------------------------- #
def run_once():
    st = load_state()
    st.setdefault("init_sources", [])
    first_run = not st.get("intro_sent")
    now = datetime.now(TR).isoformat()
    messages, first_run_hits = [], []

    for name, fn in SOURCES:
        log(f"== {name}")
        try:
            items = fn(new_session())
            log(f"   {len(items)} ilan listelendi")
        except Exception as e:
            log(f"   HATA: {e}")
            traceback.print_exc()
            err = st["errors"].setdefault(name, {"count": 0, "notified": False})
            err["count"] += 1
            err["last"] = f"{type(e).__name__}: {str(e)[:200]}"
            # 6 kez üst üste (yaklaşık 3 saat) hata verirse bir kez haber ver
            if err["count"] >= 6 and not err["notified"]:
                messages.append(f"⚠️ <b>{escape(name)}</b> sitesine yaklaşık 3 saattir ulaşılamıyor.\n"
                                f"<code>{escape(err['last'])}</code>")
                err["notified"] = True
            continue

        err = st["errors"].pop(name, None)
        if err and err.get("notified"):
            messages.append(f"✅ <b>{escape(name)}</b> tekrar erişilebilir.")
        # Bir siteye ilk kez başarıyla ulaşıldığında, yayındaki ilanlar toplu özet olarak gönderilir
        quiet = name not in st["init_sources"]

        for item in items:
            if item["id"] in st["seen"]:
                continue
            try:
                full = item["text"]()
            except Exception as e:
                log(f"   Detay alınamadı ({item['url']}): {e}")
                # Detay alınamazsa en azından başlığa bak; sonra tekrar denenecek
                full = item.get("quick") or item["title"]
                if not find_matches(full):
                    continue
            st["stats"]["scanned"] += 1
            snippets = find_matches(full)
            kilavuz = item.get("kilavuz", False)
            st["seen"][item["id"]] = now
            if snippets or kilavuz:
                st["stats"]["matched"] += 1
                log(f"   EŞLEŞME: {item['title'][:100]}")
                msg = format_match(name, item, snippets, kilavuz)
                if quiet:
                    first_run_hits.append(msg)
                else:
                    messages.append(msg)
        if name not in st["init_sources"]:
            st["init_sources"].append(name)

    if first_run:
        intro = ("🤖 <b>Teknisyen ilan botu kuruldu!</b>\n"
                 "6 site taranıyor: Kariyer Kapısı, ilan.gov.tr, İŞKUR, ÖSYM, Resmî Gazete, SBB.\n"
                 "Bundan sonra yeni bir teknisyen ilanı çıktığında sana yazacağım.")
        if first_run_hits:
            intro += f"\n\nŞu an yayında olan {len(first_run_hits)} uygun ilan bulundu 👇"
        else:
            intro += "\n\nŞu an yayında olan uygun ilan bulunamadı."
        telegram(intro)
        for m in first_run_hits[:25]:
            telegram(m)
        if st["errors"]:
            telegram("⚠️ Şu sitelere ilk denemede ulaşılamadı (tekrar denenecek): " +
                     ", ".join(escape(k) for k in st["errors"]))
        st["intro_sent"] = True
    elif first_run_hits:
        telegram(f"📋 Yeni erişilen sitede şu an yayında olan {len(first_run_hits)} uygun ilan:")
        for m in first_run_hits[:25]:
            telegram(m)

    for m in messages:
        telegram(m)

    # Günde bir "çalışıyorum" mesajı (saat 09:00'dan sonraki ilk çalışmada)
    today = datetime.now(TR).date().isoformat()
    if not first_run and datetime.now(TR).hour >= 9 and st.get("last_daily") != today:
        bad = ", ".join(escape(k) for k in st["errors"]) or "yok"
        telegram(f"🟢 <b>Bot çalışıyor</b>\nDün bugüne taranan ilan: {st['stats']['scanned']}\n"
                 f"Eşleşen: {st['stats']['matched']}\nSorunlu site: {bad}")
        st["stats"] = {"scanned": 0, "matched": 0}
        st["last_daily"] = today
    if first_run:
        st["last_daily"] = today

    save_state(st)
    log("Tarama bitti.")


def main():
    if "--test" in sys.argv:
        telegram("✅ Deneme mesajı: Telegram bağlantısı çalışıyor!")
        return
    if "--loop" in sys.argv:
        i = sys.argv.index("--loop")
        interval = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 1800
        while True:
            try:
                run_once()
            except Exception:
                traceback.print_exc()
            time.sleep(interval)
    else:
        run_once()


if __name__ == "__main__":
    main()
