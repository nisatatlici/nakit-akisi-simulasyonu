# Nakit Akışı Risk Simülasyonu

**Soru:** Bir şirketin nakdi önümüzdeki 12 ayda eksiye düşer mi, düşerse ne kadar ek nakit gerekir?

Bu projede 10.000 senaryolu bir Monte Carlo simülasyonu Python ile çalıştırılıyor, sonuçlar interaktif bir Power BI raporunda gösteriliyor.

> Veri sentetiktir, gerçek bir şirkete ait değildir.

![Nakit Riski sayfası](rapor.png)

## Sonuçlar

| Bulgu | Değer |
|---|---|
| 12 ayda nakit açığı olasılığı | %16,8 (simülasyon hatası ±0,7 puan) |
| 2 milyon TL ek nakitle olasılık | %6,5 |
| Olasılığı %5'e indiren ek nakit | 2,45 milyon TL |
| En riskli ay | Eylül 2027 (%10,6) |
| En etkili değişken | Maliyet oranı (Spearman korelasyonu -0,72) |

## Yöntem

1. 36 aylık sentetik satış, tahsilat ve gider verisi üretilir.
2. Satış trendi, mevsimsellik, tahsilat oranı ve maliyet oranı bu geçmişten tahmin edilir.
3. Sonraki 12 ay için 10.000 senaryo üretilir. Senaryolarda beklenmedik giderler ve 4 milyon TL'lik planlı yatırım da yer alır.
4. Açık olasılığı, P10/P50/P90 bantları ve gereken ek nakit DAX ile hesaplanır.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `NakitAkisi.pbix` | Power BI raporu |
| `nakit_simulasyonu.py` | Simülasyon kodu |
| `nakit_akisi_verisi.xlsx` | Simülasyon çıktısı, raporun veri kaynağı |
| `dax_olculeri.txt` | DAX formülleri ve kontrol değerleri |

## Çalıştırma

```bash
pip install numpy pandas scipy xlsxwriter
python nakit_simulasyonu.py
```

Raporu kendi bilgisayarında yenilemek için Power BI'da **Verileri dönüştür > Parametreleri düzenle** bölümünden `DosyaYolu` değerini Excel dosyasının konumuyla değiştir.

## Sınırlamalar

- Beklenmedik gider olasılığı, sabit gider artışı ve bazı belirsizlikler varsayımdır. Hepsi raporun ikinci sayfasında listelenir.
- Simülasyon hatası, varsayımların yanlış olma riskini kapsamaz.

## Araçlar

Power BI, DAX, Power Query, Python (NumPy, pandas, SciPy). Proje, Claude yardımıyla geliştirilmiştir.
