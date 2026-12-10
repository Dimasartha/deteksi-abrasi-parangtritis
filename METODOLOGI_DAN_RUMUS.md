# Metodologi, Formulasi Matematis, dan Landasan Ilmiah

Dokumen ini merangkum seluruh dasar teori, persamaan matematis, pemetaan langsung ke kode sumber, serta analisis ilmiah yang digunakan dalam penelitian **"Deteksi Perubahan Garis Pantai dan Kuantifikasi Luasan Abrasi Parangtritis Berbasis Analisis Deret Waktu Citra Satelit di Google Earth Engine"**.

---

## 1. Akuisisi Citra & Strategi Dua Jalur (*Dual-Track Pipeline*)

Untuk menjaga akurasi perbandingan multitemporal selama 30 tahun (1996–2026) sekaligus mempertahankan ketajaman visualisasi peta, proyek ini memisahkan dua jalur pengolahan di [`preprocessing.py`](preprocessing.py):

1. **Jalur Analisis Kuantitatif — Konsisten 30 Meter (`get_annual_mndwi`):**
   * Era `< 2014` (`1996, 2001, 2006, 2011`): Gabungan `LANDSAT/LT05/C02/T1_L2` dan `LANDSAT/LE07/C02/T1_L2`.
   * Era `>= 2014` (`2016, 2021, 2026`): Gabungan `LANDSAT/LC08/C02/T1_L2` dan `LANDSAT/LC09/C02/T1_L2`.
   * *Alasan metodologis:* Menstandarkan seluruh ekstraksi garis pantai dan perhitungan luas pada resolusi dasar **30 m** mencegah munculnya "perubahan semu" (*aliasing bias*) akibat pergantian ukuran piksel antar-sensor.
2. **Jalur Visualisasi RGB — Resolusi Tertinggi per Era (`get_annual_rgb`):**
   * `< 1999` (`1996`): Landsat 5 SR (30 m, *bicubic resampling*).
   * `1999–2015` (`2001, 2006, 2011`): Landsat 7 TOA *HSV Pansharpening* menggunakan band pankromatik `B8` (**15 m**).
   * `2016–2018` (`2016`): Sentinel-2 TOA Harmonized (**10 m**).
   * `>= 2019` (`2021, 2026`): Sentinel-2 SR Harmonized (**10 m**).

---

## 2. Pra-Pemrosesan Citra (*Pre-processing*)

### 2.1 Kalibrasi Radiometrik (*Surface Reflectance Scaling*)
Nilai digital (*Digital Number* / $DN$) pada koleksi Landsat Collection 2 Level-2 dikonversi ke nilai reflektansi permukaan ($\rho$) pada [`preprocessing.py`](preprocessing.py) fungsi `_scale_sr`:

$$\rho = 0,0000275 \times DN - 0,2$$

### 2.2 Penghapusan Awan & Bayangan (*Cloud Masking*)
* **Landsat Collection 2 (`_build_cloud_mask`):** Menggunakan bitmask pada band `QA_PIXEL` untuk menyingkirkan:
  * Bit 1: *Dilated Cloud*
  * Bit 2: *Cirrus* (khusus Landsat 8/9 OLI)
  * Bit 3: *Cloud*
  * Bit 4: *Cloud Shadow*
* **Sentinel-2 (`_mask_s2_qa60` & `mask_s2_sr_rgb`):** Membuang bit 10 (*opaque cloud*) dan bit 11 (*cirrus*) pada band `QA60`, ditambah penyaringan kelas `SCL` (`3`: *cloud shadow*, `8`: *cloud medium*, `9`: *cloud high*, `10`: *thin cirrus*) khusus untuk produk SR.

### 2.3 Komposit Median Tahunan
Seluruh *scene* bebas awan dalam satu tahun kalender ($1\text{ Jan} \text{ s.d. } 31\text{ Des}$) digabungkan dengan operator **median** (`col.median().clip(roi)`) untuk menekan sisa derau awan tipis, kilau matahari (*sunglint*), dan fluktuasi ombak sesaat.

### 2.4 *HSV Pansharpening* (Landsat 7)
Pada fungsi `mask_l7_pansharpen_rgb`, pita warna `B3, B2, B1` (30 m) di-*resample* secara *bicubic*, dikonversi ke ruang warna **HSV** (*Hue, Saturation, Value*), komponen *Value* digantikan dengan pita pankromatik `B8` (**15 m**), lalu dikonversi kembali ke **RGB**.

---

## 3. Ekstraksi Fitur Spektral & Segmentasi Garis Pantai

### 3.1 Transformasi Spektral MNDWI
Indeks air *Modified Normalized Difference Water Index* (**Xu, 2006**) dihitung pada [`preprocessing.py`](preprocessing.py) fungsi `_compute_mndwi`:

