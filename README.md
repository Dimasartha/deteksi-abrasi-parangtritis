# Deteksi Perubahan Garis Pantai dan Kuantifikasi Luasan Abrasi Parangtritis Berbasis Analisis Deret Waktu Citra Satelit di Google Earth Engine

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Google Earth Engine](https://img.shields.io/badge/Google%20Earth%20Engine-Cloud%20Computing-4285F4?logo=googleearth&logoColor=white)
![Sensors](https://img.shields.io/badge/Sensors-Landsat%205%2F7%2F8%2F9%20%26%20Sentinel--2-2E7D32)
![Period](https://img.shields.io/badge/Time%20Series-1996--2026%20(30%20Tahun)-E53935)
![Validation](https://img.shields.io/badge/Ground%20Truth%20OA-94.67%25%20(N%3D300)-00897B)

Sistem pengolahan citra digital (*Digital Image Processing*) berbasis **Google Earth Engine (GEE)** untuk mengekstraksi dinamika garis pantai, mendeteksi kejadian **abrasi** dan **akresi**, serta mengkuantifikasi perubahan luas daratan di kawasan pesisir **Pantai Parangtritis, Kabupaten Bantul, D.I. Yogyakarta** selama rentang **30 tahun (1996–2026)** dengan interval pengamatan 5 tahunan.

Proyek ini dikembangkan untuk mata kuliah **Pengolahan Citra Digital (PCD)** menggunakan pendekatan segmentasi klasik transparan (*white-box*): pra-pemrosesan multi-sensor, indeks air **MNDWI**, operasi morfologi matematika **Opening**, deteksi perubahan biner multitemporal, pengukuran luas geodesik **WGS84**, serta validasi empiris ***Ground Truth*** lintas tiga titik waktu (`2016`, `2021`, & `2026`; $N = 300$).

---

## Ringkasan Wilayah Studi & Parameter

| Parameter | Nilai / Spesifikasi |
| :--- | :--- |
| **Lokasi Kajian** | Pantai Parangtritis, Kec. Kretek, Kab. Bantul, D.I. Yogyakarta |
| **Koordinat ROI** | `110.3230° BT – 110.3450° BT` dan `8.0210° LS – 8.0310° LS` |
| **Dimensi Area** | Kotak $\pm 2,43\text{ km} \times 1,11\text{ km}$ ($\approx 2,68\text{ km}^2$), bentang pantai $\pm 2.600\text{ m}$ *(tanpa Muara Kali Opak)* |
| **Titik Waktu (7 Era)** | `1996`, `2001`, `2006`, `2011`, `2016`, `2021`, `2026` *(6 interval 5 tahunan)* |
| **Jalur Analisis (MNDWI)** | Landsat 5/7 (`< 2014`) & Landsat 8/9 (`>= 2014`) — **konsisten 30 m** untuk mencegah bias resolusi |
| **Jalur Visualisasi (RGB)** | Landsat 5 SR (30 m, *bicubic*), Landsat 7 *HSV Pansharpened* (15 m), Sentinel-2 TOA/SR (10 m) |
| **Segmentasi & Morfologi** | `MNDWI > 0.05` + Morfologi **Opening** (*Erosi* $\rightarrow$ *Dilasi*, kernel lingkaran `r = 1`) |

---

## Arsitektur & Alur Pemrosesan (*Pipeline*)

```mermaid
flowchart LR
    A["Citra Satelit GEE (Landsat 5/7/8/9 & Sentinel-2)"] --> B["Pre-processing (QA Cloud Masking, SR Scaling, Median & Pansharpening)"]
    B --> C1["Jalur Analisis 30 m (Transformasi MNDWI)"]
    B --> C2["Jalur Visual 10-15 m (True Color RGB)"]
    C1 --> D["Segmentasi Biner (MNDWI > 0.05 + Opening r=1)"]
    D --> E["Deteksi Perubahan (Abrasi, Akresi & Spatial Union)"]
    E --> F["Kuantifikasi Geodesik (pixelArea -> m2 & Hektar)"]
    D --> G["Validasi Ground Truth (N=300 Titik: 2016, 2021, & 2026)"]
    C2 --> H["Visualisasi & Ekspor (HTML Folium, GeoTIFF, PNG, CSV)"]
    F --> H
    G --> H
```

---

## Highlight Hasil Utama

### 1. Perkembangan Visual Citra Satelit (1996–2026)

![Perkembangan Citra Satelit Pantai Parangtritis 1996-2026](outputs/png/perbandingan_citra_1996_2026.png)

### 2. Rekapitulasi Kuantitatif Dinamika Garis Pantai

Data lengkap tersimpan di [`outputs/csv/rekapitulasi_dinamika_pantai.csv`](outputs/csv/rekapitulasi_dinamika_pantai.csv):

| Kategori / Periode | Luas Abrasi ($\text{m}^2$) | Luas Abrasi (ha) | Luas Akresi ($\text{m}^2$) | Luas Akresi (ha) | Perubahan Bersih (ha) | Status Dominan |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `1996–2001` | 885,45 | 0,09 | 45.300,19 | 4,53 | `+4,44` | Akresi |
| `2001–2006` | 25.677,92 | **2,57** | 9.955,25 | 1,00 | **`-1,57`** | **Abrasi** |
| `2006–2011` | 0,00 | 0,00 | 74.377,63 | **7,44** | `+7,44` | Akresi |
| `2011–2016` | 7.083,54 | 0,71 | 19.479,89 | 1,95 | `+1,24` | Akresi |
| `2016–2021` | 31.876,20 | **3,19** | 14.160,16 | 1,42 | **`-1,77`** | **Abrasi** |
| `2021–2026` | 0,00 | 0,00 | 40.952,77 | 4,10 | `+4,10` | Akresi |
| **`JEJAK_KUMULATIF_30_THN`** *(Spatial Union)* | **64.637,66** | **6,46** | **153.755,44** | **15,38** | **`+8,91`** | **Akresi** |
| **`LANGSUNG_1996_VS_2026`** *(Endpoint)* | 0,00 | 0,00 | 138.702,80 | 13,87 | `+13,87` | Akresi |

![Grafik Tren Fluktuasi Abrasi dan Akresi](outputs/png/grafik_tren_abrasi_akresi.png)

> [!NOTE]
> **Interpretasi Singkat:** Pada segmen wisata Parangtritis sepanjang $\pm 2,6\text{ km}$ ini, dinamika garis pantai bersifat **siklis**. Terdeteksi dua fase abrasi kritis (**2001–2006** sebesar `2,57 ha` dan **2016–2021** sebesar `3,19 ha`, dengan tapak kumulatif `6,46 ha`), yang diselingi fase akresi kuat—terutama pada **2006–2011 (`+7,44 ha`)** seiring melimpahnya suplai sedimen pasir vulkanik pasca Erupsi Merapi 2010 melalui Sungai Opak.

### 3. Hasil Validasi *Ground Truth* ($N = 300$ Titik, Tahun `2016`, `2021`, & `2026`)

Evaluasi dilakukan dengan *Stratified Random Sampling* (`100` titik/tahun pada koridor $\pm 210\text{ m}$ sekitar garis pantai) secara *blind* terhadap citra referensi independen **Sentinel-2 (10 m)** pada tahun pengamatan yang sama:

| Tahun Uji | Skenario Utama (`T=0.05 \| Opening r=1`) | Overall Accuracy (OA) | Cohen's Kappa ($\kappa$) | Precision | Recall | F1-Score | IoU | TP / TN / FP / FN |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2016** ($N=100$) | Landsat 8 (30 m) vs Sentinel-2 TOA (10 m) | **91,00%** | **0,820** | 0,880 | 0,936 | 0,907 | 0,830 | 44 / 47 / 6 / 3 |
| **2021** ($N=100$) | Landsat 8 (30 m) vs Sentinel-2 SR (10 m) | **96,00%** | **0,920** | 1,000 | 0,926 | 0,962 | 0,926 | 50 / 46 / 0 / 4 |
| **2026** ($N=100$) | Landsat 8+9 (30 m) vs Sentinel-2 SR (10 m) | **97,00%** | **0,940** | 1,000 | 0,943 | 0,971 | 0,943 | 50 / 47 / 0 / 3 |
| **Gabungan** ($N=300$) | **Lintas 10 Tahun (3 Titik Waktu)** | **94,67%** | **0,893** | **0,960** | **0,935** | **0,947** | **0,900** | **144 / 140 / 6 / 10** |

* **Bukti Efektivitas Morfologi *Opening*:** Secara kumulatif ($N = 300$), penambahan *Opening* (`r=1`) meningkatkan akurasi dari `94,33%` ($\kappa = 0,887$, `IoU = 0,894`) menjadi **`94,67%`** ($\kappa = 0,893$, `IoU = 0,900`), dengan perbaikan paling nyata pada tahun `2016` (`90,00%` $\rightarrow$ `91,00%`).
* **Justifikasi Empiris Ambang `T = 0,05` (*Trade-off* Lintas Tahun):** Ambang `0,10` mencapai `98,00%` di `2021` tetapi turun menjadi `89,00%` ($\kappa = 0,781$) di `2016`; ambang `0,00` mencapai `92,00%` di `2016` namun `95,00%` di `2021`. Ambang **`0,05`** terbukti sebagai kompromi paling stabil lintas tahun (`91%`, `96%`, `97%`; selalu $\kappa \ge 0,820$).

| Validasi Tahun 2016 (`OA = 91.0%`) | Validasi Tahun 2021 (`OA = 96.0%`) |
| :---: | :---: |
| ![Confusion Matrix 2016](outputs/png/confusion_matrix_dan_perbandingan_2016.png) | ![Confusion Matrix 2021](outputs/png/confusion_matrix_dan_perbandingan_2021.png) |

**Validasi Tahun 2026 (`OA = 97.0%`):**

![Confusion Matrix 2026](outputs/png/confusion_matrix_dan_perbandingan_2026.png)

---

## Struktur Proyek

```text
deteksi-abrasi-parangtritis/
├── config.py                                  # Inisialisasi GEE, koordinat ROI, tahun uji, threshold, palet warna
├── preprocessing.py                           # Cloud masking (QA/SCL), kalibrasi SR, MNDWI, & pansharpening RGB
├── segmentation.py                            # Thresholding MNDWI & operasi morfologi Opening (focalMin -> focalMax)
├── change_detection.py                        # Deteksi abrasi/akresi biner, Spatial Union (OR), & hitung luas (pixelArea)
├── visualization.py                           # Peta interaktif Folium HTML, ekspor PNG 300 DPI, & grafik tren 2 panel
├── main.py                                    # Pipeline utama: komputasi 1996-2026, CSV, HTML, GeoTIFF, & PNG
├── validation.py                              # CLI validasi Ground Truth multi-tahun (generate & evaluate + ablation test)
├── requirements.txt                           # Daftar dependensi Python inti
├── README.md                                  # Dokumentasi utama proyek (file ini)
├── PANDUAN_GROUND_TRUTH.md                    # Panduan uji Ground Truth multi-tahun untuk tim & dosen penguji
├── METODOLOGI_DAN_RUMUS.md                    # Penjabaran matematis lengkap, referensi baris kode, & diskusi literatur
├── PANDUAN_KUSTOMISASI_DAN_KOLABORASI.md      # Panduan setup, perluasan ROI, QGIS, alur Git, & troubleshooting
└── outputs/
    ├── csv/                                   # Tabel rekapitulasi luas, sampel Ground Truth, & hasil uji akurasi
    ├── geotiff/                               # Raster GIS-ready (abrasi/akresi 30 m & RGB 10 m)
    ├── html/                                  # Peta web interaktif dinamika pantai & peta titik sampel Ground Truth
    └── png/                                   # Citra RGB tahunan, kolase 1996-2026, grafik tren, & confusion matrix
```

---

## Instalasi & Menjalankan Program (*Quick Start*)

### 1. Prasyarat & Instalasi Dependensi

Pastikan **Python 3.10+** sudah terpasang, lalu instal pustaka yang diperlukan:

```bash
pip3 install -r requirements.txt
pip3 install folium branca matplotlib numpy pillow
```

### 2. Autentikasi Google Earth Engine (Sekali Saja per Perangkat)

Pastikan akun Google Anda sudah terdaftar di [Google Earth Engine](https://earthengine.google.com/) (gratis untuk akademik/non-komersial):

```bash
earthengine authenticate
```

> [!TIP]
> Jika diminta memilih *Cloud Project*, pilih project GEE yang telah aktif pada akun Anda, atau jalankan `earthengine set_project <PROJECT_ID>`.

### 3. Menjalankan Pipeline Utama (Ekstraksi 1996–2026 & Ekspor Output)

```bash
python3 main.py
```

Perintah ini akan menghasilkan seluruh output ke folder `outputs/`:
* Peta interaktif: `outputs/html/peta_dinamika_parangtritis_1996_2026.html`
* Tabel luas: `outputs/csv/rekapitulasi_dinamika_pantai.csv`
* Grafik tren: `outputs/png/grafik_tren_abrasi_akresi.png`
* Kolase & citra RGB: `outputs/png/perbandingan_citra_1996_2026.png` dan `outputs/png/satelit_rgb_<TAHUN>.png`
* Raster GeoTIFF (GIS): `outputs/geotiff/*.tif`

### 4. Menjalankan Validasi *Ground Truth* (Untuk Tahun Mana Pun)

```bash
# 1. Membuat 100 titik sampel acak (blind) & peta HTML bantu (contoh: tahun 2021)
python3 validation.py generate --year 2021

# 2. Isi kolom 'ground_truth' (1 = Daratan, 0 = Air Laut) pada outputs/csv/sampel_ground_truth_2021.csv

# 3. Evaluasi otomatis (Confusion Matrix, OA, Kappa, Precision, Recall, F1, IoU + 5 skenario)
python3 validation.py evaluate --year 2021
```

---

## Dokumentasi Lengkap Lainnya

Untuk panduan lebih rinci bagi **rekan kelompok** maupun **dosen penguji**, silakan baca dokumen pendamping berikut:

| Dokumen | Kegunaan |
| :--- | :--- |
| **[PANDUAN_GROUND_TRUTH.md](PANDUAN_GROUND_TRUTH.md)** | Panduan langkah demi langkah untuk mengetes *Ground Truth* pada tahun lain (`--year`, `--n-per-class`, `--corridor-radius`), aturan pelabelan tim, trik aman Google Sheets, dan tabel kelayakan tahun uji. |
| **[METODOLOGI_DAN_RUMUS.md](METODOLOGI_DAN_RUMUS.md)** | Rincian seluruh rumus matematis (*SR scaling*, MNDWI, *Opening*, Boolean change, *Spatial Union* vs penjumlahan bruto, `pixelArea()`, metrik akurasi), pemetaan ke baris kode, serta keterbatasan ilmiah & perbandingan literatur. |
| **[PANDUAN_KUSTOMISASI_DAN_KOLABORASI.md](PANDUAN_KUSTOMISASI_DAN_KOLABORASI.md)** | Panduan teknis untuk mengubah/memperluas area **ROI**, mengganti tahun/threshold, membuka GeoTIFF di QGIS, alur kolaborasi Git/GitHub tim, dan *troubleshooting* error umum. |

---

## Catatan Keterbatasan & Pengembangan Lanjut

1. **Cakupan Spasial ROI:** Hasil luasan pada versi ini merepresentasikan segmen pantai wisata inti Parangtritis sepanjang $\pm 2,6\text{ km}$ (di sebelah timur Muara Kali Opak). Pengujian diagnostik perluasan ROI ke sisi barat hingga Muara Opak–Depok (`110.280°–110.348° BT`, $\sim 7,5\text{ km}$) menunjukkan bahwa seluruh abrasi langsung 1996–2026 (`4,65 ha`) di wilayah tersebut berasal dari pergeseran alur Sungai Kali Opak (`2,88 ha`) dan tambak/badan air darat terisolasi (`1,77 ha`), sehingga ROI sengaja dipertahankan pada segmen pantai murni $\pm 2,6\text{ km}$ agar bebas kontaminasi perairan darat.
2. **Efek Pasang-Surut (*Tidal Bias*) & Jumlah *Scene*:** Komposit median tahunan mereduksi gangguan awan tetapi tidak disinkronkan terhadap jam pasang-surut harian, serta memiliki variasi jumlah *scene* lintas era (`20 scene` di 1996 hingga `80 scene` di 2026).
3. **Resolusi Spasial 30 m:** Perubahan garis pantai mikro di bawah ukuran 1 piksel Landsat ($< 15\text{–}30\text{ m}$) atau pada zona pasir basah (*mixed pixel*) dapat terklasifikasi berbeda dibandingkan citra resolusi sangat tinggi.
