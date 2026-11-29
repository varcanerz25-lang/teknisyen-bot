from matcher import is_match

POZITIF = [
    "Elektrik Teknisyeni alınacaktır",
    "ELEKTRİK TEKNİSYENİ",
    "Teknisyen (Elektrik)",
    "TEKNİSYEN (ELEKTRİK-ELEKTRONİK) 2 kişi",
    "Teknisyen (Elektronik)",
    "Elektronik Teknisyeni",
    "Elektrik-Elektronik Teknisyeni",
    "Endüstriyel Otomasyon Teknisyeni",
    "Teknisyen (Endüstriyel Otomasyon)",
    "Kontrol Sistemleri Teknisyeni",
    "Teknisyen (Kontrol Sistemleri)",
    "Teknisyen (Mekatronik)",
    "Mekatronik Teknisyeni",
    "Elektrik ve Otomasyon Personeli alımı",
    "32 teknisyen (elektrik) (Ek-1/D), 16 teknisyen (inşaat)",
    "TEKNİSYEN 3 Ortaöğretim KPSSP94 Mesleki ve Teknik Anadolu Lisesi Elektrik-Elektronik Teknolojisi alanından mezun olmak",
    "Teknisyen – TKNS-5 Elektrik (3 Kişi)",
    "elektrik tek-\nnisyeni",
    "Uşak Üniversitesi Tekniker (Çevre, Kimya), Teknisyen (Elektrik-Elektronik, İnşaat)",
]

NEGATIF = [
    "Elektrik Teknikeri alınacaktır",
    "Tekniker (Elektrik)",
    "TEKNİKER (ELEKTRİK-ELEKTRONİK)",
    "Elektrik Mühendisi alınacaktır",
    "Teknisyen (Makine) 2 kişi, Tekniker (Elektrik) 1 kişi",
    "Teknisyen (İnşaat)",
    "Ameliyathane klima santrallerine gazlı soğutma sistemi kurulumu",
    "Elektrik ve otomasyon personeli (Tekniker) ön lisans mezunu",
    "Sözleşmeli Bilişim Personeli alımı",
    "Elektrik Üretim A.Ş. Genel Müdürlüğü memur alacak",
]


def test_all():
    bad = []
    for t in POZITIF:
        if not is_match(t):
            bad.append(("bulunmalıydı", t))
    for t in NEGATIF:
        if is_match(t):
            bad.append(("bulunmamalıydı", t))
    for b in bad:
        print("HATA:", b)
    assert not bad
    print(f"Tüm testler geçti ({len(POZITIF)} pozitif, {len(NEGATIF)} negatif)")


if __name__ == "__main__":
    test_all()
