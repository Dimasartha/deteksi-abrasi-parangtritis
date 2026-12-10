"""
baseline_comparison.py: Perbandingan Adil Metode Usulan (MNDWI + Opening) vs Baseline Klasik
Menguji seluruh metode pada titik Ground Truth yang sama (tanpa mengubah CSV sampel).

Metode yang dibandingkan (simetris: Tanpa Opening & + Opening r=1):
1. NDWI (McFeeters, 1996)       : (Green - NIR) / (Green + NIR) > 0.0
2. AWEI_nsh (Feyisa et al., 2014): 4*(Green - SWIR1) - (0.25*NIR + 2.75*SWIR2) > 0.0
3. MNDWI + Otsu (Otsu, 1979)    : Ambang MNDWI otomatis berbasis histogram ROI
4. Raw MNDWI (T=0.05)           : MNDWI > 0.05 tanpa morfologi Opening
5. Proposed (Metode Usulan)     : MNDWI > 0.05 + Morfologi Opening (r=1)

Cara menjalankan:
  python baseline_comparison.py
  python baseline_comparison.py --years 2016 2021 2026
  python baseline_comparison.py --skip-visual
"""
import argparse
import csv
from io import BytesIO
import os

import ee
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import requests

import config as cfg
import preprocessing as prep
import segmentation as seg
import validation as val


DEFAULT_YEARS = [2016, 2021, 2026]

_SENSOR_BANDS = {
    'tm': {'green': 'SR_B2', 'nir': 'SR_B4', 'swir1': 'SR_B5', 'swir2': 'SR_B7', 'cirrus': False},
    'oli': {'green': 'SR_B3', 'nir': 'SR_B5', 'swir1': 'SR_B6', 'swir2': 'SR_B7', 'cirrus': True},
}


def _compute_baseline_indices(image, band_spec):
    """Menghitung NDWI (McFeeters) dan AWEI_nsh (Feyisa) pada citra Surface Reflectance bebas awan."""
    mask = prep._build_cloud_mask(image, mask_cirrus=band_spec['cirrus'])
    scaled = prep._scale_sr(
        image,
        [band_spec['green'], band_spec['nir'], band_spec['swir1'], band_spec['swir2']],
    )
    green = scaled.select(band_spec['green'])
    nir = scaled.select(band_spec['nir'])
    swir1 = scaled.select(band_spec['swir1'])
    swir2 = scaled.select(band_spec['swir2'])

    ndwi = green.subtract(nir).divide(green.add(nir)).rename('NDWI')
    awei_nsh = (
        green.subtract(swir1).multiply(4.0)
        .subtract(nir.multiply(0.25).add(swir2.multiply(2.75)))
        .rename('AWEI_nsh')
    )
    return ee.Image.cat([ndwi, awei_nsh]).updateMask(mask)


def get_annual_spectral_indices(year, roi):
    """Mengambil komposit median tahunan NDWI, AWEI_nsh, dan MNDWI dengan pipeline yang identik."""
    start = ee.Date.fromYMD(year, 1, 1)
    end = ee.Date.fromYMD(year, 12, 31)

    if year < 2014:
        col_raw = prep.l5.merge(prep.l7)
        spec = _SENSOR_BANDS['tm']
    else:
        col_raw = prep.l8.merge(prep.l9)
        spec = _SENSOR_BANDS['oli']

    baseline_img = (
        col_raw.filterBounds(roi)
        .filterDate(start, end)
        .map(lambda img: _compute_baseline_indices(img, spec))
        .median()
        .clip(roi)
    )
    mndwi_img = prep.get_annual_mndwi(year, roi)
    return ee.Image.cat([baseline_img, mndwi_img])


