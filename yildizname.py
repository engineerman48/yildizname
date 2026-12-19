import streamlit as st
import datetime
import math
import ephem
import pandas as pd
from google import genai

st.set_page_config(page_title="İlm-i Nücûm & Yıldızname Risalesi", page_icon="🌙", layout="wide")
if "giris_yapildi" not in st.session_state:
    st.session_state.giris_yapildi = False

if not st.session_state.giris_yapildi:
    st.title("🔒 Özel Erişim")
    girilen_sifre = st.text_input("Giriş Şifresi", type="password")
    if st.button("Giriş Yap"):
        dogru_sifre = st.secrets.get("UYGULAMA_SIFRESI", "1234")
        if girilen_sifre == dogru_sifre:
            st.session_state.giris_yapildi = True
            st.rerun()
        else:
            st.error("Hatalı şifre!")
    st.stop()

SEHIRLER = {
    "İstanbul": ("41.0082", "28.9784"), "Ankara": ("39.9334", "32.8597"), "İzmir": ("38.4237", "27.1428"),
    "Muğla": ("37.2153", "28.3636"), "Antalya": ("36.8969", "30.7133"), "Bursa": ("40.1885", "29.0610"),
    "Adana": ("37.0000", "35.3213"), "Konya": ("37.8746", "32.4932"), "Gaziantep": ("37.0662", "37.3833"),
    "Trabzon": ("41.0027", "39.7168"), "Samsun": ("41.2867", "36.3300"), "Diyarbakır": ("37.9144", "40.2306"),
    "Erzurum": ("39.9043", "41.2679"), "Eskişehir": ("39.7767", "30.5206"), "Kayseri": ("38.7312", "35.4787"),
    "Mersin": ("36.8121", "34.6415"), "Denizli": ("37.7765", "29.0864"), "Aydın": ("37.8560", "27.8416"),
    "Balıkesir": ("39.6484", "27.8826"), "Manisa": ("38.6191", "27.4289"), "Diğer (Türkiye Merkez)": ("39.0000", "35.0000")
}

RUMI_AYLAR = {
    1: "Kânûn-ı Sânî (Ocak)", 2: "Şubat", 3: "Mart", 4: "Nisan",
    5: "Mayıs", 6: "Haziran", 7: "Temmuz", 8: "Ağustos",
    9: "Eylül", 10: "Teşrîn-i Evvel (Ekim)", 11: "Teşrîn-i Sânî (Kasım)", 12: "Kânûn-ı Evvel (Aralık)"
}

def rumi_tarih_hesapla(tarih):
    rumi_dt = tarih - datetime.timedelta(days=13)
    if rumi_dt.month in (1, 2):
        rumi_yil = rumi_dt.year - 585
    else:
        rumi_yil = rumi_dt.year - 584
    ay_adi = RUMI_AYLAR[rumi_dt.month]
    return f"{rumi_dt.day} {ay_adi} {rumi_yil}", ay_adi

EBCED_HARFLER = {
    'a': 1, 'e': 1, 'ı': 1, 'i': 1, 'u': 1, 'ü': 1, 'o': 1, 'ö': 1,
    'b': 2, 'p': 2, 'c': 3, 'ç': 3, 'd': 4, 'h': 5, 'v': 6, 'w': 6,
    'z': 7, 'j': 7, 't': 9, 'y': 10, 'k': 20, 'g': 20, 'ğ': 1000,
    'l': 30, 'm': 40, 'n': 50, 's': 60, 'ş': 300, 'f': 80, 'r': 200, 'q': 100
}

