# Panduan Kustomisasi, Eksplorasi GIS, dan Kolaborasi Tim

Dokumen ini berisi panduan praktis untuk rekan kelompok maupun dosen penguji yang ingin **menginstal proyek di perangkat baru**, **mengubah parameter atau memperluas ROI**, **membuka hasil raster di QGIS/ArcGIS**, **berkolaborasi lewat Git**, serta mengatasi kendala teknis (*troubleshooting*).

---

## 1. Setup Proyek di Laptop Baru (macOS / Windows)

### A. Clone Repositori
```bash
git clone https://github.com/Dimasartha/deteksi-abrasi-parangtritis.git
cd deteksi-abrasi-parangtritis
```

### B. Buat Virtual Environment *(Disarankan)* & Instal Paket
```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# Instal seluruh dependensi
pip install -r requirements.txt
pip install folium branca matplotlib numpy pillow
```

### C. Autentikasi Google Earth Engine
```bash
earthengine authenticate
```
Ikuti tautan login Google di browser, izinkan akses Earth Engine, dan pastikan proyek *Google Cloud* yang terhubung sudah mengaktifkan *Earth Engine API*.

---

## 2. Panduan Mengubah Parameter Analisis & Memperluas Area ROI

Seluruh parameter pusat berada di [`config.py`](config.py). Sebelum melakukan eksperimen besar seperti memperluas ROI, **buatlah branch Git baru terlebih dahulu** agar versi `main` yang sudah tervalidasi tetap aman!

### A. Cara Memperluas atau Menggeser Area ROI
1. **Ubah koordinat poligon di [`config.py`](config.py) (baris 10–16):**
   Format koordinat Earth Engine adalah **`[Longitude, Latitude]`** (kebalikan dari Google Maps yang memakai `Latitude, Longitude`):
   ```python
   roi_coords = [
       [lon_barat, lat_utara],
       [lon_timur, lat_utara],
       [lon_timur, lat_selatan],
       [lon_barat, lat_selatan],
       [lon_barat, lat_utara]   # titik penutup (sama dengan titik pertama)
   ]
   ```
   Variabel `roi` dan `roi_bounds` di baris 17–20 otomatis menyesuaikan.
2. **Sesuaikan posisi kamera peta HTML:**
   * Di [`main.py`](main.py) baris 28: sesuaikan `center=(lat_tengah, lon_tengah), zoom=14` *(turunkan `zoom` menjadi `13` atau `14` jika bentang ROI diperluas hingga 5–8 km)*.
   * Di [`validation.py`](validation.py) baris 52: sesuaikan `location=[lat_tengah, lon_tengah], zoom_start=14`.
3. **Jalankan ulang pipeline utama:**
   ```bash
   python3 main.py
   ```
   Seluruh file di `outputs/csv/`, `outputs/html/`, `outputs/geotiff/`, dan `outputs/png/` akan diperbarui otomatis sesuai ROI baru.

> [!WARNING]
> **Hal Wajib Diperhatikan Saat Memperluas ROI Parangtritis:**
> 1. **Perluasan ke Barat (`< 110.3230° BT`):** Akan memasukkan **Muara Sungai Kali Opak** dan pantai Parangkusumo–Depok. Pergeseran lidah pasir muara sungai sangat ekstrem sehingga perlu dijelaskan secara eksplisit pada pembahasan laporan.
> 2. **Perluasan ke Timur (`> 110.3450° BT`):** Berbatasan langsung dengan perbukitan/tebing karang Parangendog yang berpotensi menimbulkan bayangan tebing.
> 3. **Batas Kuota Ekspor RGB (`scale=10`):** Fungsi `geemap.ee_export_image` memiliki batas ukuran unduh per permintaan (~32 MB). Bentang **5–8 km × 1,5–2 km** masih aman pada `rgb_export_scale = 10`; jika jauh lebih luas, naikkan `rgb_export_scale` di `config.py` ke `15` atau `20`.
> 4. **Dampak terhadap *Ground Truth*:** Titik sampel `2016` & `2026` yang lama hanya mencakup ROI lama (`2,6 km`). Jika ROI diperluas, jalankan ulang `validation.py generate --year <TAHUN>` agar sampel tersebar merata ke seluruh wilayah baru (atau tambahkan titik khusus di wilayah perluasan).

