"""
Nakit Akışı Monte Carlo Simülasyonu
-----------------------------------
1) Hayali bir şirket için 36 aylık SENTETİK geçmiş veri üretir.
2) Satış trendi, mevsimsellik, tahsilat ve maliyet dağılımlarını geçmişten tahmin eder.
3) Sonraki 12 ay için 10.000 senaryo üretir.
4) Power BI'a hazır Excel dosyası yazar.
Gerekli paketler: pip install numpy pandas scipy xlsxwriter
"""
import sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

N = 10_000            # senaryo sayısı
H = 12                # tahmin ufku (ay)
TOHUM = int(sys.argv[1]) if len(sys.argv) > 1 else 42
CIKTI = "nakit_akisi_verisi.xlsx"

# --- Varsayımlar (geçmişten tahmin EDİLMEYEN, elle belirlenen değerler) ---
BASLANGIC_NAKIT = 6_000_000   # simülasyon başındaki kasa (TL)
TAHSIL_EDILEMEYEN = 0.015     # satışın hiç tahsil edilemeyen payı
TAHSILAT_BELIRSIZLIK = 0.04   # ortalama tahsilat oranının senaryolar arası std sapması
MALIYET_BELIRSIZLIK = 0.02    # ortalama maliyet oranının senaryolar arası std sapması
GIDER_ARTIS_ORT, GIDER_ARTIS_STD = 0.25, 0.05   # ocak ayı sabit gider artışı
SOK_OLASILIK = 0.05           # bir ayda beklenmedik gider çıkma olasılığı
SOK_MEDYAN, SOK_SIGMA = 1_200_000, 0.5          # beklenmedik gider (lognormal)
YATIRIM_AYI, YATIRIM = pd.Timestamp("2027-05-01"), 4_000_000  # planlı makine alımı

# ---------- 1) Sentetik geçmiş (sabit tohum: geçmiş her çalıştırmada aynı) ----------
g = np.random.default_rng(7)
gecmis_ay = pd.date_range("2023-12-01", periods=36, freq="MS")
mevsim = np.array([.90, .88, .97, 1.0, 1.04, 1.06, .98, .94, 1.02, 1.05, 1.06, 1.10])
t = np.arange(36)
satis = 7_000_000 * 1.018 ** t * mevsim[gecmis_ay.month - 1] * np.exp(g.normal(0, .07, 36))
tah_oran = np.clip(g.normal(.55, .06, 36), 0, 1)
mal_oran = np.clip(g.normal(.62, .03, 36), 0, 1)
yil_artis = {2023: 1, 2024: 1.22, 2025: 1.22 * 1.25, 2026: 1.22 * 1.25 * 1.24}
sabit = np.array([2_000_000 * yil_artis[y] for y in gecmis_ay.year])
onceki = np.r_[6_800_000, satis[:-1]]
onceki_oran = np.r_[.55, tah_oran[:-1]]
tahsilat = satis * tah_oran + onceki * (1 - onceki_oran - TAHSIL_EDILEMEYEN)
gecmis = pd.DataFrame({
    "Ay": gecmis_ay, "Satis": satis, "AyniAyTahsilatOrani": tah_oran, "MaliyetOrani": mal_oran,
    "Tahsilat": tahsilat, "TedarikciOdemesi": satis * mal_oran, "SabitGider": sabit})
gecmis["NetAkis"] = gecmis.Tahsilat - gecmis.TedarikciOdemesi - gecmis.SabitGider

# ---------- 2) Geçmişten parametre tahmini: log(satış) = trend + ay etkisi ----------
X = np.column_stack([t, np.eye(12)[gecmis_ay.month - 1]])
y = np.log(gecmis.Satis.to_numpy())
beta, *_ = np.linalg.lstsq(X, y, rcond=None)
artik = y - X @ beta
s_satis = np.sqrt(artik @ artik / (len(y) - X.shape[1]))
trend_se = s_satis * np.sqrt(np.linalg.inv(X.T @ X)[0, 0])
tah_ort, tah_std = gecmis.AyniAyTahsilatOrani.agg(["mean", "std"])
mal_ort, mal_std = gecmis.MaliyetOrani.agg(["mean", "std"])

