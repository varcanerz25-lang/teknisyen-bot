# Teknisyen İlan Botu – Kurulum

Bot şu 6 siteyi her 30 dakikada bir tarar:
Kariyer Kapısı, ilan.gov.tr, İŞKUR (kamu + özel sektör), ÖSYM, Resmî Gazete ve SBB Kamu İlanları.

**Ne zaman mesaj atar?** İlanın herhangi bir yerinde şunlar geçerse sana Telegram'dan haber verir:
Elektrik / Elektronik / Elektrik-Elektronik / Endüstriyel Otomasyon / Kontrol Sistemleri / Mekatronik
**Teknisyeni** (veya "Teknisyen (Elektrik)" gibi yazımlar) ve "Elektrik ve otomasyon personeli".
**Tekniker** ilanlarına mesaj atmaz. Bir ilanda hem tekniker hem teknisyen kadrosu varsa, teknisyen kısmı için mesaj atar.
ÖSYM'de yeni bir **KPSS tercih kılavuzu** yayımlandığında da ayrıca haber verir.

---

## 1. Telegram botunu oluştur (2 dakika)

1. Telegram'da **@BotFather**'ı aç ve `/newbot` yaz.
2. Bota bir isim ver (örn. *Teknisyen İlan*) ve sonu `bot` ile biten bir kullanıcı adı ver (örn. *teknisyen_ilan_ali_bot*).
3. BotFather sana uzun bir **token** verir (`123456789:ABC...` gibi). Bunu bir yere kaydet.
4. Oluşan botunu aç ve **Başlat (/start)** düğmesine bas. Bunu yapmazsan bot sana mesaj atamaz.
5. Telegram'da **@userinfobot**'a yaz. Sana **Id** numaranı söyler (örn. `987654321`). Bu senin **Chat ID**'n.

## 2. GitHub'a kur (7/24 ücretsiz)

1. github.com'da ücretsiz bir hesap aç.
2. Sağ üstteki **+** → **New repository** de. İsim olarak örn. `teknisyen-bot` yaz ve **Public** seç.
   (Public olunca kullanım süresi sınırsız ve ücretsiz olur. Token'ın gizli kalır çünkü onu "Secrets" kısmına gireceksin.)
3. **Add file → Upload files** ile zip'in içindeki **bütün dosya ve klasörleri** yükle.
   `.github/workflows/bot.yml` dosyasının da yüklendiğinden emin ol.
   Telefondan klasör yüklenmiyorsa: **Add file → Create new file** de, dosya adı kısmına
   `.github/workflows/bot.yml` yaz ve dosyanın içeriğini yapıştır.
4. Repo'da **Settings → Secrets and variables → Actions → New repository secret** kısmına iki secret ekle:
   - `TELEGRAM_TOKEN` → BotFather'ın verdiği token
   - `TELEGRAM_CHAT_ID` → @userinfobot'un verdiği Id
5. **Actions** sekmesine gir. Sorarsa iş akışlarını etkinleştir. Sonra **Teknisyen Ilan Botu → Run workflow** de.

Birkaç dakika içinde Telegram'a **"Teknisyen ilan botu kuruldu!"** mesajı gelir.
Şu an yayında olan uygun ilanlar varsa onlar da gelir.

**Önemli:** İlk mesajda *"Şu sitelere ulaşılamadı"* uyarısı gelebilir. Bazı devlet siteleri yurt dışından gelen bağlantıları engelliyor ve GitHub'ın sunucuları yurt dışında. Bu uyarıyı görürsen botu aşağıdaki 3. yöntemle Türkiye'deki bir cihazda çalıştır.

Bot her sabah 09:00'dan sonra bir **"🟢 Bot çalışıyor"** mesajı atar. Bu mesaj gelmiyorsa bir sorun vardır.
GitHub, 60 gün boyunca hiç işlem yapılmayan repolarda zamanlanmış görevleri durdurabilir. Böyle bir e-posta gelirse Actions sekmesinden tekrar **Enable** demen yeterli.

## 3. Türkiye'deki bir cihazda çalıştırma (gerekirse)

Önce `ayarlar.txt` dosyasını aç, token'ı ve Chat ID'ni yaz.
(Bu dosyayı doldurduysan GitHub'a yükleme, yoksa token'ın herkese görünür.)

**Windows bilgisayar:** python.org'dan Python'ı kur (kurarken *"Add Python to PATH"* kutusunu işaretle). Sonra `baslat_windows.bat` dosyasına çift tıkla. Pencere açık kaldığı sürece bot çalışır.

**Eski bir Android telefon (7/24 için ideal):** F-Droid'den **Termux** uygulamasını kur. Dosyaları telefona at ve Termux'ta şunları yaz:
```
termux-setup-storage
pkg install python
cd storage/downloads/elektrik-teknisyen-bot
pip install -r requirements.txt
termux-wake-lock
python bot.py --loop 1800
```
Telefonu şarjda ve Wi-Fi'da bırak.

## Ayarlar

- İŞKUR özel sektör ilanlarını istemiyorsan `ISKUR_OZEL` değerini `0` yap. Bu değer GitHub'da `bot.yml` dosyasında, kendi cihazında `ayarlar.txt` dosyasında.
- Yeni anahtar kelime eklemek istersen `matcher.py` dosyasındaki `FIELD_RE` satırına ekleyebilirsin.
- Telegram bağlantısını test etmek için: `python bot.py --test`