def ebced_hesapla(isim):
    if not isim:
        return 0
    temiz = isim.lower().strip()
    harfler_tr = "abcçdefgğhıijklmnoöprsştuüvyz"
    temiz = "".join([c for c in temiz if c in harfler_tr or c == " "])
    kelimeler = temiz.split()
    toplam = 0
    for kelime in kelimeler:
        if not kelime:
            continue
        sonu_te_merbuta = False
        if len(kelime) >= 4 and kelime[-1] in ('a', 'e') and kelime not in ("mustafa", "musa", "isa", "yahya", "murtaza", "rıza", "ali", "veli"):
            sonu_te_merbuta = True

        for idx, harf in enumerate(kelime):
            if harf in ('a', 'e', 'ı', 'i', 'o', 'ö', 'u', 'ü'):
                if idx == 0:
                    toplam += 1
                elif idx == len(kelime) - 1 and sonu_te_merbuta:
                    toplam += 400
                elif harf in ('i', 'ı') and idx == len(kelime) - 1:
                    toplam += 10
                elif harf in ('u', 'ü', 'o', 'ö'):
                    toplam += 6
                elif harf == 'a' and idx > 1:
                    toplam += 1
            else:
                toplam += EBCED_HARFLER.get(harf, 0)
    return toplam

YILDIZNAME_BURCLARI = {
    1: {"ad": "Hamel (Koç)", "unsur": "Ateş", "mizac": "Safravî (Sıcak ve Kuru)", "gezegen": "Merih (Mars)", "maden": "Demir", "tas": "Yakut & Akik", "gun": "Salı", "sayi": 9},
    2: {"ad": "Sevr (Boğa)", "unsur": "Toprak", "mizac": "Sevdavî (Soğuk ve Kuru)", "gezegen": "Zühre (Venüs)", "maden": "Bakır", "tas": "Zümrüt & Turkuaz", "gun": "Cuma", "sayi": 6},
    3: {"ad": "Cevzâ (İkizler)", "unsur": "Hava", "mizac": "Demevî (Sıcak ve Nemli)", "gezegen": "Utârid (Merkür)", "maden": "Cıva & Alaşım", "tas": "Akik & Sitrin", "gun": "Çarşamba", "sayi": 5},
    4: {"ad": "Seretân (Yengeç)", "unsur": "Su", "mizac": "Balgamî (Soğuk ve Nemli)", "gezegen": "Kamer (Ay)", "maden": "Gümüş", "tas": "İnci & Aytaşı", "gun": "Pazartesi", "sayi": 2},
    5: {"ad": "Esed (Aslan)", "unsur": "Ateş", "mizac": "Safravî (Sıcak ve Kuru)", "gezegen": "Şems (Güneş)", "maden": "Altın", "tas": "Kehribar & Kaplangözü", "gun": "Pazar", "sayi": 1},
    6: {"ad": "Sünbüle (Başak)", "unsur": "Toprak", "mizac": "Sevdavî (Soğuk ve Kuru)", "gezegen": "Utârid (Merkür)", "maden": "Cıva & Platin", "tas": "Yeşim & Safir", "gun": "Çarşamba", "sayi": 5},
    7: {"ad": "Mîzân (Terazi)", "unsur": "Hava", "mizac": "Demevî (Sıcak ve Nemli)", "gezegen": "Zühre (Venüs)", "maden": "Bakır & Bronz", "tas": "Opal & Lapis Lazuli", "gun": "Cuma", "sayi": 6},
    8: {"ad": "Akreb (Akrep)", "unsur": "Su", "mizac": "Balgamî (Soğuk ve Nemli)", "gezegen": "Merih (Mars)", "maden": "Çelik & Demir", "tas": "Lal (Granat) & Obsidyen", "gun": "Salı", "sayi": 9},
    9: {"ad": "Kavs (Yay)", "unsur": "Ateş", "mizac": "Safravî (Sıcak ve Kuru)", "gezegen": "Müşterî (Jüpiter)", "maden": "Kalay", "tas": "Firuze & Ametist", "gun": "Perşembe", "sayi": 3},
    10: {"ad": "Cedy (Oğlak)", "unsur": "Toprak", "mizac": "Sevdavî (Soğuk ve Kuru)", "gezegen": "Zühal (Satürn)", "maden": "Kurşun", "tas": "Oniks & Dumanlı Kuvars", "gun": "Cumartesi", "sayi": 8},
    11: {"ad": "Delv (Kova)", "unsur": "Hava", "mizac": "Demevî (Sıcak ve Nemli)", "gezegen": "Zühal (Satürn)", "maden": "Kurşun & Alüminyum", "tas": "Ametist & Akuamarin", "gun": "Cumartesi", "sayi": 4},
    12: {"ad": "Hût (Balık)", "unsur": "Su", "mizac": "Balgamî (Soğuk ve Nemli)", "gezegen": "Müşterî (Jüpiter)", "maden": "Kalay & Platin", "tas": "Akuamarin & Mercan", "gun": "Perşembe", "sayi": 7}
}
ZODYAK_ISIMLERI = [
    "Hamel (Koç)", "Sevr (Boğa)", "Cevzâ (İkizler)", "Seretân (Yengeç)",
    "Esed (Aslan)", "Sünbüle (Başak)", "Mîzân (Terazi)", "Akreb (Akrep)",
    "Kavs (Yay)", "Cedy (Oğlak)", "Delv (Kova)", "Hût (Balık)"
]