### B. Mengubah Rentang Tahun, Ambang MNDWI, atau Radius Morfologi
Di [`config.py`](config.py):
* `year_list = [1996, 2001, 2006, 2011, 2016, 2021, 2026]` — dapat ditambah atau diubah (misal interval 2 tahunan atau rentang 2004–2024 agar sejajar dengan literatur pembanding).
* `mndwi_threshold = 0.05` — dapat disesuaikan (misal `0.00` sesuai hasil uji sensitivitas 2016).
* `morph_radius = 1` — radius piksel untuk operasi morfologi *Opening*.

---

## 3. Cara Membuka Output untuk Laporan, Presentasi, & GIS

| Jenis Output | Lokasi File | Cara Menggunakan |
| :--- | :--- | :--- |
| **Peta Web Interaktif** | `outputs/html/peta_dinamika_parangtritis_1996_2026.html` | Klik ganda untuk membuka di Chrome/Safari/Edge. Gunakan panel kanan atas untuk mencentang/menyembunyikan citra tiap tahun, daratan tahunan, dan abrasi/akresi per periode 5 tahunan. |
| **Data Raster GIS (GeoTIFF)** | `outputs/geotiff/*.tif` | Tarik (*drag & drop*) ke **QGIS** atau **ArcGIS** untuk membuat peta *layout* formal lengkap dengan arah utara, *grid* koordinat, dan skala bar. Layer `abrasi_kumulatif_1996_2026.tif` & `akresi_kumulatif_1996_2026.tif` bernilai biner (`0` / `1`). |
| **Tabel Statistik (CSV)** | `outputs/csv/*.csv` | Buka dengan Excel / Google Sheets (pastikan setelan Lokal **United States** saat mengimpor ke Google Sheets agar titik desimal tidak berubah). |
| **Grafik & Kolase 300 DPI** | `outputs/png/*.png` | Siap ditempel langsung ke dokumen Word, LaTeX/Overleaf, atau slide presentasi tanpa pecah. |

---

## 4. Alur Kerja Git & Kolaborasi Tim

Agar versi stabil di `main` tidak terganggu saat anggota tim menguji ide baru (misalnya uji *Ground Truth* tahun `2021` atau eksperimen perluasan ROI), gunakan alur branch berikut:

```bash
# 1. Pastikan selalu mulai dari branch main terbaru
git switch main
git pull origin main

# 2. Buat branch baru sesuai tugas
git checkout -b feat/nama-eksperimen

# 3. Setelah selesai mengedit/menjalankan skrip, cek status lalu commit & push
git status
git add .
git commit -m "feat: deskripsi singkat perubahan"
git push -u origin feat/nama-eksperimen
```

Jika hasil eksperimen di branch tersebut sudah disepakati bersama tim, gabungkan kembali ke `main`:

```bash
git switch main
git pull origin main
git merge feat/nama-eksperimen
git push origin main
```

---

## 5. *Troubleshooting* Masalah Umum

| Kendala | Penyebab | Solusi |
| :--- | :--- | :--- |
| `zsh: command not found: python` (macOS) | macOS modern hanya menyediakan perintah `python3`. | Gunakan `python3 main.py` dan `python3 validation.py ...`. |
| `ModuleNotFoundError: No module named 'folium'` / `'traitlets'` | Paket visualisasi belum lengkap di *environment* aktif. | Jalankan `pip3 install -r requirements.txt folium branca matplotlib numpy pillow`. |
| `EEException: Please authorize access to your Earth Engine account` | Token autentikasi GEE belum ada atau kedaluwarsa. | Jalankan `earthengine authenticate` di terminal lalu login ulang. |
| Koordinat di Google Sheets berubah jadi `-8024336` | Setelan Lokal Google Sheets memakai **Indonesia** (titik dianggap ribuan). | Ubah **File $\rightarrow$ Setelan $\rightarrow$ Lokal: Amerika Serikat**, lalu impor ulang CSV dengan opsi **"Ubah teks menjadi angka" = Tidak**. |
| Peta HTML terbuka tetapi layer Earth Engine tidak muncul / kosong | Token *tile URL* Google Earth Engine di dalam file HTML bersifat sementara (umumnya aktif beberapa jam hingga hari setelah dibuat) atau tidak ada koneksi internet. | Jalankan ulang `python3 main.py` (atau `python3 validation.py generate --year <TAHUN>`) untuk memperbarui tautan *tile* GEE terbaru. |