$$\text{MNDWI} = \frac{\rho_{\text{Green}} - \rho_{\text{SWIR1}}}{\rho_{\text{Green}} + \rho_{\text{SWIR1}}}$$

Pemetaan pita spektral per generasi sensor:
* **Landsat 5/7 (TM/ETM+):** $\rho_{\text{Green}} = \text{SR\_B2}$, $\rho_{\text{SWIR1}} = \text{SR\_B5}$
* **Landsat 8/9 (OLI/OLI-2):** $\rho_{\text{Green}} = \text{SR\_B3}$, $\rho_{\text{SWIR1}} = \text{SR\_B6}$

Air laut menyerap kuat panjang gelombang *SWIR1* sehingga menghasilkan nilai $\text{MNDWI}$ positif, sedangkan daratan dan pasir pantai memantulkan *SWIR1* secara kuat sehingga menghasilkan nilai negatif.

### 3.2 Ambang Biner (*Thresholding*) & Morfologi Matematika (*Opening*)
Diimplementasikan pada [`segmentation.py`](segmentation.py) fungsi `extract_land_mask`:

1. **Klasifikasi Air Mentah ($T = 0,05$):**
   $$W_{\text{raw}}(x, y) = \begin{cases} 1, & \text{jika } \text{MNDWI}(x, y) > 0,05 \\ 0, & \text{jika } \text{MNDWI}(x, y) \le 0,05 \end{cases}$$

2. **Operasi Morfologi *Opening*** dengan *structuring element* lingkaran $B$ beradius $r = 1$ piksel (`focalMin` diikuti `focalMax`):
   $$W_{\text{clean}} = W_{\text{raw}} \circ B = (W_{\text{raw}} \ominus B) \oplus B$$
   Operasi ini mengeliminasi bintik-bintik derau terisolasi (*noise*) di sekitar garis pantai tanpa mengubah bentuk makro garis pantai.

3. **Inversi ke Mask Daratan:**
   $$L(x, y) = 1 - W_{\text{clean}}(x, y)$$
   di mana $L(x, y) = 1$ menyatakan **Daratan** dan $L(x, y) = 0$ menyatakan **Air Laut**.

---

## 4. Deteksi Perubahan & Kuantifikasi Luas Area

Diimplementasikan pada [`change_detection.py`](change_detection.py):

### 4.1 Logika Biner Multitemporal
Membandingkan mask daratan pada tahun awal ($T_1$) dan tahun akhir ($T_2$):
* **Abrasi (Daratan tergerus menjadi laut):**
  $$\text{Abrasi}_{T_1 \rightarrow T_2}(x, y) = [L_{T_1}(x, y) = 1] \land [L_{T_2}(x, y) = 0]$$
* **Akresi (Laut tertimbun menjadi daratan):**
  $$\text{Akresi}_{T_1 \rightarrow T_2}(x, y) = [L_{T_1}(x, y) = 0] \land [L_{T_2}(x, y) = 1]$$

### 4.2 Agregasi Jejak Kumulatif (*Spatial Union*) vs. Penjumlahan Bruto
Untuk merangkum seluruh kejadian dari 6 periode 5 tahunan ($k = 1, \dots, 6$), digunakan operasi gabungan spasial (`OR`) pada `combine_cumulative`:

$$\text{Kumulatif}(x, y) = \bigvee_{k=1}^{6} M_k(x, y)$$

> [!NOTE]
> **Mengapa `JEJAK_KUMULATIF_30_THN` lebih kecil daripada penjumlahan angka per periode?**  
> Karena operator `OR` memastikan setiap lokasi piksel yang mengalami abrasi/akresi berulang pada periode berbeda **hanya dihitung satu kali luas tapak fisiknya** (*no double-counting*):
> * Penjumlahan bruto 6 periode abrasi: `65.523,11 m²` vs. Jejak kumulatif spasial: **`64.637,66 m²`** (selisih tepat `885,45 m²` = 1 piksel yang terabrasi dua kali).
> * Penjumlahan bruto 6 periode akresi: `204.225,89 m²` vs. Jejak kumulatif spasial: **`153.755,44 m²`** (area bibir pantai mengalami siklus maju–mundur–maju di lokasi yang sama).

### 4.3 Perhitungan Luas Geodesik & Perubahan Bersih
Pada `calculate_area`, luas fisik aktual setiap piksel pada elipsoid **WGS84** dihitung menggunakan `ee.Image.pixelArea()` dan dijumlahkan pada skala `30 m`:

$$\text{Luas (m}^2\text{)} = \sum_{(x, y) \in \text{ROI}} \Big( M(x, y) \times A_{\text{pixel}}(x, y) \Big), \qquad \text{Luas (ha)} = \frac{\text{Luas (m}^2\text{)}}{10.000}$$

Pada lintang Parangtritis ($\approx -8,026^\circ\text{ LS}$), luas 1 piksel grid `30 m` bernilai $\approx 885,45\text{ m}^2$.

