# Panduan Validasi *Ground Truth* Multi-Tahun (Tim & Dosen Penguji)

Dokumen ini menjelaskan cara melakukan pengujian *Ground Truth* dan *ablation test* menggunakan [`validation.py`](validation.py) untuk **tahun pengamatan mana pun** — baik oleh anggota kelompok maupun oleh dosen penguji yang ingin memverifikasi keakuratan metode pada tahun berbeda (misalnya `2021`, `2016`, `2026`, atau tahun lainnya).

---

## 1. Konsep Uji Akurasi

Program membandingkan dua sumber data independen pada titik koordinat yang sama:
* **Prediksi Model (Yang Diuji):** Hasil segmentasi otomatis Google Earth Engine dari citra **Landsat (30 m)** menggunakan rumus `MNDWI > 0.05` + operasi morfologi **Opening (`r = 1`)**.
* ***Ground Truth* (Kunci Jawaban):** Hasil interpretasi visual manusia menggunakan citra referensi beresolusi lebih tinggi (**Sentinel-2 10 m** pada tahun yang sama dan/atau **Google Satellite < 1 m / Google Earth Pro *Historical Imagery***).

> [!IMPORTANT]
> Proses pengambilan sampel dilakukan secara ***Stratified Random Sampling*** (`50%` prediksi Daratan, `50%` prediksi Air Laut) di dalam koridor dinamis sekitar garis pantai ($\pm 210\text{ m}$), lalu urutannya diacak (**blind test**) agar penilai tidak mengetahui tebakan komputer saat melabeli titik.

---

## 2. Daftar Kelayakan Tahun Uji

Tidak semua tahun dalam deret waktu 1996–2026 memiliki citra referensi resolusi tinggi ($< 10\text{ m}$). Gunakan tabel berikut sebagai acuan sebelum memilih tahun uji:

| Tahun | Sensor Analisis (30 m) | Layer Visual di HTML Bantu | Rekomendasi Validasi | Status di Repo |
| :---: | :--- | :--- | :--- | :---: |
| **2026** | Landsat 8 + 9 | Sentinel-2 SR (10 m) & Google Satellite | **Sangat Direkomendasikan** (data paling jernih & terkini) | ✅ Selesai (`OA 97,0%`, $\kappa=0,940$) |
| **2021** | Landsat 8 | Sentinel-2 SR (10 m) | **Sangat Direkomendasikan** (akhir fase abrasi 2016–2021) | ⏳ Siap diuji (`--year 2021`) |
| **2016** | Landsat 8 | Sentinel-2 TOA (10 m) | **Direkomendasikan** (menguji ketahanan metode pada citra TOA/berkabut) | ✅ Selesai (`OA 91,0%`, $\kappa=0,820$) |
| **2011 / 2006** | Landsat 5 + 7 | Landsat 7 Pan (15 m) | **Bersyarat** — wajib verifikasi eksternal via *Google Earth Pro Historical Imagery* (bukan dari Landsat 7 sendiri) | ⏳ Opsional |
| **2001 / 1996** | Landsat 5 (+ 7) | Landsat 5 SR (30 m) / L7 Pan | **Tidak Disarankan** — belum tersedia satelit bebas resolusi $< 10\text{ m}$ (berisiko *circular validation*) | ❌ Tidak direkomendasikan |

---

## 3. Cara Mengetes *Ground Truth* untuk Tahun Lain (Step-by-Step)

Anda **tidak perlu mengedit kode apa pun** untuk menguji tahun baru. Seluruh file keluaran otomatis dipisahkan berdasarkan akhiran `_<TAHUN>` sehingga hasil tahun sebelumnya (`2016` & `2026`) tetap aman dan tidak akan tertimpa.

### Tahap 1 — Generate Titik Sampel & Peta HTML Bantu

Jalankan perintah berikut di terminal (ganti `2021` dengan tahun yang ingin diuji):

