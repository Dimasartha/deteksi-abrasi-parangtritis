"""
validation.py: Pengambilan Sampel Ground Truth dan Uji Akurasi Segmentasi Garis Pantai
Tahap 1: python3 validation.py generate --year 2016   -> Membuat titik sampel acak & peta bantu HTML
Tahap 2: Isi kolom 'ground_truth' (1 = Daratan, 0 = Air Laut) di outputs/csv/sampel_ground_truth_<TAHUN>.csv
Tahap 3: python3 validation.py evaluate --year 2016   -> Menghitung Confusion Matrix, OA, Kappa & grafik pembanding
"""
import argparse
import csv
import os
import random
import ee
import folium
from branca.element import Element
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

import config as cfg
import preprocessing as prep
import segmentation as seg
import visualization as vis


DEFAULT_YEAR = 2026
DEFAULT_N_PER_CLASS = 50       # 50 titik Daratan + 50 titik Air Laut = 100 titik sampel
DEFAULT_CORRIDOR_RADIUS = 7    # ±7 piksel (~±210 m) di sekitar garis pantai agar fokus di zona dinamis
RANDOM_SEED = 42


def _get_paths(year):
    """Mengembalikan path file input/output validasi untuk tahun pengamatan tertentu."""
    return {
        'sample_csv': f'outputs/csv/sampel_ground_truth_{year}.csv',
        'sample_html': f'outputs/html/peta_sampel_ground_truth_{year}.html',
        'result_csv': f'outputs/csv/hasil_uji_akurasi_{year}.csv',
        'detail_csv': f'outputs/csv/detail_prediksi_titik_{year}.csv',
        'eval_png': f'outputs/png/confusion_matrix_dan_perbandingan_{year}.png',
    }



def _build_land_mask(mndwi, threshold, radius):
    """Membangun mask daratan (1 = Daratan, 0 = Air Laut) dengan atau tanpa Opening."""
    if radius <= 0:
        return mndwi.gt(threshold).eq(0).rename('land')
    return seg.extract_land_mask(mndwi, threshold=threshold, radius=radius)


def _create_sample_map(points, rgb_image, year, output_html):
    """Membuat peta HTML dengan pin transparan bernomor di atas Google Satellite & citra tahun uji."""
    m = folium.Map(location=[-8.0260, 110.3340], zoom_start=16, tiles=None, control_scale=True)

    folium.TileLayer(
        tiles='https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
        attr='Google',
        name='Google Satellite (Basemap Terkini)',
        overlay=False,
        control=True,
        show=True,
        max_zoom=22,
    ).add_to(m)

    folium.TileLayer(
        tiles='https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
        attr='Google',
        name='Google Hybrid (Label Lokasi)',
        overlay=False,
        control=True,
        show=False,
        max_zoom=22,
    ).add_to(m)

    folium.map.CustomPane('satellite_pane', z_index=250).add_to(m)
    folium.map.CustomPane('marker_pane', z_index=600).add_to(m)

    vis_params = cfg.rgb_vis_sr if prep.is_sr_rgb(year) else cfg.rgb_vis_toa
    sensor_label = prep.get_sensor_label(year)

    vis.add_ee_layer(
        m,
        rgb_image,
        vis_params,
        f'{sensor_label} ({year})',
        show=(year != 2026),
        pane='satellite_pane',
    )

    # Tampilkan batas kotak ROI agar konteks area studi terlihat jelas
    roi_latlon = [[pt[1], pt[0]] for pt in cfg.roi_coords]
    folium.PolyLine(
        locations=roi_latlon,
        color='#00E5FF',
        weight=2,
        dash_array='6, 4',
        tooltip='Batas Wilayah Kajian (ROI Parangtritis)',
    ).add_to(m)

    for pt in points:
        idx = pt['id_titik']
        lat = pt['lat']
        lon = pt['lon']
        popup_html = (
            f"<div style='font-family:Arial,sans-serif;font-size:12px;min-width:170px;'>"
            f"<b>Titik Sampel #{idx}</b><br>"
            f"Lat: <code>{lat:.6f}</code><br>"
            f"Lon: <code>{lon:.6f}</code><br>"
            f"<hr style='margin:5px 0;'>"
            f"<span style='color:#333;'>Isi di CSV kolom <b>ground_truth</b>:<br>"
            f"• <b>1</b> = Daratan / Pasir<br>"
            f"• <b>0</b> = Air Laut</span>"
            f"</div>"
        )
        # Lingkaran berlubang (fill sangat tipis) agar kondisi piksel tepat di tengah titik terlihat jelas
        folium.CircleMarker(
            location=[lat, lon],
            radius=6,
            color='#FFEA00',
            weight=2.2,
            fill=True,
            fill_color='#FFEA00',
            fill_opacity=0.05,
            popup=folium.Popup(popup_html, max_width=240),
            tooltip=f"Titik #{idx} ({lat:.5f}, {lon:.5f})",
            pane='marker_pane',
        ).add_to(m)

        # Label nomor kecil di samping titik
        folium.Marker(
            location=[lat, lon],
            icon=folium.DivIcon(
                icon_size=(28, 14),
                icon_anchor=(-8, 7),
                html=(
                    f"<div style='font-size:10px;font-weight:bold;color:#FFEA00;"
                    f"text-shadow:-1px -1px 0 #000,1px -1px 0 #000,-1px 1px 0 #000,1px 1px 0 #000;"
                    f"pointer-events:none;'>#{idx}</div>"
                ),
            ),
            pane='marker_pane',
        ).add_to(m)

    folium.LayerControl(position='topright', collapsed=False).add_to(m)

    ref_note = (
        f'2. Cek pada layer <b>{sensor_label} ({year})</b> yang sudah aktif.<br>'
        if year != 2026
        else f'2. Cek di <b>Google Satellite</b> (atau centang {sensor_label} di kanan atas).<br>'
    )
    guide_html = (
        '<div style="position:fixed;bottom:24px;left:16px;z-index:1000;'
        'background:rgba(255,255,255,0.94);padding:10px 14px;border-radius:6px;'
        'box-shadow:0 2px 6px rgba(0,0,0,0.3);font-family:Arial,sans-serif;font-size:12px;max-width:310px;">'
        f'<div style="font-weight:bold;margin-bottom:4px;font-size:13px;">Panduan Pelabelan Ground Truth ({year})</div>'
        f'<div>1. Zoom ke tiap lingkaran kuning (#1 s.d. #{len(points)}).<br>'
        f'{ref_note}'
        '3. Isi CSV kolom <b>ground_truth</b>:<br>'
        '&nbsp;&nbsp;&bull; <b>1</b> = Daratan / Pasir / Vegetasi<br>'
        '&nbsp;&nbsp;&bull; <b>0</b> = Air Laut (termasuk zona buih ombak)</div>'
        '</div>'
    )
    m.get_root().html.add_child(Element(guide_html))
    m.save(output_html)


