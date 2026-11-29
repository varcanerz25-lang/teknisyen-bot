"""Site sayfa yapılarına göre (Kasım 2026'da incelendi) çevrimdışı ayrıştırma testleri."""
import types
from bs4 import BeautifulSoup
import bot

ISKUR_HTML = """
<form id="form1" method="post">
<input type="hidden" name="__VIEWSTATE" value="abc"><input type="hidden" name="__EVENTTARGET" value="">
<input type="text" name="ctl04$ctlArananMetin2" value="">
<input type="radio" name="ctl04$IsyeriTuruRadios" value="ozelSektorRadio" checked>
<input type="radio" name="ctl04$IsyeriTuruRadios" value="kamuRadio">
<select name="ctl04$ctlIlanTarihi"><option value="0">x</option><option value="1" selected>y</option></select>
<input type="submit" name="btn" value="Ara">
<table><tr><td><a onclick="PopupJobDetails('00009905681','Kamu','0');return false;"
 href="javascript:__doPostBack('x','')"> Elektrik Teknisyeni</a></td>
<td>MİLLİ SAVUNMA BAKANLIĞI</td><td>Kamu / Daimi</td></tr></table>
<a id="ctl04_ctlDataPagerDetay_btnNext" href="javascript:__doPostBack('ctl04$ctlDataPagerDetay$btnNext','')">Sonraki</a>
</form>"""


def test_iskur():
    soup = BeautifulSoup(ISKUR_HTML, "html.parser")
    f = bot._form_fields(soup)
    assert f["__VIEWSTATE"] == "abc" and f["ctl04$IsyeriTuruRadios"] == "ozelSektorRadio"
    assert f["ctl04$ctlIlanTarihi"] == "1" and "btn" not in f
    rows = bot._iskur_rows(soup)
    assert rows[0][0] == "00009905681" and rows[0][1] == "Kamu"
    assert "MİLLİ SAVUNMA" in rows[0][3]
    assert bot.find_matches(rows[0][3])


class FakeResp:
    def __init__(self, text):
        self.text = text
        self.encoding = None


def test_sbb_and_rg():
    sbb_html = """<a href="ilanDetay.aspx?kod=AAA">KARAYOLLARI\n12 TEKNİSYEN ALACAK\n9 Kasım</a>
                  <a href="ilanDetay.aspx?kod=BBB">KARAYOLLARI\n\n12 TEKNİSYEN ALACAK ( 9 Kasım)</a>"""
    rg_html = """<a href="20261124-4-1.pdf">Sağlık Bakanlığından:</a><a href="../x.htm">diğer</a>"""
    orig = bot.http
    try:
        bot.http = lambda s, m, url, **k: FakeResp(sbb_html if "sbb" in url else rg_html)
        sbb = bot.src_sbb(None)
        assert len(sbb) == 1 and sbb[0]["url"].startswith("https://kamuilan.sbb.gov.tr/ilanDetay")
        rg = bot.src_resmigazete(None)
        assert len(rg) == 3 and rg[0]["url"].endswith("-4-1.pdf")  # 3 gün x 1 ilan
    finally:
        bot.http = orig


if __name__ == "__main__":
    test_iskur()
    test_sbb_and_rg()
    print("Ayrıştırma testleri geçti")