# ---------- 3) Simülasyon ----------
r = np.random.default_rng(TOHUM)
aylar = pd.date_range("2026-12-01", periods=H, freq="MS")
s_trend = r.normal(beta[0], trend_se, N)                    # senaryonun satış trendi
s_tah = r.normal(tah_ort, TAHSILAT_BELIRSIZLIK, N)          # senaryonun ort. tahsilat oranı
s_mal = r.normal(mal_ort, MALIYET_BELIRSIZLIK, N)           # senaryonun ort. maliyet oranı
s_artis = r.normal(GIDER_ARTIS_ORT, GIDER_ARTIS_STD, N)     # ocak gider artışı

k = np.arange(1, H + 1)
taban = beta[0] * 35 + beta[1:][aylar.month - 1]
S = np.exp(taban + s_trend[:, None] * k + r.normal(0, s_satis, (N, H)))
C = np.clip(r.normal(s_tah[:, None], tah_std, (N, H)), 0, 1 - TAHSIL_EDILEMEYEN)
M = np.clip(r.normal(s_mal[:, None], mal_std, (N, H)), 0, 1)
S_once = np.column_stack([np.full(N, satis[-1]), S[:, :-1]])
C_once = np.column_stack([np.full(N, tah_oran[-1]), C[:, :-1]])
T = S * C + S_once * (1 - C_once - TAHSIL_EDILEMEYEN)
TED = S * M
SG = np.where(aylar.year.to_numpy() == 2026, sabit[-1], sabit[-1] * (1 + s_artis[:, None]))
SOK = (r.random((N, H)) < SOK_OLASILIK) * r.lognormal(np.log(SOK_MEDYAN), SOK_SIGMA, (N, H))
YAT = np.where(aylar == YATIRIM_AYI, YATIRIM, 0) * np.ones((N, 1))
kalem = {"Tahsilat": T, "TedarikciOdemesi": TED, "SabitGider": SG, "BeklenmedikGider": SOK, "Yatirim": YAT}
kalem = {a: np.rint(v).astype("int64") for a, v in kalem.items()}
NET = kalem["Tahsilat"] - sum(v for a, v in kalem.items() if a != "Tahsilat")
BAKIYE = BASLANGIC_NAKIT + NET.cumsum(1)

sim = pd.DataFrame({"SenaryoID": np.repeat(np.arange(1, N + 1), H), "Ay": np.tile(aylar, N),
                    **{a: v.ravel() for a, v in kalem.items()},
                    "NetAkis": NET.ravel(), "NakitBakiye": BAKIYE.ravel()})
sen = pd.DataFrame({
    "SenaryoID": np.arange(1, N + 1), "EnDusukNakit": BAKIYE.min(1), "DonemSonuNakit": BAKIYE[:, -1],
    "OrtSatis": S.mean(1).round(0), "OrtTahsilatOrani": C.mean(1), "OrtMaliyetOrani": M.mean(1),
    "GiderArtisi": s_artis, "ToplamBeklenmedik": kalem["BeklenmedikGider"].sum(1)})

# ---------- Duyarlılık: sürücü ile en düşük nakit arasındaki Spearman korelasyonu ----------
ad = {"OrtSatis": "Satış düzeyi", "OrtTahsilatOrani": "Aynı ay tahsilat oranı", "OrtMaliyetOrani": "Maliyet oranı",
      "GiderArtisi": "Sabit gider artışı", "ToplamBeklenmedik": "Beklenmedik giderler"}
duy = pd.DataFrame([{"Degisken": v, "Korelasyon": round(float(spearmanr(sen[c], sen.EnDusukNakit)[0]), 3)} for c, v in ad.items()])
duy["MutlakEtki"] = duy.Korelasyon.abs()
duy = duy.sort_values("MutlakEtki", ascending=False)

kisa = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
tum = gecmis_ay.append(aylar)
tarih = pd.DataFrame({"Ay": tum, "AyAdi": [f"{kisa[d.month-1]} {d.year}" for d in tum],
                      "AySira": tum.year * 100 + tum.month, "Donem": ["Geçmiş"] * 36 + ["Tahmin"] * H})