def compute_otsu_from_histogram(counts, bucket_means):
    """Menghitung ambang optimal Otsu (1979) yang memaksimalkan between-class variance."""
    counts_arr = np.asarray(counts, dtype=np.float64)
    means_arr = np.asarray(bucket_means, dtype=np.float64)
    if counts_arr.size < 2 or counts_arr.sum() <= 0:
        return 0.0

    total = counts_arr.sum()
    w0 = np.cumsum(counts_arr)[:-1]
    w1 = total - w0
    valid = (w0 > 0) & (w1 > 0)
    if not np.any(valid):
        return float(means_arr[len(means_arr) // 2])

    sum_all = float(np.sum(counts_arr * means_arr))
    sum0 = np.cumsum(counts_arr * means_arr)[:-1]
    mu0 = np.where(valid, sum0 / np.where(valid, w0, 1.0), 0.0)
    mu1 = np.where(valid, (sum_all - sum0) / np.where(valid, w1, 1.0), 0.0)

    bss = np.where(valid, w0 * w1 * (mu0 - mu1) ** 2, -1.0)
    max_bss = float(np.max(bss))
    best_indices = np.flatnonzero(np.isclose(bss, max_bss, rtol=1e-12, atol=1e-12))
    candidates = (means_arr[:-1] + means_arr[1:]) / 2.0
    return float(np.mean(candidates[best_indices]))


def get_gee_otsu_threshold(index_image, band_name, roi, scale=30):
    """Mengambil histogram citra dari GEE lalu menghitung threshold Otsu otomatis."""
    hist_result = index_image.select(band_name).reduceRegion(
        reducer=ee.Reducer.histogram(maxBuckets=512),
        geometry=roi,
        scale=scale,
        maxPixels=1e9,
        bestEffort=True,
    ).getInfo()

    band_hist = hist_result.get(band_name) if hist_result else None
    if not band_hist:
        return 0.0
    return compute_otsu_from_histogram(
        band_hist.get('histogram', []),
        band_hist.get('bucketMeans', []),
    )


def build_method_specs(otsu_threshold):
    """Daftar 8 konfigurasi evaluasi yang adil (4 metode x tanpa/dengan Opening r=1)."""
    r = cfg.morph_radius
    t_prop = cfg.mndwi_threshold
    return [
        {
            'key': 'ndwi_raw',
            'metode': 'NDWI (McFeeters, 1996) | Tanpa Opening',
            'label_singkat': 'NDWI\n(Raw)',
            'grup': 'NDWI',
            'morfologi': 'Tanpa Opening',
            'band': 'NDWI',
            'threshold': 0.0,
            'radius': 0,
            'is_proposed': False,
        },
        {
            'key': 'ndwi_open',
            'metode': f'NDWI (McFeeters, 1996) | + Opening r={r}',
            'label_singkat': f'NDWI\n(+Opening r={r})',
            'grup': 'NDWI',
            'morfologi': f'Opening r={r}',
            'band': 'NDWI',
            'threshold': 0.0,
            'radius': r,
            'is_proposed': False,
        },
        {
            'key': 'awei_raw',
            'metode': 'AWEI_nsh (Feyisa et al., 2014) | Tanpa Opening',
            'label_singkat': 'AWEI_nsh\n(Raw)',
            'grup': 'AWEI_nsh',
            'morfologi': 'Tanpa Opening',
            'band': 'AWEI_nsh',
            'threshold': 0.0,
            'radius': 0,
            'is_proposed': False,
        },
        {
            'key': 'awei_open',
            'metode': f'AWEI_nsh (Feyisa et al., 2014) | + Opening r={r}',
            'label_singkat': f'AWEI_nsh\n(+Opening r={r})',
            'grup': 'AWEI_nsh',
            'morfologi': f'Opening r={r}',
            'band': 'AWEI_nsh',
            'threshold': 0.0,
            'radius': r,
            'is_proposed': False,
        },
        {
            'key': 'otsu_raw',
            'metode': 'MNDWI + Otsu (Otsu, 1979) | Tanpa Opening',
            'label_singkat': 'MNDWI+Otsu\n(Raw)',
            'grup': 'MNDWI + Otsu',
            'morfologi': 'Tanpa Opening',
            'band': 'MNDWI',
            'threshold': otsu_threshold,
            'radius': 0,
            'is_proposed': False,
        },
        {
            'key': 'otsu_open',
            'metode': f'MNDWI + Otsu (Otsu, 1979) | + Opening r={r}',
            'label_singkat': f'MNDWI+Otsu\n(+Opening r={r})',
            'grup': 'MNDWI + Otsu',
            'morfologi': f'Opening r={r}',
            'band': 'MNDWI',
            'threshold': otsu_threshold,
            'radius': r,
            'is_proposed': False,
        },
        {
            'key': 'mndwi_raw',
            'metode': f'Raw MNDWI (T={t_prop:.2f}) | Tanpa Opening',
            'label_singkat': f'Raw MNDWI\n(T={t_prop:.2f})',
            'grup': f'MNDWI (T={t_prop:.2f})',
            'morfologi': 'Tanpa Opening',
            'band': 'MNDWI',
            'threshold': t_prop,
            'radius': 0,
            'is_proposed': False,
        },
        {
            'key': 'proposed',
            'metode': f'Proposed: MNDWI (T={t_prop:.2f}) + Opening r={r}',
            'label_singkat': f'Proposed\n(MNDWI+Open)',
            'grup': f'MNDWI (T={t_prop:.2f})',
            'morfologi': f'Opening r={r}',
            'band': 'MNDWI',
            'threshold': t_prop,
            'radius': r,
            'is_proposed': True,
        },
    ]


def build_land_masks(indices_img, method_specs):
    """Membangun mask daratan (1 = Daratan, 0 = Air Laut) untuk setiap metode."""
    masks = {}
    for spec in method_specs:
        band_img = indices_img.select(spec['band'])
        if spec['radius'] <= 0:
            mask = band_img.gt(spec['threshold']).eq(0)
        else:
            mask = seg.extract_land_mask(
                band_img,
                threshold=spec['threshold'],
                radius=spec['radius'],
            )
        masks[spec['key']] = mask.rename(spec['key'])
    return masks


def load_ground_truth_samples(year):
    """Membaca CSV Ground Truth secara read-only tanpa mengubah isi file."""
    sample_csv = f'outputs/csv/sampel_ground_truth_{year}.csv'
    if not os.path.exists(sample_csv):
        print(f"[LEWATI] File Ground Truth tahun {year} tidak ditemukan: {sample_csv}")
        return []

    rows = []
    with open(sample_csv, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            label = (row.get('ground_truth') or '').strip()
            if label == '':
                continue
            if label not in ('0', '1'):
                raise ValueError(
                    f"Nilai ground_truth tidak valid di {sample_csv} ID {row.get('id_titik')}: {label!r}"
                )
            rows.append({
                'id_titik': int(row['id_titik']),
                'tahun': year,
                'lat': float(row['lat']),
                'lon': float(row['lon']),
                'ground_truth': int(label),
                'catatan': row.get('catatan', ''),
            })

    if not rows:
        print(f"[LEWATI] Kolom 'ground_truth' di {sample_csv} masih kosong semua.")
    return rows


def evaluate_year(year):
    """Mengevaluasi seluruh metode pada 1 tahun uji dan mengembalikan hasil per tahun & prediksi titik."""
    rows = load_ground_truth_samples(year)
    if not rows:
        return None

    print(f"\nMenyiapkan komposit spektral tahun {year} (N = {len(rows)} titik)...")
    indices_img = get_annual_spectral_indices(year, cfg.roi)
    otsu_thresh = get_gee_otsu_threshold(indices_img, 'MNDWI', cfg.roi, scale=30)
    print(f"-> Threshold otomatis Otsu (MNDWI) tahun {year}: {otsu_thresh:+.4f}")

    method_specs = build_method_specs(otsu_thresh)
    masks = build_land_masks(indices_img, method_specs)

    stacked = ee.Image.cat([masks[s['key']] for s in method_specs])
    ee_points = ee.FeatureCollection([
        ee.Feature(ee.Geometry.Point([r['lon'], r['lat']]), {'id_titik': r['id_titik']})
        for r in rows
    ])
    sampled = stacked.sampleRegions(collection=ee_points, scale=30, geometries=False).getInfo()
    pred_by_id = {
        feat['properties']['id_titik']: feat['properties']
        for feat in sampled.get('features', [])
    }

    y_true = []
    preds_by_key = {s['key']: [] for s in method_specs}
    detail_rows = []

    for r in rows:
        pid = r['id_titik']
        if pid not in pred_by_id:
            continue
        props = pred_by_id[pid]
        y_true.append(r['ground_truth'])
        detail = {
            'id_titik': pid,
            'tahun': year,
            'lat': r['lat'],
            'lon': r['lon'],
            'ground_truth': r['ground_truth'],
            'catatan': r['catatan'],
        }
        for spec in method_specs:
            k = spec['key']
            pred = int(props[k])
            preds_by_key[k].append(pred)
            detail[spec['metode']] = pred
        detail_rows.append(detail)

    yearly_results = []
    _print_metrics_table(f"HASIL PERBANDINGAN METODE TAHUN {year} (N = {len(y_true)} Titik)", method_specs, y_true, preds_by_key, yearly_results, year_label=year)

    detail_csv = f'outputs/csv/detail_prediksi_baseline_{year}.csv'
    fieldnames = ['id_titik', 'tahun', 'lat', 'lon', 'ground_truth'] + [s['metode'] for s in method_specs] + ['catatan']
    with open(detail_csv, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(detail_rows)
    print(f"[SUKSES] Detail prediksi titik tahun {year} tersimpan di: {detail_csv}")

    return {
        'year': year,
        'otsu_threshold': otsu_thresh,
        'method_specs': method_specs,
        'indices_img': indices_img,
        'masks': masks,
        'y_true': y_true,
        'preds_by_key': preds_by_key,
        'detail_rows': detail_rows,
        'results': yearly_results,
    }


def _print_metrics_table(title, method_specs, y_true, preds_by_key, out_list, year_label):
    """Menghitung metrik via validation._compute_metrics dan mencetak tabel rapi ke terminal."""
    print("\n" + "=" * 108)
    print(title)
    print("=" * 108)
    print(f"{'Metode':<48} | {'Thr':<7} | {'OA (%)':<7} | {'Kappa':<6} | {'F1':<6} | {'IoU':<6} | {'TP/TN/FP/FN':<14}")
    print("-" * 108)

    for spec in method_specs:
        k = spec['key']
        m = val._compute_metrics(y_true, preds_by_key[k])
        cm_str = f"{m['tp']}/{m['tn']}/{m['fp']}/{m['fn']}"
        thr_str = f"{spec['threshold']:+.3f}" if spec['threshold'] is not None else 'N/A'
        print(
            f"{spec['metode']:<48} | {thr_str:<7} | {m['oa_pct']:>6.2f}% | {m['kappa']:>6.3f} | "
            f"{m['f1']:>6.3f} | {m['iou']:>6.3f} | {cm_str:<14}"
        )
        out_list.append({
            'tahun': year_label,
            'key': k,
            'metode': spec['metode'],
            'label_singkat': spec['label_singkat'],
            'grup': spec['grup'],
            'morfologi': spec['morfologi'],
            'threshold': round(spec['threshold'], 4) if spec['threshold'] is not None else '',
            'morph_radius': spec['radius'],
            'is_proposed': spec['is_proposed'],
            **m,
        })
    print("=" * 108)


def save_summary_csv(rows, output_path):
    """Menyimpan tabel ringkasan metrik ke file CSV."""
    fieldnames = [
        'tahun', 'metode', 'grup', 'morfologi', 'threshold', 'morph_radius',
        'total', 'tp', 'tn', 'fp', 'fn', 'oa_pct', 'kappa', 'precision', 'recall', 'f1', 'iou',
    ]
    with open(output_path, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            out = {col: r[col] for col in fieldnames}
            for metric_col in ('oa_pct', 'kappa', 'precision', 'recall', 'f1', 'iou'):
                out[metric_col] = round(out[metric_col], 4)
            writer.writerow(out)
    print(f"[SUKSES] Tabel CSV perbandingan tersimpan di: {output_path}")


def save_comparison_chart(pooled_results, yearly_results, output_path):
    """Membuat grafik 2 panel: skor gabungan (N total) & kestabilan OA lintas periode."""
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(16, 6.2), dpi=300, gridspec_kw={'width_ratios': [1.38, 1.0]}
    )

    # Panel Kiri: Perbandingan 8 metode pada data gabungan
    labels = [r['label_singkat'] for r in pooled_results]
    oas = [r['oa_pct'] for r in pooled_results]
    ious = [r['iou'] * 100.0 for r in pooled_results]
    kappas = [r['kappa'] * 100.0 for r in pooled_results]

    x = np.arange(len(labels))
    w = 0.26
    b1 = ax1.bar(x - w, oas, w, label='Overall Accuracy (%)', color='#1976D2', alpha=0.92, zorder=3)
    b2 = ax1.bar(x, ious, w, label='IoU (×100)', color='#EF6C00', alpha=0.92, zorder=3)
    b3 = ax1.bar(x + w, kappas, w, label='Kappa (×100)', color='#00897B', alpha=0.92, zorder=3)

    # Sorot metode usulan di sumbu X
    proposed_idx = next((i for i, r in enumerate(pooled_results) if r['is_proposed']), None)
    if proposed_idx is not None:
        ax1.axvspan(proposed_idx - 0.46, proposed_idx + 0.46, color='#E8F5E9', alpha=0.75, zorder=0)

    total_n = pooled_results[0]['total']
    min_bar_val = min(oas + ious + kappas)
    y_bottom = max(0.0, np.floor((min_bar_val - 7.0) / 5.0) * 5.0)
    y_top = 104.5

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8, fontweight='bold')
    if proposed_idx is not None:
        ax1.get_xticklabels()[proposed_idx].set_color('#1B5E20')
    ax1.set_ylabel('Skor Evaluasi (Skala 0–100)', fontsize=10, fontweight='bold')
    ax1.set_ylim(y_bottom, y_top)
    ax1.grid(axis='y', linestyle='--', alpha=0.45, zorder=1)
    ax1.set_title(
        f'Perbandingan Baseline Klasik vs Metode Usulan\n(Data Gabungan N = {total_n} Titik)',
        fontsize=11,
        fontweight='bold',
        pad=10,
    )
    ax1.legend(loc='upper center', ncol=3, fontsize=8.5, frameon=True, framealpha=0.95)

    for bars, is_pct in ((b1, True), (b2, False), (b3, False)):
        for rect in bars:
            h = rect.get_height()
            txt = f'{h:.1f}%' if is_pct else f'{h / 100:.3f}'
            ax1.annotate(
                txt,
                xy=(rect.get_x() + rect.get_width() / 2, h),
                xytext=(0, 3),
                textcoords='offset points',
                ha='center',
                va='bottom',
                fontsize=6.6,
                fontweight='bold',
                rotation=90,
            )

    # Panel Kanan: Tren OA (%) lintas periode pengamatan untuk 5 wakil utama
    years = sorted({r['tahun'] for r in yearly_results})
    key_styles = [
        ('proposed', f'Proposed (MNDWI + Opening r={cfg.morph_radius})', '#2E7D32', '*', '-'),
        ('mndwi_raw', f'Raw MNDWI (T={cfg.mndwi_threshold:.2f})', '#1E88E5', 'D', ':'),
        ('otsu_raw', 'MNDWI + Otsu (Otsu, 1979)', '#FB8C00', '^', '-.'),
        ('awei_raw', 'AWEI_nsh (Feyisa et al., 2014)', '#D81B60', 's', '--'),
        ('ndwi_raw', 'NDWI (McFeeters, 1996)', '#8E24AA', 'o', '--'),
    ]

    series_by_year = {yr: {} for yr in years}
    for key, label, color, marker, ls in key_styles:
        vals = []
        for yr in years:
            match = next((r for r in yearly_results if r['tahun'] == yr and r['key'] == key), None)
            v = match['oa_pct'] if match else np.nan
            vals.append(v)
            if not np.isnan(v):
                rounded_v = round(v, 1)
                # Prioritaskan gaya Proposed jika beberapa metode memiliki OA identik di tahun yang sama
                if rounded_v not in series_by_year[yr] or key == 'proposed':
                    series_by_year[yr][rounded_v] = (color, key == 'proposed')
        lw = 2.6 if key == 'proposed' else 1.8
        ms = 10.5 if key == 'proposed' else 6.5
        zord = 5 if key == 'proposed' else 3
        ax2.plot(
            years, vals, label=label, color=color, marker=marker,
            linestyle=ls, linewidth=lw, markersize=ms, zorder=zord,
        )

    # Penempatan label OA bebas tumpang tindih per tahun
    for yr in years:
        pts = sorted(series_by_year[yr].items(), key=lambda item: item[0])
        n_pts = len(pts)
        is_first = yr == years[0]
        is_last = yr == years[-1]
        for idx, (v, (color, is_prop)) in enumerate(pts):
            if idx == n_pts - 1:
                dx, dy, ha, va = (0, 8, 'center', 'bottom')
            elif idx == 0:
                dx, dy, ha, va = (0, -10, 'center', 'top')
            elif is_first:
                # Titik tengah di tepi kiri: geser bergantian ke kiri/kanan
                dx, dy, ha, va = (-8, 0, 'right', 'center') if idx % 2 == 1 else (8, 0, 'left', 'center')
            elif is_last:
                # Titik tengah di tepi kanan: geser ke kanan agar tidak menimpa garis masuk
                dx, dy, ha, va = (9, 0, 'left', 'center')
            else:
                # Tahun tengah: geser kanan untuk Proposed, kiri untuk lainnya
                dx, dy, ha, va = (10, 0, 'left', 'center') if is_prop else (-10, 0, 'right', 'center')

            ax2.annotate(
                f'{v:.1f}%',
                xy=(yr, v),
                xytext=(dx, dy),
                textcoords='offset points',
                ha=ha,
                va=va,
                fontsize=7.8 if is_prop else 7.4,
                color=color,
                fontweight='bold' if is_prop else 'semibold',
                bbox=dict(boxstyle='round,pad=0.14', facecolor='white', edgecolor='none', alpha=0.82),
                zorder=7 if is_prop else 6,
            )

    if years:
        ax2.set_xlim(min(years) - 2.3, max(years) + 2.5)
    ax2.set_xticks(years)
    ax2.set_xticklabels([str(y) for y in years], fontsize=9.5, fontweight='bold')
    ax2.set_ylabel('Overall Accuracy (%)', fontsize=10, fontweight='bold')
    min_oa = min((r['oa_pct'] for r in yearly_results), default=50.0)
    ax2.set_ylim(max(0.0, np.floor(min_oa - 5.0)), 101.8)
    ax2.grid(True, linestyle='--', alpha=0.45)
    period_str = f'({years[0]}–{years[-1]})' if len(years) >= 2 else (f'({years[0]})' if years else '')
    ax2.set_title(
        f'Stabilitas Akurasi Lintas Periode Pengamatan {period_str}'.strip(),
        fontsize=11,
        fontweight='bold',
        pad=10,
    )
    ax2.legend(loc='lower right', fontsize=8, frameon=True, framealpha=0.95)

    fig.tight_layout(w_pad=2.2)
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)
    print(f"[SUKSES] Grafik perbandingan metode tersimpan di: {output_path}")


def _fetch_overlay_image(rgb_vis, land_mask, region, dimensions=900):
    """Mengunduh gambar RGB + overlay air & garis pantai (EPSG:4326) lewat getThumbURL."""
    water_mask = land_mask.eq(0).selfMask()
    shoreline = land_mask.And(land_mask.focalMin(kernel=ee.Kernel.circle(radius=1)).eq(0)).selfMask()

    water_vis = water_mask.visualize(palette=['#00B0FF'], opacity=0.30)
    shore_vis = shoreline.visualize(palette=['#FF1744'], opacity=0.95)
    composite = rgb_vis.unmask(0).blend(water_vis).blend(shore_vis)

    thumb_url = composite.getThumbURL({
        'region': region,
        'dimensions': dimensions,
        'crs': 'EPSG:4326',
        'format': 'png',
    })
    resp = requests.get(thumb_url, timeout=120)
    resp.raise_for_status()
    with Image.open(BytesIO(resp.content)) as img:
        return np.asarray(img.convert('RGB'))


def save_side_by_side_visual(year_eval, output_path):
    """Membuat peta perbandingan visual side-by-side 4 metode utama pada tahun tertentu."""
    year = year_eval['year']
    rgb_img = prep.get_annual_rgb(year, cfg.roi)
    vis_params = cfg.rgb_vis_sr if prep.is_sr_rgb(year) else cfg.rgb_vis_toa
    rgb_vis = rgb_img.visualize(**vis_params, forceRgbOutput=True)
    sensor_label = prep.get_sensor_label(year)

    panel_specs = [
        ('ndwi_raw', 'NDWI (McFeeters, 1996)'),
        ('awei_raw', 'AWEI_nsh (Feyisa et al., 2014)'),
        ('otsu_raw', f"MNDWI + Otsu (T={year_eval['otsu_threshold']:+.3f})"),
        ('proposed', f'Proposed: MNDWI (T={cfg.mndwi_threshold:.2f}) + Opening r={cfg.morph_radius}'),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(14.5, 8.8), dpi=300)
    axes_flat = axes.ravel()

    for ax, (key, title) in zip(axes_flat, panel_specs):
        spec = next(s for s in year_eval['method_specs'] if s['key'] == key)
        res = next(r for r in year_eval['results'] if r['key'] == key)
        overlay_arr = _fetch_overlay_image(rgb_vis, year_eval['masks'][key], cfg.roi)

        ax.imshow(overlay_arr, extent=cfg.roi_bounds, interpolation='bicubic', aspect='equal')

        # Plot titik Ground Truth yang salah klasifikasi (FP / FN) agar mudah diinspeksi
        fp_lons, fp_lats, fn_lons, fn_lats = [], [], [], []
        for row in year_eval['detail_rows']:
            gt = row['ground_truth']
            pred = row[spec['metode']]
            if gt == 0 and pred == 1:
                fp_lons.append(row['lon'])
                fp_lats.append(row['lat'])
            elif gt == 1 and pred == 0:
                fn_lons.append(row['lon'])
                fn_lats.append(row['lat'])

        if fp_lons:
            ax.scatter(fp_lons, fp_lats, s=26, c='#FFEA00', edgecolors='black', linewidths=0.7, label=f'FP ({len(fp_lons)})', zorder=5)
        if fn_lons:
            ax.scatter(fn_lons, fn_lats, s=28, marker='^', c='#FF6D00', edgecolors='black', linewidths=0.7, label=f'FN ({len(fn_lons)})', zorder=5)

        ax.set_title(
            f"{title}\nOA = {res['oa_pct']:.1f}% | Kappa = {res['kappa']:.3f} | IoU = {res['iou']:.3f}",
            fontsize=9.8,
            fontweight='bold',
            pad=8,
        )
        ax.set_xticks([])
        ax.set_yticks([])
        if fp_lons or fn_lons:
            ax.legend(loc='upper right', fontsize=7.8, framealpha=0.9)

    fig.suptitle(
        f'Perbandingan Visual Garis Pantai & Error Klasifikasi — Tahun {year}\n'
        f'(Latar: {sensor_label} | Garis Merah: Garis Pantai Prediksi | Biru: Mask Air Laut)',
        fontsize=11.8,
        fontweight='bold',
        y=0.97,
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.86, bottom=0.02, wspace=0.04, hspace=0.28)
    fig.savefig(output_path, dpi=300, bbox_inches='tight', pad_inches=0.15)
    plt.close(fig)
    print(f"[SUKSES] Peta visual side-by-side tahun {year} tersimpan di: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Perbandingan adil metode usulan (MNDWI + Opening) vs baseline klasik pada titik Ground Truth.'
    )
    parser.add_argument(
        '--years',
        type=int,
        nargs='+',
        default=DEFAULT_YEARS,
        help=f'Daftar tahun evaluasi Ground Truth (default: {DEFAULT_YEARS}).',
    )
    parser.add_argument(
        '--skip-visual',
        action='store_true',
        help='Lewati pembuatan gambar peta side-by-side (hanya ekspor CSV dan grafik skor).',
    )
    args = parser.parse_args()

    os.makedirs('outputs/csv', exist_ok=True)
    os.makedirs('outputs/png', exist_ok=True)

    yearly_evals = []
    all_yearly_results = []
    pooled_y_true = []
    pooled_preds = {}
    reference_specs = None

    for year in args.years:
        ev = evaluate_year(year)
        if ev is None:
            continue
        yearly_evals.append(ev)
        all_yearly_results.extend(ev['results'])
        pooled_y_true.extend(ev['y_true'])

        if reference_specs is None:
            reference_specs = [dict(s) for s in ev['method_specs']]
            for s in reference_specs:
                if s['key'] in ('otsu_raw', 'otsu_open'):
                    s['threshold'] = None
                pooled_preds[s['key']] = []

        for s in ev['method_specs']:
            pooled_preds[s['key']].extend(ev['preds_by_key'][s['key']])

    if not yearly_evals:
        raise RuntimeError('Tidak ada data Ground Truth berlabel yang dapat dievaluasi.')

    pooled_results = []
    years_str = '+'.join(str(ev['year']) for ev in yearly_evals)
    _print_metrics_table(
        f"REKAPITULASI GABUNGAN ({years_str} | Total N = {len(pooled_y_true)} Titik)",
        reference_specs,
        pooled_y_true,
        pooled_preds,
        pooled_results,
        year_label=f'GABUNGAN ({years_str})',
    )

    save_summary_csv(all_yearly_results, 'outputs/csv/perbandingan_baseline_per_tahun.csv')
    save_summary_csv(pooled_results, 'outputs/csv/perbandingan_baseline_gabungan.csv')
    save_comparison_chart(pooled_results, all_yearly_results, 'outputs/png/perbandingan_metode_baseline.png')

    if not args.skip_visual:
        for ev in yearly_evals:
            vis_path = f"outputs/png/perbandingan_visual_baseline_{ev['year']}.png"
            try:
                save_side_by_side_visual(ev, vis_path)
            except Exception as exc:
                print(f"[PERINGATAN] Gagal membuat peta visual tahun {ev['year']}: {exc}")

    print("\nSelesai. Seluruh CSV dan grafik perbandingan baseline siap digunakan untuk analisis Bab 4.")


if __name__ == '__main__':
    main()