Perubahan bersih (*Net Shoreline Change*) dihitung sebagai:

$$\text{Net Change (ha)} = \text{Luas Akresi (ha)} - \text{Luas Abrasi (ha)}$$

Nilai positif ($+$) menunjukkan **surplus daratan (akresi dominan)** dan nilai negatif ($-$) menunjukkan **defisit daratan (abrasi dominan)**.

---

## 5. Formulasi Metrik Validasi *Ground Truth*

Diimplementasikan pada [`validation.py`](validation.py) fungsi `_compute_metrics` dengan kelas positif `1` = Daratan dan kelas negatif `0` = Air Laut:

* **Overall Accuracy (OA):**
  $$\text{OA} = \frac{TP + TN}{TP + TN + FP + FN} \times 100\%$$
* **Cohen's Kappa Coefficient ($\kappa$):**
  $$\kappa = \frac{p_o - p_e}{1 - p_e}, \qquad p_o = \frac{TP + TN}{N}, \qquad p_e = \frac{(TP + FN)(TP + FP) + (TN + FP)(TN + FN)}{N^2}$$
* **Precision, Recall, F1-Score, dan IoU (Kelas Daratan):**
  $$\text{Precision} = \frac{TP}{TP + FP}, \quad \text{Recall} = \frac{TP}{TP + FN}, \quad \text{F1} = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}, \quad \text{IoU} = \frac{TP}{TP + FP + FN}$$

---

## 6. Keterbatasan Ilmiah & Posisi Terhadap Literatur

1. **Perbandingan dengan Putra et al. (2026):**  
   Studi Putra et al. (2026) (*Indonesian Journal of Oceanography*, Vol. 8 No. 2, hlm. 145–155) menggunakan metode transek 1D **DSAS** pada 79 transek ($\approx 7,8\text{ km}$ bentang pantai, periode 2004–2024) dan melaporkan 59% transek mengalami abrasi serta 41% mengalami akresi lokal. Perbedaan kecenderungan dengan hasil proyek ini disebabkan oleh:
   * **Perbedaan cakupan spasial:** ROI proyek ini memfokuskan pada segmen $\pm 2,6\text{ km}$ di sisi timur Muara Kali Opak yang menerima akumulasi sedimen pasir dari aliran Kali Opak (termasuk pasca Erupsi Merapi 2010). Uji perluasan ROI ke sisi barat ($\sim 7,5\text{ km}$ hingga Depok) mengonfirmasi munculnya abrasi aktif pada seluruh periode (`4,01–4,65 ha`).
   * **Perbedaan satuan & metode:** Analisis raster 2D berbasis luas area ($\text{m}^2$/ha) di GEE dengan komposit median tahunan vs. analisis pergeseran linear 1D (meter/tahun) pada citra tunggal terkontrol pasang-surut.
2. **Bias Pasang-Surut & Ketimpangan *Scene*:**  
   Komposit median tahunan tidak disinkronkan terhadap jam pasang-surut harian (*tidal bias*), sementara jumlah *scene* Landsat meningkat dari `20 scene` (1996) menjadi `80 scene` (2026).
3. **Efek *Mixed Pixel* pada Resolusi 30 m:**  
   Analisis error pada tahun 2026 menunjukkan 3 titik *False Negative* (`#2`, `#36`, `#49`) berada di zona pasir basah (*swash zone*) dengan nilai MNDWI `0,154–0,320`, sedangkan pada 24 titik zona transisi (`-0,25 <= MNDWI <= +0,35`) akurasi riil tercatat sebesar `87,5% (21/24)` dibanding `100% (76/76)` pada zona stabil.

---

## 7. Referensi Utama

* Xu, H. (2006). *Modification of normalised difference water index (NDWI) to enhance open water features in remotely sensed imagery*. International Journal of Remote Sensing, 27(14), 3025–3033.
* Putra, G. P., Nova, L. R., Tifana, A., Zahra, F., Fitri, A., Cahyani, M., Ayyun, J. Q., Agustin, I. M., Heliano, M. D., & Prarikeslan, W. (2026). *Analisis Perubahan Garis Pantai Parangtritis dan Pengaruh Faktor Oseanografi Menggunakan Citra Landsat*. Indonesian Journal of Oceanography, 8(2), 145–155. https://doi.org/10.14710/ijoce.v8i2.30430
* Putro, S. T., & Prasetiyowati, S. H. (2020). *Sedimentasi di Gumuk Pasir Parangtritis Berdasarkan Tutupan Lahannya*. Geomedia, 18(1), 1–11.
* Setyoningrum, D. (2023). *Analisis Perubahan Garis Pantai dengan Metode Digital Shoreline Analysis System (DSAS) Tahun 2017–2021 (Studi Kasus: Pantai Parangtritis, Kabupaten Bantul)*. JFMR, 7(2).