def ekliptik_burc_bul(gezegen_obj):
    ekl = ephem.Ecliptic(gezegen_obj)
    derece = math.degrees(ekl.lon) % 360
    burc_idx = int(derece // 30)
    burc_ici_derece = round(derece % 30, 1)
    return f"{ZODYAK_ISIMLERI[burc_idx]} ({burc_ici_derece}°)"

def gokyuzu_hesapla(tarih, saat, sehir_adi):
    enlem, boylam = SEHIRLER.get(sehir_adi, ("39.0000", "35.0000"))
    yerel_dt = datetime.datetime.combine(tarih, saat)
    utc_dt = yerel_dt - datetime.timedelta(hours=3)

    gozlemci = ephem.Observer()
    gozlemci.lat = enlem
    gozlemci.lon = boylam
    gozlemci.date = utc_dt.strftime("%Y/%m/%d %H:%M:%S")

    gunes = ephem.Sun(gozlemci)
    ay = ephem.Moon(gozlemci)
    merkur = ephem.Mercury(gozlemci)
    venus = ephem.Venus(gozlemci)
    mars = ephem.Mars(gozlemci)
    jupiter = ephem.Jupiter(gozlemci)
    saturn = ephem.Saturn(gozlemci)

    ay_aydinlanma = round(ay.phase, 1)
    sun_lon = math.degrees(ephem.Ecliptic(gunes).lon) % 360
    moon_lon = math.degrees(ephem.Ecliptic(ay).lon) % 360
    faz_acisi = (moon_lon - sun_lon) % 360

    if faz_acisi < 45:
        ay_fazi_adi = "🌑 Yeni Ay (Muhâk / Başlangıç Fazı)"
    elif faz_acisi < 90:
        ay_fazi_adi = "🌒 Büyüyen Hilal (Niyet ve Atılım Fazı)"
    elif faz_acisi < 135:
        ay_fazi_adi = "🌓 İlk Dördün (Mücadele ve Karar Fazı)"
    elif faz_acisi < 180:
        ay_fazi_adi = "🌔 Büyüyen Ay (Olgunlaşma ve Üretim Fazı)"
    elif faz_acisi < 225:
        ay_fazi_adi = "🌕 Dolunay (Bedir / Zirve ve Duygu Yoğunluğu)"
    elif faz_acisi < 270:
        ay_fazi_adi = "🌖 Küçülen Ay (Bilgelik ve Paylaşım Fazı)"
    elif faz_acisi < 315:
        ay_fazi_adi = "🌗 Son Dördün (İçe Dönüş ve Arınma Fazı)"
    else:
        ay_fazi_adi = "🌘 Balzamik / Küçülen Hilal (Sezgi ve Teslimiyet Fazı)"

    gezegen_konumlari = {
        "Şems (Güneş)": ekliptik_burc_bul(gunes),
        "Kamer (Ay)": ekliptik_burc_bul(ay),
        "Utârid (Merkür)": ekliptik_burc_bul(merkur),
        "Zühre (Venüs)": ekliptik_burc_bul(venus),
        "Merih (Mars)": ekliptik_burc_bul(mars),
        "Müşterî (Jüpiter)": ekliptik_burc_bul(jupiter),
        "Zühal (Satürn)": ekliptik_burc_bul(saturn)
    }

    return {
        "gercek_gunes_burcu": ekliptik_burc_bul(gunes),
        "ay_burcu": ekliptik_burc_bul(ay),
        "ay_fazi": ay_fazi_adi,
        "ay_aydinlanma": ay_aydinlanma,
        "gezegenler": gezegen_konumlari
    }
st.title("🌙 İlm-i Nücûm & Kadim Yıldızname Risalesi")
st.markdown("Geleneksel **Ebced-i Kebîr**, **Rumi Takvim**, doğum anınızdaki gökyüzü haritası ve **bugünün anlık gezegen/Ay geçişleri (transitler)** birleştirilerek size özel yıldızname ve günlük öngörü çıkarılır.")

with st.sidebar:
    st.header("📜 Doğum ve İsim Bilgileri")
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        api_key = st.text_input("Google Gemini API Anahtarı", type="password")

    kisi_adi = st.text_input("Adınız (Varsa İkinci Adınızla)", placeholder="Örn: Mehmet Ali")
    anne_adi = st.text_input("Anne Adınız", placeholder="Örn: Fatma")
    cinsiyet = st.selectbox("Cinsiyet", ["Erkek", "Kadın"])

    st.write("Doğum Tarihiniz (Miladi)")
    col_gun, col_ay, col_yil = st.columns([1, 1.4, 1.2])
    aylar_liste = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    
    with col_gun:
        secilen_gun = st.selectbox("Gün", list(range(1, 32)), index=14)
    with col_ay:
        secilen_ay_adi = st.selectbox("Ay", aylar_liste, index=4)
        secilen_ay = aylar_liste.index(secilen_ay_adi) + 1
    with col_yil:
        yillar_liste = list(range(datetime.date.today().year, 1929, -1))
        secilen_yil = st.selectbox("Yıl", yillar_liste, index=yillar_liste.index(1990))

    try:
        dogum_tarihi = datetime.date(secilen_yil, secilen_ay, secilen_gun)
    except ValueError:
        st.error("Seçtiğiniz ay için geçersiz bir gün girdiniz (Örn: 30 Şubat). Lütfen günü düzeltin.")
        st.stop()

    dogum_saati = st.time_input("Doğum Saatiniz", value=datetime.time(12, 0))
    dogum_sehri = st.selectbox("Doğum Yeriniz", list(SEHIRLER.keys()))

    analiz_butonu = st.button("✨ Yıldıznameyi ve Günlük Öngörüyü Aç", type="primary", use_container_width=True)

if analiz_butonu:
    if not kisi_adi.strip() or not anne_adi.strip():
        st.warning("Lütfen hem kendi adınızı hem de anne adınızı eksiksiz girin.")
        st.stop()

    su_an_tr = datetime.datetime.utcnow() + datetime.timedelta(hours=3)
    bugun_tarih = su_an_tr.date()
    bugun_saat = su_an_tr.time()

    kisi_ebced = ebced_hesapla(kisi_adi)
    anne_ebced = ebced_hesapla(anne_adi)
    toplam_ebced = kisi_ebced + anne_ebced

    kalan_12 = toplam_ebced % 12
    if kalan_12 == 0:
        kalan_12 = 12
    yildizname_veri = YILDIZNAME_BURCLARI[kalan_12]

    kalan_9 = toplam_ebced % 9
    if kalan_9 == 0:
        kalan_9 = 9

    rumi_tam, rumi_ay = rumi_tarih_hesapla(dogum_tarihi)
    dogum_gokyuzu = gokyuzu_hesapla(dogum_tarihi, dogum_saati, dogum_sehri)
    bugun_gokyuzu = gokyuzu_hesapla(bugun_tarih, bugun_saat, dogum_sehri)

    st.success(f"**{kisi_adi.title()}** (Anne: **{anne_adi.title()}**) için Kadim Yıldızname ve **{su_an_tr.strftime('%d.%m.%Y')}** Tarihli Gökyüzü Geçiş Haritası Çıkarıldı.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Ebced Değeri", f"{toplam_ebced}", f"Kişi: {kisi_ebced} + Anne: {anne_ebced}")
    c2.metric("Yıldızname Burcu (Ebced)", yildizname_veri["ad"], f"Unsur: {yildizname_veri['unsur']}")
    c3.metric("Gerçek Güneş Burcu", dogum_gokyuzu["gercek_gunes_burcu"].split(" (")[0], dogum_gokyuzu["gercek_gunes_burcu"].split(" (")[1].replace(")", ""))
    c4.metric("Bugün Ay'ın Burcu", bugun_gokyuzu["ay_burcu"].split(" (")[0], bugun_gokyuzu["ay_fazi"].split(" (")[0])

    st.divider()

    sol_kolon, sag_kolon = st.columns([1.1, 1.1])

    with sol_kolon:
        st.subheader("🧿 Kozmik Kimlik & Tabiat Kartı")
        kimlik_tablosu = pd.DataFrame({
            "Özellik": [
                "Rumi Doğum Tarihi", "Yönetici Gezegen", "Tabiat & Mizaç", "Uğurlu Maden", "Uğurlu Taş",
                "Uğurlu Gün & Sayı", "Doğum Anı Ay Burcu", "Doğum Anı Ay Fazı", "Bugünkü Ay Fazı"
            ],
            "Karşılığı": [
                rumi_tam,
                yildizname_veri["gezegen"],
                yildizname_veri["mizac"],
                yildizname_veri["maden"],
                yildizname_veri["tas"],
                f"{yildizname_veri['gun']} (Sayı: {yildizname_veri['sayi']})",
                dogum_gokyuzu["ay_burcu"],
                f"{dogum_gokyuzu['ay_fazi']} (%{dogum_gokyuzu['ay_aydinlanma']})",
                f"{bugun_gokyuzu['ay_fazi']} (%{bugun_gokyuzu['ay_aydinlanma']})"
            ]
        })
        st.table(kimlik_tablosu)

    with sag_kolon:
        st.subheader("🌌 Doğum Anı ve Bugünkü Gezegen Konumları")
        gezegen_df = pd.DataFrame({
            "Gök Cismi": list(dogum_gokyuzu["gezegenler"].keys()),
            "Doğum Anı Konumu": list(dogum_gokyuzu["gezegenler"].values()),
            f"Bugün ({su_an_tr.strftime('%d.%m.%Y')})": list(bugun_gokyuzu["gezegenler"].values())
        })
        st.table(gezegen_df)

    st.divider()
    st.subheader("📖 Müneccimbaşı'nın Yıldızname ve Günlük Öngörü Risalesi")

    if not api_key:
        st.info("Detaylı yapay zeka yorumu için sol menüden veya Secrets bölümünden GEMINI_API_KEY tanımlayın.")
    else:
        with st.spinner("Doğum haritanız ve bugünkü gökyüzü geçişleri karşılaştırılarak yorumlanıyor..."):
            prompt_metni = f"""
Sen klasik Osmanlı İlm-i Nücûm, Marifetname (Erzurumlu İbrahim Hakkı geleneği) ve kadim yıldızname ilmine hakim bilge bir müneccimbaşısın.
Aşağıdaki matematiksel ebced, Rumi takvim, doğum anı haritası ve BUGÜNÜN ({su_an_tr.strftime('%d.%m.%Y %H:%M')}) gerçek gökyüzü konumlarını karşılaştırarak kişi için derinlikli, akıcı ve yol gösterici bir Yıldızname Risalesi kaleme al:

[KİŞİSEL & DOĞUM HARİTASI VERİLERİ]
- Kişi Adı: {kisi_adi} ({cinsiyet}) | Anne Adı: {anne_adi}
- Miladi Doğum: {dogum_tarihi.strftime('%d.%m.%Y')} Saat: {dogum_saati.strftime('%H:%M')} ({dogum_sehri})
- Rumi Doğum Tarihi: {rumi_tam}
- Ebced-i Kebîr Toplamı: {toplam_ebced} (Kişi: {kisi_ebced}, Anne: {anne_ebced})
- Yıldızname Burcu (Ebced Mod 12): {yildizname_veri['ad']} | Unsuru: {yildizname_veri['unsur']} | Mizacı: {yildizname_veri['mizac']}
- Yönetici Gezegeni: {yildizname_veri['gezegen']} | Madeni: {yildizname_veri['maden']} | Taşı: {yildizname_veri['tas']}
- Doğum Anı Gerçek Güneş Burcu: {dogum_gokyuzu['gercek_gunes_burcu']}
- Doğum Anı Ay Burcu ve Fazı: {dogum_gokyuzu['ay_burcu']} - {dogum_gokyuzu['ay_fazi']}
- Doğum Anı Gezegen Konumları: {dogum_gokyuzu['gezegenler']}

[BUGÜNÜN ({su_an_tr.strftime('%d.%m.%Y')}) ANLIK GÖKYÜZÜ GEÇİŞLERİ (TRANSİTLER)]
- Bugün Ay'ın Bulunduğu Burç ve Fazı: {bugun_gokyuzu['ay_burcu']} | {bugun_gokyuzu['ay_fazi']}
- Bugünkü Gezegen Konumları: {bugun_gokyuzu['gezegenler']}

Lütfen yorumunu tam olarak şu 9 ana başlık altında düzenli, doyurucu ve kişiye doğrudan hitap eden bir dille yaz (Özellikle ilk iki başlıkta bugünün gökyüzü konumlarıyla kişinin doğum haritası ve yönetici gezegeni arasındaki etkileşimi net yorumla):

1. **🔮 Bugünün Gökyüzü Öngörüsü: Bugün Neler Yaşanabilir? ({su_an_tr.strftime('%d.%m.%Y')})** (Bugün Ay'ın bulunduğu burcun ve bugünkü gezegen konumlarının, kişinin doğum haritası ve yönetici gezegeniyle oluşturduğu etkiye göre gün içinde karşılaşabileceği olaylar, fırsatlar, iletişim ve ruh hali)
2. **⚠️ Bugün Dikkat Edilmesi Gereken Konular** (Bugünkü gökyüzü açıları ve Ay fazı nedeniyle gün içinde sakınılması gereken durumlar, sabırsızlık/yanlış anlaşılma riskleri, maddi veya bedensel hassasiyetler ve günün koruyucu tavsiyesi)
3. **Tabiat, Mizaç ve Karakter Analizi** (Hem ebced burcunu hem gerçek Güneş/Ay burcunu birleştirerek)
4. **Ay Fazlarının Ruh Haline Etkisi** (Doğumundaki ay fazına göre hangi ay fazlarında enerjisinin yükseldiği, hangilerinde içe kapandığı ve nasıl denge kuracağı)
5. **Geçmişin İzleri ve Hayat Dönüm Noktaları** (Çocukluk ve gençlik yıllarındaki ruhsal sınavlar ve karakterini şekillendiren olaylar)
6. **Sağlık, Tabiat Dengesi ve Hassas Organlar** (Mizacına ve gezegenine göre vücudunda hassas olan bölgeler, beslenme ve yaşam tarzı önerileri — geleneksel mizaç bilgisi çerçevesinde)
7. **Aşk, Evlilik Hayatı ve Uyumlu Burçlar** (Evlilikteki tutumu, eş seçiminde dikkat etmesi gerekenler, en uyumlu olduğu ve zorlanacağı burçlar/unsurlar)
8. **İş Hayatı, Rızık Kapıları ve Kariyer** (Hangi meslek ve ticaret alanlarında bereket bulacağı, ortaklık uyumu ve maddi döngüler)
9. **Gelecek Dönem Öngörüleri ve Kadim Tavsiyeler** (Önümüzdeki süreçte dikkat etmesi gereken hususlar, yıldızını yükseltecek renkler, taşlar ve manevi öğütler)
"""
            try:
                client = genai.Client(api_key=api_key)
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt_metni
                )
                st.markdown(response.text)
            except Exception as e:
                st.error(f"Yorum oluşturulurken geçici bir bağlantı hatası oluştu: {e}")