G, V = "Sentetik geçmişten tahmin", "Varsayım"
par = pd.DataFrame([
    ("Senaryo sayısı", N, V), ("Başlangıç nakdi (TL)", BASLANGIC_NAKIT, V),
    ("Aylık satış trendi (log)", beta[0], G), ("Trend standart hatası", trend_se, G),
    ("Aylık satış oynaklığı (log)", s_satis, G),
    ("Aynı ay tahsilat oranı, ortalama", tah_ort, G), ("Aynı ay tahsilat oranı, aylık std", tah_std, G),
    ("Tahsilat ortalaması belirsizliği (std)", TAHSILAT_BELIRSIZLIK, V), ("Tahsil edilemeyen pay", TAHSIL_EDILEMEYEN, V),
    ("Maliyet oranı, ortalama", mal_ort, G), ("Maliyet oranı, aylık std", mal_std, G),
    ("Maliyet ortalaması belirsizliği (std)", MALIYET_BELIRSIZLIK, V),
    ("Ocak sabit gider artışı, ortalama", GIDER_ARTIS_ORT, V), ("Ocak sabit gider artışı, std", GIDER_ARTIS_STD, V),
    ("Beklenmedik gider aylık olasılığı", SOK_OLASILIK, V), ("Beklenmedik gider medyanı (TL)", SOK_MEDYAN, V),
    ("Beklenmedik gider log std", SOK_SIGMA, V),
    ("Planlı yatırım, Mayıs 2027 (TL)", YATIRIM, V)], columns=["Parametre", "Deger", "Kaynak"])
for c in ["Satis", "Tahsilat", "TedarikciOdemesi", "SabitGider", "NetAkis"]:
    gecmis[c] = gecmis[c].round(0)

# ---------- 4) Excel (her sayfada adlandırılmış bir tablo) ----------
if "--yazma" not in sys.argv:
    with pd.ExcelWriter(CIKTI, engine="xlsxwriter", datetime_format="yyyy-mm-dd") as w:
        wb = w.book
        wb.formats[0].set_font_name("Arial"); wb.formats[0].set_font_size(10)
        f = lambda n: wb.add_format({"font_name": "Arial", "font_size": 10, "num_format": n})
        para, oran, tar, duz, kor = f("#,##0"), f("0.0%"), f("yyyy-mm-dd"), f("General"), f("0.000")
        for isim, df in {"Parametreler": par, "Tarih": tarih, "Gecmis": gecmis, "Senaryolar": sen,
                         "Simulasyon": sim, "Duyarlilik": duy}.items():
            df.to_excel(w, sheet_name=isim, index=False)
            ws = w.sheets[isim]
            ws.add_table(0, 0, len(df), len(df.columns) - 1, {"name": "tbl" + isim, "style": "Table Style Light 1",
                         "columns": [{"header": c} for c in df.columns]})
            ws.freeze_panes(1, 0)
            for i, c in enumerate(df.columns):
                b = (tar if c == "Ay" else oran if "Oran" in c or c == "GiderArtisi" else kor if c in ("Korelasyon", "MutlakEtki")
                     else duz if c in ("SenaryoID", "AySira", "Deger") or df[c].dtype == object or isim == "Tarih" else para)
                ws.set_column(i, i, 40 if c in ("Parametre", "Degisken", "Kaynak") else 21, b)

# ---------- Kontrol değerleri ----------
p = (sen.EnDusukNakit < 0).mean()
print(f"12 ayda nakit açığı olasılığı: {p:.2%}  (±{1.96*np.sqrt(p*(1-p)/N):.2%})")
for ek in (2_000_000, 4_000_000, 6_000_000): print(f"  +{ek:,} TL ek nakitle: {(sen.EnDusukNakit + ek < 0).mean():.2%}")
print(f"%95 güven için gereken ek nakit: {max(0, -np.quantile(sen.EnDusukNakit, .05)):,.0f} TL")
print("Dönem sonu P10/P50/P90:", *(f"{q:,.0f}" for q in np.quantile(sen.DonemSonuNakit, [.1, .5, .9])))
print("Ay bazında açık olasılığı:", dict(zip(tarih.AyAdi[36:], (BAKIYE < 0).mean(0).round(4).tolist())))
print(duy.to_string(index=False))