```bash
# Default: 100 titik sampel (50 Darat + 50 Laut), koridor ±210 m (7 piksel)
python3 validation.py generate --year 2021
```

**Opsi Kustomisasi Parameter (Opsional):**

```bash
# Contoh: Uji lebih ringkas dengan 60 titik (30 per kelas)
python3 validation.py generate --year 2021 --n-per-class 30

# Contoh: Uji lebih ketat dekat bibir pantai (±90 m = 3 piksel)
python3 validation.py generate --year 2021 --corridor-radius 3
```

| Argumen | Default | Fungsi |
| :--- | :---: | :--- |
| `--year` | `2026` | Tahun pengamatan yang akan diuji. |
| `--n-per-class` | `50` | Jumlah titik per kelas Darat/Laut (total sampel $= 2 \times \text{nilai ini}$). |
| `--corridor-radius` | `7` | Lebar koridor dari garis pantai dalam piksel 30 m (`7` = $\pm 210\text{ m}$). |

Setelah dijalankan, skrip otomatis membuat 2 file baru:
1. `outputs/csv/sampel_ground_truth_<TAHUN>.csv` *(kolom `ground_truth` masih kosong)*
2. `outputs/html/peta_sampel_ground_truth_<TAHUN>.html` *(layer citra tahun tersebut otomatis aktif untuk `< 2026`, lengkap dengan batas kotak ROI berwarna cyan)*

> [!WARNING]
> **Jangan menjalankan ulang `validation.py generate --year <TAHUN>`** pada tahun yang CSV-nya sudah selesai diisi manual (seperti `2016` dan `2026`), karena perintah `generate` akan menimpa file CSV sampel tahun tersebut menjadi kosong kembali!

---

### Tahap 2 — Pengisian Label Manual (Oleh Tim / Penguji)

#### A. Membuka Peta & Memastikan Layer Tahun Benar
1. Buka `outputs/html/peta_sampel_ground_truth_<TAHUN>.html` di browser.
2. **Untuk tahun selain 2026 (misal 2016 atau 2021):** Pastikan Anda melihat layer citra tahun terkait (contoh: **`Sentinel-2 TOA (10 m) (2016)`** atau **`Sentinel-2 SR (10 m) (2021)`**) yang otomatis aktif di panel kanan atas — **jangan mengacu pada basemap *Google Satellite*** karena basemap tersebut menampilkan kondisi terkini, bukan kondisi tahun historis.
3. **Untuk tahun 2026:** Anda bisa menggunakan *Google Satellite (< 1 m)* dan/atau mencentang *Sentinel-2 SR (10 m) (2026)*.

#### B. Pembagian Tugas Tim (Untuk 3 Orang, 100 Titik)

| Anggota | Rentang Titik | Jumlah |
| :--- | :---: | :---: |
| **Anggota 1** | `#1` s.d. `#34` | 34 titik |
| **Anggota 2** | `#35` s.d. `#67` | 33 titik |
| **Anggota 3** | `#68` s.d. `#100` | 33 titik |

*Jika menemukan titik yang meragukan tepat di zona basah/ombak, beri keterangan di kolom `catatan` (misal: `ragu - batas ombak`), lalu putuskan bersama dengan **majority voting (2 dari 3 orang)**.*

#### C. Aturan Pelabelan *(Wajib Seragam)*
Zoom hingga dekat pada setiap **lingkaran kuning bernomor (`#1`–`#100`)**, lihat kondisi tepat di **pusat lingkaran**, lalu isi kolom `ground_truth`:
* **`1` (Daratan):** Pasir pantai (kering maupun pasir basah yang tidak tergenang badan air), vegetasi/semak/cemara, jalan, atau bangunan darat.
* **`0` (Air Laut):** Permukaan air laut lepas **dan buih/pecahan ombak putih (*surf zone*)** yang masih berada di area laut.

#### D. Trik Wajib Jika Menggunakan Google Sheets (Mencegah Koordinat Rusak!)

