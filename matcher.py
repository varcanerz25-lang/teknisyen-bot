"""
Anahtar kelime eşleştirici.

Kural: Sadece TEKNİSYEN alımları. Tekniker alımları dikkate alınmaz.
"Teknisyen" kelimesinin yakınında (önünde veya arkasında) elektrik / elektronik /
otomasyon / kontrol sistemleri / mekatronik geçiyorsa eşleşir.
Ayrıca "elektrik ve otomasyon personeli" gibi ifadeler de yakalanır
(yakınında tekniker geçip teknisyen geçmiyorsa atlanır).
"""
import re

# Türkçe karakterleri sadeleştir (büyük/küçük harf ve İ/ı farklarından etkilenmemek için)
_TR_MAP = str.maketrans({
    "İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s", "Ğ": "g", "ğ": "g",
    "Ü": "u", "ü": "u", "Ö": "o", "ö": "o", "Ç": "c", "ç": "c",
    "Â": "a", "â": "a", "Î": "i", "î": "i", "Û": "u", "û": "u",
    "̇": "",  # birleşik nokta (i̇)
    " ": " ",
})


def normalize(text: str) -> str:
    if not text:
        return ""
    # PDF'lerde satır sonunda bölünmüş kelimeleri birleştir: "tek-\nnisyen" -> "teknisyen"
    text = re.sub(r"([A-Za-zÇĞİÖŞÜçğıöşü])-\s*\n\s*([a-zçğıöşü])", r"\1\2", text)
    text = text.translate(_TR_MAP).lower()
    text = re.sub(r"\s+", " ", text)
    return text


# Alan (branş) kelimeleri
FIELD_RE = re.compile(
    r"elektrik|elektronik|otomasyon|kontrol sistem|mekatronik|elk\.?\s*-?\s*elektronik"
)
# Teknisyen kelimesi (teknisyen, teknisyeni, teknisyenler, teknisyenligi ...)
TEKNISYEN_RE = re.compile(r"teknisyen\w*")
# Başka bir unvanın başladığını gösteren kelimeler: pencere burada kesilir.
# Böylece "Teknisyen (Makine), Tekniker (Elektrik)" yanlışlıkla eşleşmez.
UNVAN_RE = re.compile(r"tekniker\w*|teknisyen\w*|muhendis\w*|memur\w*|mimar\w*|hemsire\w*|sofor\w*")
# "elektrik ve otomasyon personeli" tarzı ifadeler
PERSONEL_RE = re.compile(
    r"(elektrik|elektronik|otomasyon|mekatronik)[a-z0-9\s\-/,()]{0,30}?personel\w*"
)

BEFORE = 45   # teknisyen kelimesinden önce bakılacak karakter
AFTER = 220   # teknisyen kelimesinden sonra bakılacak karakter


def _cut_before(segment: str) -> str:
    """Önceki pencereyi, en son geçen başka unvandan sonrasıyla sınırla."""
    last = None
    for m in UNVAN_RE.finditer(segment):
        last = m
    return segment[last.end():] if last else segment


def _cut_after(segment: str) -> str:
    """Sonraki pencereyi, ilk geçen başka unvana kadar sınırla."""
    m = UNVAN_RE.search(segment)
    return segment[: m.start()] if m else segment


def find_matches(text: str, max_snippets: int = 3):
    """Eşleşen kısa alıntıların listesini döndürür (boşsa eşleşme yok)."""
    norm = normalize(text)
    snippets = []

    for m in TEKNISYEN_RE.finditer(norm):
        before = _cut_before(norm[max(0, m.start() - BEFORE): m.start()])
        after = _cut_after(norm[m.end(): m.end() + AFTER])
        if FIELD_RE.search(before) or FIELD_RE.search(after):
            s = norm[max(0, m.start() - 40): m.end() + 70].strip()
            snippets.append(s)

    for m in PERSONEL_RE.finditer(norm):
        ctx = norm[max(0, m.start() - 150): m.end() + 150]
        if "tekniker" in ctx and "teknisyen" not in ctx:
            continue  # tekniker alımı, atla
        snippets.append(norm[max(0, m.start() - 30): m.end() + 40].strip())

    # tekrarları at
    uniq = []
    for s in snippets:
        if not any(s in u or u in s for u in uniq):
            uniq.append(s)
    return uniq[:max_snippets]


def is_match(text: str) -> bool:
    return bool(find_matches(text, 1))
