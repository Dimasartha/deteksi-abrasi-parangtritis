# Panduan Pelabelan *Ground Truth* (Tugas Besar / Paper)

Dokumen ini dibuat sebagai panduan bersama bagi tim (**3 orang**) untuk melakukan validasi *Ground Truth* tahun **2026** pada proyek **Deteksi Perubahan Garis Pantai dan Kuantifikasi Luasan Abrasi Pantai Parangtritis**.

---

## 1. Tujuan & Konsep Singkat

Pada tahap **Tugas Besar (penulisan paper)**, kita wajib membuktikan secara ilmiah seberapa akurat metode segmentasi citra kita (**MNDWI + Morfologi *Opening***).

* **Jawaban yang Diuji (Prediksi Sistem):** Hasil segmentasi otomatis Google Earth Engine (resolusi 30 m) dari rumus `MNDWI > 0.05` + *Opening*.
* **Kunci Jawaban (*Ground Truth*):** Pengamatan visual langsung oleh mata manusia menggunakan foto satelit resolusi sangat tinggi (**Google Satellite < 1 m** & **Sentinel-2 SR 10 m tahun 2026**).

> **Kenapa harus dicek manual oleh manusia?**  
> Agar uji akurasi benar-benar objektif (*valid*) dan tidak membandingkan tebakan komputer dengan tebakan komputer lainnya.

---

## 2. Pengaturan Sampel

* **Tahun Uji:** `2026` (kondisi terkini, paling akurat terhadap citra referensi resolusi tinggi).
* **Jumlah Sampel:** `100 titik` hasil *Stratified Random Sampling* (`50` prediksi daratan + `50` prediksi laut) yang urutannya sudah **diacak (*blind test*)**.
* **Cakupan Lokasi:** Di dalam batas kotak ROI Pantai Parangtritis (`110.3230°–110.3450° BT`, `-8.0210°–-8.0310° LS`), difokuskan pada koridor pesisir **$\pm 210\text{ meter}$** di sekitar garis pantai agar benar-benar menguji area transisi darat–ombak–laut.

---

## 3. Pembagian Tugas Tim (3 Orang)

Agar cepat (~10 menit per orang) dan merata, 100 titik dibagi menjadi 3 bagian:

| Anggota | Rentang Titik | Jumlah |
| :--- | :---: | :---: |
| **Anggota 1** | `#1` s.d. `#34` | 34 titik |
| **Anggota 2** | `#35` s.d. `#67` | 33 titik |
| **Anggota 3** | `#68` s.d. `#100` | 33 titik |

> **Mekanisme Titik Ragu-Ragu (*Majority Voting*):**  
> Jika menemukan titik yang posisinya tepat di perbatasan pasir basah dan buih ombak sehingga sulit dipastikan, tuliskan keterangan singkat di kolom `catatan` (misal: `ragu - batas ombak`), lalu diskusikan dan putuskan bersama (**voting 2 dari 3 orang**).

---

## 4. Langkah-Langkah Pengerjaan

### Langkah 1: Buka Peta & Tabel Sampel
1. **Peta Interaktif:** Buka file `outputs/html/peta_sampel_ground_truth_2026.html` di browser (Chrome/Safari/Edge).
   * Peta akan langsung menampilkan foto **Google Satellite** dan batas kotak ROI (garis putus-putus warna *cyan*).
   * Anda bisa mencentang layer **`Sentinel-2 SR 2026 (10 m)`** di panel kontrol kanan atas untuk membandingkan kondisi spesifik tahun 2026.
2. **Tabel Pengisian:** Buka file `outputs/csv/sampel_ground_truth_2026.csv`.
   * *Saran kolaborasi:* Impor file CSV tersebut ke **Google Sheets** lalu bagikan ke semua anggota tim agar bisa diisi bersamaan tanpa bentrok file. Setelah selesai, unduh kembali sebagai **Comma Separated Values (`.csv`)** untuk menggantikan file CSV lokal.

### Langkah 2: Aturan Pelabelan *(WAJIB SERAGAM)*
Zoom peta hingga dekat pada masing-masing **lingkaran kuning bernomor (`#1` s.d. `#100`)**, lihat kondisi tepat di **titik tengah lingkaran** tersebut, lalu isi kolom **`ground_truth`** dengan angka:

* **`1` (Daratan):**  
  Jika titik berada di atas **pasir pantai** (kering maupun pasir basah di darat yang tidak tertutup badan air), **vegetasi/semak/cemara**, **jalan**, atau **bangunan**.
* **`0` (Air Laut):**  
  Jika titik berada di atas **permukaan air laut** maupun di atas **buih/pecahan ombak putih (*surf zone*)** yang masih merupakan area laut.

### Langkah 3: Hal yang Harus Dihindari
* ❌ **Jangan** mengubah isi kolom `id_titik`, `tahun`, `lat`, atau `lon`.
* ❌ **Jangan** mengubah urutan baris atau menghapus header.
* ❌ **Jangan** menyimpan file dalam format `.xlsx` atau memakai pemisah titik koma (`;`). Pastikan tetap berformat `.csv` standar (pemisah koma `,`).

---

## 5. Menjalankan Perhitungan Akurasi Otomatis

Setelah semua 100 baris di `outputs/csv/sampel_ground_truth_2026.csv` terisi `0` atau `1` dan disimpan, jalankan perintah ini di terminal:

```bash
python3 validation.py evaluate
```

Skrip akan otomatis membandingkan jawaban tim terhadap **5 skenario uji** (termasuk perbandingan **tanpa *Opening*** vs **dengan *Opening* `r=1, r=2`** dan variasi *threshold* `0.00`, `0.05`, `0.10`), lalu menghasilkan bahan siap pakai untuk **Paper**:

1. **`outputs/csv/hasil_uji_akurasi_2026.csv`**  
   Tabel nilai *Overall Accuracy (OA)*, *Kappa Coefficient*, *Precision*, *Recall*, *F1-Score*, *IoU*, serta rincian *TP/TN/FP/FN* tiap skenario.
2. **`outputs/csv/detail_prediksi_titik_2026.csv`**  
   Rincian prediksi per titik untuk melihat titik mana saja yang meleset (*error analysis*).
3. **`outputs/png/confusion_matrix_dan_perbandingan_2026.png`**  
   Gambar resolusi tinggi (300 DPI) berisi *Confusion Matrix* metode utama dan grafik perbandingan akurasi antar-skenario.