def generate_samples(year=DEFAULT_YEAR, n_per_class=DEFAULT_N_PER_CLASS, corridor_radius=DEFAULT_CORRIDOR_RADIUS):
    """Mengambil titik sampel acak berimbang (Darat vs Laut) di koridor garis pantai untuk tahun tertentu."""
    paths = _get_paths(year)
    os.makedirs('outputs/csv', exist_ok=True)
    os.makedirs('outputs/html', exist_ok=True)

    print(f"Menyiapkan data satelit tahun {year} dari Earth Engine...")
    mndwi = prep.get_annual_mndwi(year, cfg.roi)
    rgb_image = prep.get_annual_rgb(year, cfg.roi)
    land = _build_land_mask(mndwi, cfg.mndwi_threshold, cfg.morph_radius)

    # Batasi sampling di koridor sekitar garis pantai agar uji akurasi fokus pada zona batas darat-laut
    kernel = ee.Kernel.circle(radius=corridor_radius)
    coastal_corridor = land.focalMax(kernel=kernel).neq(land.focalMin(kernel=kernel))
    sampling_mask = land.updateMask(coastal_corridor)

    print(f"Mengambil {n_per_class * 2} titik Stratified Random Sampling di koridor pesisir (±{corridor_radius * 30} m)...")
    samples = sampling_mask.stratifiedSample(
        numPoints=n_per_class,
        classBand='land',
        region=cfg.roi,
        scale=30,
        seed=RANDOM_SEED,
        geometries=True,
    )

    features = samples.getInfo().get('features', [])
    if len(features) < n_per_class * 2:
        print(f"[PERINGATAN] Jumlah titik yang didapat ({len(features)}) kurang dari target ({n_per_class * 2}).")

    coords = []
    for feat in features:
        lon, lat = feat['geometry']['coordinates']
        coords.append({'lat': round(lat, 6), 'lon': round(lon, 6)})

    # Acak urutan titik supaya pelabelan manusia bersifat blind (tidak tahu kelas asal)
    rng = random.Random(RANDOM_SEED)
    rng.shuffle(coords)

    points = []
    for idx, pt in enumerate(coords, start=1):
        points.append({
            'id_titik': idx,
            'tahun': year,
            'lat': pt['lat'],
            'lon': pt['lon'],
            'ground_truth': '',
            'catatan': ''
        })

    with open(paths['sample_csv'], mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(
            f,
            fieldnames=['id_titik', 'tahun', 'lat', 'lon', 'ground_truth', 'catatan']
        )
        writer.writeheader()
        writer.writerows(points)

    _create_sample_map(points, rgb_image, year, paths['sample_html'])

    print(f"\n[SUKSES] {len(points)} titik sampel acak (blind) tersimpan di: {paths['sample_csv']}")
    print(f"[SUKSES] Peta bantu pelabelan tersimpan di: {paths['sample_html']}")
    print("\nLangkah Anda & rekan kelompok berikutnya:")
    print(f"1. Buka '{paths['sample_html']}' di browser & '{paths['sample_csv']}' di Excel/Numbers/Sheets.")
    print("2. Isi kolom 'ground_truth' dengan 1 (Daratan/Pasir) atau 0 (Air Laut).")
    print(f"3. Simpan CSV, lalu jalankan: python3 validation.py evaluate --year {year}")


def _compute_metrics(y_true, y_pred):
    """Menghitung Confusion Matrix, Overall Accuracy, Kappa, Precision, Recall, F1, dan IoU."""
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)

    total = len(y_true)
    oa = (tp + tn) / total if total else 0.0

    # Cohen's Kappa
    p_true_1 = (tp + fn) / total
    p_pred_1 = (tp + fp) / total
    p_true_0 = (tn + fp) / total
    p_pred_0 = (tn + fn) / total
    pe = (p_true_1 * p_pred_1) + (p_true_0 * p_pred_0)
    kappa = (oa - pe) / (1.0 - pe) if (1.0 - pe) != 0 else 0.0

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else 0.0

    return {
        'total': total,
        'tp': tp,
        'tn': tn,
        'fp': fp,
        'fn': fn,
        'oa_pct': oa * 100.0,
        'kappa': kappa,
        'precision': precision,
        'recall': recall,
        'f1': f1,
        'iou': iou,
    }


