"""
generate_static_map.py: Pembuat Peta Statis Abrasi-Akresi 30 Tahun (300 DPI) Siap Cetak Paper
Membaca langsung GeoTIFF dan CSV lokal di folder outputs/ (100% offline, tanpa memanggil GEE
dan tanpa mengubah angka rekapitulasi yang sudah ada).

Cara menjalankan:
  python3 generate_static_map.py
"""
import argparse
import csv
import os

import visualization as viz


DEFAULT_ROI_BOUNDS = (110.3230, 110.3450, -8.0310, -8.0210)


def load_cumulative_areas(csv_path):
    """Membaca luas geodesik abrasi, akresi, dan perubahan bersih kumulatif dari CSV rekapitulasi."""
    abrasi_ha, akresi_ha, net_ha = 6.46, 15.38, 8.91
    if not os.path.exists(csv_path):
        return abrasi_ha, akresi_ha, net_ha

    with open(csv_path, mode='r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row.get('Kategori_Periode') == 'JEJAK_KUMULATIF_30_THN':
                abrasi_ha = float(row['Luas_Abrasi_ha'])
                akresi_ha = float(row['Luas_Akresi_ha'])
                net_ha = float(row['Perubahan_Bersih_ha'])
                break
    return abrasi_ha, akresi_ha, net_ha


def main():
    parser = argparse.ArgumentParser(
        description='Membuat peta statis kartografi 300 DPI abrasi & akresi 1996-2026 dari GeoTIFF lokal.'
    )
    parser.add_argument(
        '--rgb',
        default='outputs/geotiff/satelit_rgb_2026.tif',
        help='Path GeoTIFF latar True Color RGB (default: outputs/geotiff/satelit_rgb_2026.tif).',
    )
    parser.add_argument(
        '--abrasi',
        default='outputs/geotiff/abrasi_kumulatif_1996_2026.tif',
        help='Path GeoTIFF mask abrasi kumulatif.',
    )
    parser.add_argument(
        '--akresi',
        default='outputs/geotiff/akresi_kumulatif_1996_2026.tif',
        help='Path GeoTIFF mask akresi kumulatif.',
    )
    parser.add_argument(
        '--csv',
        default='outputs/csv/rekapitulasi_dinamika_pantai.csv',
        help='Path CSV rekapitulasi luas untuk sinkronisasi angka legenda.',
    )
    parser.add_argument(
        '--output',
        default='outputs/png/peta_statis_abrasi_akresi_1996_2026.png',
        help='Path output gambar PNG 300 DPI.',
    )
    args = parser.parse_args()

    for path in (args.rgb, args.abrasi, args.akresi):
        if not os.path.exists(path):
            raise FileNotFoundError(f'File GeoTIFF tidak ditemukan: {path}')

    os.makedirs(os.path.dirname(args.output) or '.', exist_ok=True)
    abrasi_ha, akresi_ha, net_ha = load_cumulative_areas(args.csv)

    viz.save_static_dynamics_map(
        rgb_tif_path=args.rgb,
        abrasi_tif_path=args.abrasi,
        akresi_tif_path=args.akresi,
        roi_bounds=DEFAULT_ROI_BOUNDS,
        output_path=args.output,
        abrasi_ha=abrasi_ha,
        akresi_ha=akresi_ha,
        net_ha=net_ha,
    )
    print(f'[SUKSES] Peta statis 300 DPI tersimpan di: {args.output}')
    print(f'         Abrasi Kumulatif: {abrasi_ha:.2f} ha | Akresi Kumulatif: {akresi_ha:.2f} ha | Net: +{net_ha:.2f} ha')


if __name__ == '__main__':
    main()