> [!CAUTION]
> Google Sheets dengan setelan Lokal **Indonesia** (`Rp`) menganggap titik (`.`) sebagai pemisah ribuan sehingga koordinat `-8.024336` akan rusak berubah menjadi `-8024336`!

Ikuti urutan aman ini saat mengimpor CSV ke Google Sheets:
1. Buka Google Sheets $\rightarrow$ klik **File $\rightarrow$ Setelan (*Settings*)**.
2. Ubah **Lokal (*Locale*)** menjadi **Amerika Serikat (*United States*)** $\rightarrow$ klik **Simpan setelan** (ikon mata uang di toolbar berubah menjadi `$`).
3. Klik **File $\rightarrow$ Impor (*Import*)** $\rightarrow$ unggah `sampel_ground_truth_<TAHUN>.csv`.
4. Pada opsi impor, pilih pemisah **Koma** dan set **"Ubah teks menjadi angka, tanggal, dan formula" = Tidak (*No*)**.
5. Setelah semua baris terisi, **pastikan tab tahun yang tepat sedang aktif**, lalu unduh via **File $\rightarrow$ Download $\rightarrow$ Nilai yang dipisahkan koma (`.csv`)** dan simpan menimpa `outputs/csv/sampel_ground_truth_<TAHUN>.csv`.

---

### Tahap 3 — Menjalankan Evaluasi Otomatis & *Ablation Test*

Setelah CSV terisi lengkap (`0` atau `1`), jalankan:

```bash
python3 validation.py evaluate --year 2021
```

Perintah `evaluate` **hanya membaca** CSV sampel Anda (aman, tidak pernah menimpa isian manual) dan otomatis menguji **5 skenario pembanding sekaligus**:
1. `T=0.05 | Tanpa Opening` *(baseline tanpa morfologi)*
2. `T=0.05 | Opening r=1 (Utama)` *(konfigurasi proyek saat ini)*
3. `T=0.05 | Opening r=2` *(uji radius morfologi lebih besar)*
4. `T=0.00 | Opening r=1` *(uji ambang teoritis Xu, 2006)*
5. `T=0.10 | Opening r=1` *(uji ambang lebih ketat)*

**3 File Output yang Dihasilkan:**
1. `outputs/csv/hasil_uji_akurasi_<TAHUN>.csv` — Tabel ringkasan `OA (%)`, `Kappa`, `Precision`, `Recall`, `F1-Score`, `IoU`, dan `TP/TN/FP/FN` untuk kelima skenario.
2. `outputs/csv/detail_prediksi_titik_<TAHUN>.csv` — Rincian prediksi setiap titik untuk menelusuri titik yang meleset (*error analysis*).
3. `outputs/png/confusion_matrix_dan_perbandingan_<TAHUN>.png` — Gambar 300 DPI siap pakai untuk laporan/paper.

---

## 4. Rekap Hasil Validasi yang Sudah Tersedia di Repositori

| Tahun | File Sampel | File Hasil Metrik | OA Utama | Kappa Utama | Skenario Terbaik |
| :---: | :--- | :--- | :---: | :---: | :--- |
| **2016** | `outputs/csv/sampel_ground_truth_2016.csv` | `outputs/csv/hasil_uji_akurasi_2016.csv` | `91,00%` | `0,820` | `T=0.00 \| Opening r=1` (`92,00%`, $\kappa=0,840$) |
| **2026** | `outputs/csv/sampel_ground_truth_2026.csv` | `outputs/csv/hasil_uji_akurasi_2026.csv` | `97,00%` | `0,940` | Seluruh 5 skenario identik (`97,00%`, $\kappa=0,940$) |

Untuk mengecek ulang hasil evaluasi yang sudah ada kapan saja tanpa mengulang pelabelan:

```bash
python3 validation.py evaluate --year 2016
python3 validation.py evaluate --year 2026
```