def _save_evaluation_figure(results, main_scenario_name, year, output_path):
    """Menyimpan gambar 2 panel: Confusion Matrix metode utama & grafik perbandingan skenario."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    main_res = next(r for r in results if r['skenario'] == main_scenario_name)
    cm = np.array([
        [main_res['tn'], main_res['fp']],
        [main_res['fn'], main_res['tp']],
    ])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), dpi=300, gridspec_kw={'width_ratios': [1.0, 1.35]})

    # Panel Kiri: Confusion Matrix Metode Utama
    im = ax1.imshow(cm, cmap='Blues', aspect='equal')
    labels = ['Air Laut (0)', 'Daratan (1)']
    ax1.set_xticks([0, 1])
    ax1.set_yticks([0, 1])
    ax1.set_xticklabels(labels, fontsize=9.5, fontweight='bold')
    ax1.set_yticklabels(labels, fontsize=9.5, fontweight='bold')
    ax1.set_xlabel('Prediksi Model (MNDWI + Opening)', fontsize=10, fontweight='bold', labelpad=8)
    ax1.set_ylabel('Ground Truth (Referensi Visual)', fontsize=10, fontweight='bold')
    ax1.set_title(
        f"Confusion Matrix Tahun {year}\n(OA = {main_res['oa_pct']:.2f}% | Kappa = {main_res['kappa']:.3f})",
        fontsize=11,
        fontweight='bold',
        pad=10,
    )

    thresh = cm.max() / 2.0
    cell_names = [['TN', 'FP'], ['FN', 'TP']]
    for i in range(2):
        for j in range(2):
            color = 'white' if cm[i, j] > thresh else 'black'
            ax1.text(
                j, i, f"{cell_names[i][j]}\n{cm[i, j]}",
                ha='center', va='center', color=color, fontsize=12, fontweight='bold'
            )

    # Panel Kanan: Perbandingan Skenario (OA % dan Kappa x100 atau dual bar)
    names = [r['label_pendek'] for r in results]
    oas = [r['oa_pct'] for r in results]
    kappas = [r['kappa'] * 100.0 for r in results]

    x = np.arange(len(names))
    w = 0.35
    b1 = ax2.bar(x - w/2, oas, w, label='Overall Accuracy (%)', color='#1976D2', alpha=0.9)
    b2 = ax2.bar(x + w/2, kappas, w, label='Kappa (×100)', color='#00897B', alpha=0.9)

    ax2.set_xticks(x)
    ax2.set_xticklabels(names, fontsize=8.5, fontweight='bold')
    ax2.set_ylabel('Skor Evaluasi (0 - 100)', fontsize=10, fontweight='bold')
    ax2.set_ylim(0, 112)
    ax2.grid(axis='y', linestyle='--', alpha=0.5)
    ax2.set_title('Perbandingan Skenario Threshold & Morfologi', fontsize=11, fontweight='bold', pad=10)
    ax2.legend(loc='lower right', fontsize=8.5, frameon=True)

    for rect in b1:
        h = rect.get_height()
        ax2.annotate(f'{h:.1f}%', xy=(rect.get_x() + rect.get_width() / 2, h),
                     xytext=(0, 3), textcoords='offset points', ha='center', fontsize=7.5, fontweight='bold', color='#0D47A1')
    for rect in b2:
        h = rect.get_height()
        ax2.annotate(f'{h/100:.2f}', xy=(rect.get_x() + rect.get_width() / 2, h),
                     xytext=(0, 3), textcoords='offset points', ha='center', fontsize=7.5, fontweight='bold', color='#004D40')

    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)


def evaluate_samples(year=DEFAULT_YEAR):
    """Membaca label Ground Truth manusia dan menghitung metrik akurasi untuk 5 skenario uji."""
    paths = _get_paths(year)
    sample_csv = paths['sample_csv']
    if not os.path.exists(sample_csv):
        raise FileNotFoundError(
            f"File sampel belum ditemukan: {sample_csv}\n"
            f"Jalankan dulu: python3 validation.py generate --year {year}"
        )

    rows = []
    empty_ids = []
    invalid_rows = []
    with open(sample_csv, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            val = (row.get('ground_truth') or '').strip()
            if val == '':
                empty_ids.append(row.get('id_titik'))
                continue
            if val not in ('0', '1'):
                invalid_rows.append((row.get('id_titik'), val))
                continue
            rows.append({
                'id_titik': int(row['id_titik']),
                'lat': float(row['lat']),
                'lon': float(row['lon']),
                'ground_truth': int(val),
                'catatan': row.get('catatan', '')
            })

    if invalid_rows:
        raise ValueError(f"Terdapat nilai ground_truth tidak valid (harus 0 atau 1): {invalid_rows}")
    if not rows:
        raise ValueError(f"Kolom 'ground_truth' di {sample_csv} masih kosong semua. Isi dulu 0 atau 1.")
    if empty_ids:
        print(f"[PERINGATAN] {len(empty_ids)} titik masih kosong dan akan dilewati (ID: {empty_ids[:10]}...).")

    print(f"Mengevaluasi {len(rows)} titik berlabel Ground Truth terhadap Earth Engine (tahun {year})...")

    ee_points = ee.FeatureCollection([
        ee.Feature(ee.Geometry.Point([r['lon'], r['lat']]), {'id_titik': r['id_titik']})
        for r in rows
    ])

    mndwi = prep.get_annual_mndwi(year, cfg.roi)

    scenarios = [
        ('T=0.05 | Tanpa Opening', 'T=0.05\nTanpa Opening', 0.05, 0),
        ('T=0.05 | Opening r=1 (Utama)', 'T=0.05\nOpening r=1\n(Utama)', cfg.mndwi_threshold, cfg.morph_radius),
        ('T=0.05 | Opening r=2', 'T=0.05\nOpening r=2', 0.05, 2),
        ('T=0.00 | Opening r=1', 'T=0.00\nOpening r=1', 0.00, 1),
        ('T=0.10 | Opening r=1', 'T=0.10\nOpening r=1', 0.10, 1),
    ]

    # Gabungkan semua skenario ke satu multi-band image agar 1x request ke GEE saja
    band_images = []
    band_keys = []
    for idx, (_, _, thresh, rad) in enumerate(scenarios):
        key = f's{idx}'
        band_keys.append(key)
        band_images.append(_build_land_mask(mndwi, thresh, rad).rename(key))

    stacked = ee.Image.cat(band_images)
    sampled = stacked.sampleRegions(collection=ee_points, scale=30, geometries=False).getInfo()

    pred_by_id = {feat['properties']['id_titik']: feat['properties'] for feat in sampled.get('features', [])}

    y_true = []
    preds_per_scenario = {k: [] for k in band_keys}
    detail_rows = []

    for r in rows:
        pid = r['id_titik']
        if pid not in pred_by_id:
            continue
        props = pred_by_id[pid]
        y_true.append(r['ground_truth'])
        detail = {
            'id_titik': pid,
            'lat': r['lat'],
            'lon': r['lon'],
            'ground_truth': r['ground_truth'],
            'catatan': r['catatan'],
        }
        for (sc_name, _, _, _), k in zip(scenarios, band_keys):
            p = int(props[k])
            preds_per_scenario[k].append(p)
            detail[sc_name] = p
        detail_rows.append(detail)

    results = []
    print("\n" + "=" * 96)
    print(f"HASIL UJI AKURASI SEGMENTASI GARIS PANTAI TAHUN {year} (N = {len(y_true)} Titik)")
    print("=" * 96)
    print(f"{'Skenario':<28} | {'OA (%)':<8} | {'Kappa':<7} | {'Prec':<6} | {'Recall':<6} | {'F1':<6} | {'IoU':<6} | {'TP/TN/FP/FN':<15}")
    print("-" * 96)

    for (sc_name, short_label, thresh, rad), k in zip(scenarios, band_keys):
        m = _compute_metrics(y_true, preds_per_scenario[k])
        cm_str = f"{m['tp']}/{m['tn']}/{m['fp']}/{m['fn']}"
        print(
            f"{sc_name:<28} | {m['oa_pct']:>6.2f}% | {m['kappa']:>7.3f} | "
            f"{m['precision']:>6.3f} | {m['recall']:>6.3f} | {m['f1']:>6.3f} | {m['iou']:>6.3f} | {cm_str:<15}"
        )
        results.append({
            'skenario': sc_name,
            'label_pendek': short_label,
            'threshold': thresh,
            'morph_radius': rad,
            **m,
        })
    print("=" * 96)

    # Simpan ringkasan tabel metrik ke CSV
    with open(paths['result_csv'], mode='w', newline='', encoding='utf-8') as f:
        fieldnames = ['skenario', 'threshold', 'morph_radius', 'total', 'tp', 'tn', 'fp', 'fn', 'oa_pct', 'kappa', 'precision', 'recall', 'f1', 'iou']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            row_out = {k: r[k] for k in fieldnames}
            for col in ('oa_pct', 'kappa', 'precision', 'recall', 'f1', 'iou'):
                row_out[col] = round(row_out[col], 4)
            writer.writerow(row_out)

    # Simpan detail per titik ke CSV
    with open(paths['detail_csv'], mode='w', newline='', encoding='utf-8') as f:
        fieldnames = ['id_titik', 'lat', 'lon', 'ground_truth'] + [s[0] for s in scenarios] + ['catatan']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(detail_rows)

    _save_evaluation_figure(results, 'T=0.05 | Opening r=1 (Utama)', year, paths['eval_png'])

    print(f"\n[SUKSES] Tabel metrik akurasi tersimpan di: {paths['result_csv']}")
    print(f"[SUKSES] Detail prediksi per titik tersimpan di: {paths['detail_csv']}")
    print(f"[SUKSES] Gambar Confusion Matrix & perbandingan tersimpan di: {paths['eval_png']}")


def main():
    parser = argparse.ArgumentParser(description='Validasi Ground Truth & Uji Akurasi Segmentasi Pantai Parangtritis')
    parser.add_argument(
        'mode',
        choices=['generate', 'evaluate'],
        help="'generate' untuk membuat titik sampel acak; 'evaluate' untuk menghitung akurasi setelah CSV diisi."
    )
    parser.add_argument(
        '--year',
        type=int,
        default=DEFAULT_YEAR,
        help=f"Tahun citra yang diuji (default: {DEFAULT_YEAR}, contoh: --year 2016)."
    )
    parser.add_argument(
        '--n-per-class',
        type=int,
        default=DEFAULT_N_PER_CLASS,
        help=f"Jumlah titik sampel per kelas Darat/Laut saat generate (default: {DEFAULT_N_PER_CLASS}, total 2x)."
    )
    parser.add_argument(
        '--corridor-radius',
        type=int,
        default=DEFAULT_CORRIDOR_RADIUS,
        help=f"Radius koridor garis pantai dalam piksel 30m (default: {DEFAULT_CORRIDOR_RADIUS} = ±{DEFAULT_CORRIDOR_RADIUS * 30} m)."
    )
    args = parser.parse_args()

    if args.mode == 'generate':
        generate_samples(year=args.year, n_per_class=args.n_per_class, corridor_radius=args.corridor_radius)
    elif args.mode == 'evaluate':
        evaluate_samples(year=args.year)


if __name__ == '__main__':
    main()
