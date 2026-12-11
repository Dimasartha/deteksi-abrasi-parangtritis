"""
visualization.py: Pembuatan Peta HTML Interaktif (Folium/Leaflet) dan Output PNG Resolusi Tinggi
"""
import folium
from branca.element import Element
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from PIL import Image


def load_rgb_geotiff(geotiff_path):
    """Membaca GeoTIFF RGB (uint8) menjadi array NumPy (H, W, 3)."""
    with Image.open(geotiff_path) as img:
        return np.asarray(img.convert('RGB'))


def save_year_png(rgb_array, year, sensor_label, roi_bounds, output_path):
    """Menyimpan citra satelit True Color satu tahun ke format PNG dengan koordinat geografis."""
    fig, ax = plt.subplots(figsize=(9, 5), dpi=300)
    ax.imshow(rgb_array, extent=roi_bounds, interpolation='bicubic', aspect='equal')
    ax.set_title(
        f'Citra Satelit Pantai Parangtritis - Tahun {year}\n'
        f'({sensor_label} | Komposit Median RGB)',
        fontsize=11,
        fontweight='bold',
        pad=10,
    )
    ax.set_xlabel('Bujur (°BT)', fontsize=9)
    ax.set_ylabel('Lintang (°LS)', fontsize=9)
    ax.xaxis.set_major_formatter(mticker.FormatStrFormatter('%.3f'))
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter('%.3f'))
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)


def save_comparison_png(yearly_images, roi_bounds, output_path):
    """Menyimpan panel perbandingan seluruh citra satelit (1996 - 2026) dalam satu PNG."""
    n_items = len(yearly_images)
    ncols = 4
    nrows = (n_items + ncols - 1) // ncols

    fig, axes = plt.subplots(nrows, ncols, figsize=(16, 2.7 * nrows + 0.8), dpi=300)
    axes_flat = np.atleast_1d(axes).ravel()

    for idx, (year, sensor_label, rgb_array) in enumerate(yearly_images):
        ax = axes_flat[idx]
        ax.imshow(rgb_array, extent=roi_bounds, interpolation='bicubic', aspect='equal')
        ax.set_title(f'{year} — {sensor_label}', fontsize=9.5, fontweight='bold')
        ax.set_xticks([])
        ax.set_yticks([])

    for idx in range(n_items, len(axes_flat)):
        axes_flat[idx].axis('off')

    fig.suptitle(
        'Perkembangan Citra Satelit Pantai Parangtritis (1996 - 2026, Interval 5 Tahun)',
        fontsize=13,
        fontweight='bold',
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)


def create_interactive_map(center=(-8.0260, 110.3340), zoom=15):
    """Membuat kanvas peta Folium murni agar kontrol layer 100% interaktif di browser."""
    m = folium.Map(location=list(center), zoom_start=zoom, tiles=None, control_scale=True)

    folium.TileLayer(
        tiles='https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
        attr='Google',
        name='Google Hybrid (Basemap)',
        overlay=False,
        control=True,
        show=True,
        max_zoom=22,
    ).add_to(m)

    folium.TileLayer(
        tiles='https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
        attr='Google',
        name='Google Satellite (Basemap)',
        overlay=False,
        control=True,
        show=False,
        max_zoom=22,
    ).add_to(m)

    folium.TileLayer(
        tiles='OpenStreetMap',
        name='OpenStreetMap (Basemap)',
        overlay=False,
        control=True,
        show=False,
    ).add_to(m)

    folium.map.CustomPane('satellite_pane', z_index=250).add_to(m)
    folium.map.CustomPane('analysis_pane', z_index=450).add_to(m)
    return m


def add_ee_layer(m, ee_image, vis_params, name, show=False, pane='analysis_pane'):
    """Menambahkan layer Earth Engine ke peta Folium sebagai TileLayer interaktif."""
    map_id_dict = ee_image.getMapId(vis_params)
    folium.TileLayer(
        tiles=map_id_dict['tile_fetcher'].url_format,
        attr='Google Earth Engine',
        name=name,
        overlay=True,
        control=True,
        show=show,
        pane=pane,
        max_zoom=22,
    ).add_to(m)


def finalize_interactive_map(m, legend_title, legend_dict, output_html):
    """Menambahkan kontrol layer, legenda, dan perilaku bring-to-front lalu menyimpan HTML."""
    folium.LayerControl(position='topright', collapsed=False).add_to(m)

    items_html = ''.join(
        f'<div style="display:flex;align-items:center;margin:4px 0;">'
        f'<span style="display:inline-block;width:14px;height:14px;background:{color};'
        f'border:1px solid #444;margin-right:8px;flex-shrink:0;"></span>'
        f'<span>{label}</span></div>'
        for label, color in legend_dict.items()
    )
    legend_html = (
        '<div style="position:fixed;bottom:28px;left:16px;z-index:1000;'
        'background:rgba(255,255,255,0.92);padding:10px 14px;border-radius:6px;'
        'box-shadow:0 2px 6px rgba(0,0,0,0.28);font-family:Arial,sans-serif;font-size:12px;">'
        f'<div style="font-weight:bold;margin-bottom:6px;font-size:13px;">{legend_title}</div>'
        f'{items_html}'
        '<div style="margin-top:6px;color:#555;font-size:11px;">'
        'Centang layer di panel kanan untuk menampilkan/menyembunyikan citra.'
        '</div></div>'
    )
    m.get_root().html.add_child(Element(legend_html))

    # Pastikan kontrol layer bisa di-scroll rapi jika daftar layer panjang
    style_css = (
        '<style>'
        '.leaflet-control-layers-overlays { max-height: 72vh; overflow-y: auto; padding-right: 4px; }'
        '</style>'
    )
    m.get_root().header.add_child(Element(style_css))

    # Pastikan citra satelit yang baru dicentang tampil di atas citra satelit lain yang aktif
    map_var = m.get_name()
    bring_front_js = (
        '<script>'
        'window.addEventListener("load", function() {'
        f'  var mapObj = window["{map_var}"];'
        '  if (!mapObj) return;'
        '  mapObj.on("overlayadd", function(e) {'
        '    if (e.name && e.name.indexOf("Citra Satelit") === 0 && e.layer && e.layer.bringToFront) {'
        '      e.layer.bringToFront();'
        '    }'
        '  });'
        '});'
        '</script>'
    )
    m.get_root().html.add_child(Element(bring_front_js))
    m.save(output_html)


def save_trend_chart(stats_list, output_path):
    """
    Menyimpan grafik 2 panel profesional:
    - Panel Atas: Bar Chart Luas Abrasi vs Akresi per Periode (Nilai >= 0)
    - Panel Bawah: Bar Chart Perubahan Bersih (Net Shoreline Change) dengan warna dinamis
      (Hijau Tosca = Surplus Daratan, Merah = Defisit Daratan).
    Desain ini menghilangkan tumpang tindih garis dan angka di bawah batang.
    """
    from matplotlib.patches import Patch

    periodes = [s['periode'] for s in stats_list]
    abrasi_ha = [s['abrasi_ha'] for s in stats_list]
    akresi_ha = [s['akresi_ha'] for s in stats_list]
    net_ha = [s['net_change_ha'] for s in stats_list]

    x = np.arange(len(periodes))
    width = 0.35

    fig, (ax1, ax2) = plt.subplots(
        2, 1,
        figsize=(11, 7.8),
        dpi=300,
        sharex=True,
        gridspec_kw={'height_ratios': [1.3, 1.0]}
    )

    # -------------------------------------------------------------
    # PANEL 1 (ATAS): Luas Abrasi vs Akresi per Periode
    # -------------------------------------------------------------
    rects1 = ax1.bar(x - width/2, abrasi_ha, width, label='Abrasi (Erosi Pantai)',
                     color='#E53935', alpha=0.9, edgecolor='#B71C1C', linewidth=0.8)
    rects2 = ax1.bar(x + width/2, akresi_ha, width, label='Akresi (Sedimentasi)',
                     color='#00BCD4', alpha=0.9, edgecolor='#00838F', linewidth=0.8)

    ax1.set_ylabel('Luas Kejadian (Hektar / ha)', fontsize=9.5, fontweight='bold')
    ax1.grid(axis='y', linestyle='--', alpha=0.5)
    ax1.set_title(
        'Dinamika Fluktuasi Abrasi dan Akresi Pantai Parangtritis\n'
        '(1996 - 2026 | Interval 5 Tahun)',
        fontsize=12,
        fontweight='bold',
        pad=12,
    )
    ax1.legend(loc='upper right', frameon=True, fontsize=9)

    max_top = max(max(abrasi_ha), max(akresi_ha))
    ax1.set_ylim(0, max_top * 1.18)

    for rect in rects1:
        h = rect.get_height()
        if h > 0.01:
            ax1.annotate(f'{h:.2f}', xy=(rect.get_x() + rect.get_width() / 2, h),
                         xytext=(0, 3), textcoords="offset points",
                         ha='center', va='bottom', fontsize=8, color='#B71C1C', fontweight='bold')
        else:
            ax1.annotate('0.00', xy=(rect.get_x() + rect.get_width() / 2, 0),
                         xytext=(0, 3), textcoords="offset points",
                         ha='center', va='bottom', fontsize=7.5, color='#888')

    for rect in rects2:
        h = rect.get_height()
        if h > 0.01:
            ax1.annotate(f'{h:.2f}', xy=(rect.get_x() + rect.get_width() / 2, h),
                         xytext=(0, 3), textcoords="offset points",
                         ha='center', va='bottom', fontsize=8, color='#006064', fontweight='bold')

    # -------------------------------------------------------------
    # PANEL 2 (BAWAH): Perubahan Bersih Garis Pantai (Net Change)
    # -------------------------------------------------------------
    colors_net = ['#00897B' if val >= 0 else '#D32F2F' for val in net_ha]
    rects_net = ax2.bar(x, net_ha, width=0.45, color=colors_net, alpha=0.85, edgecolor='black', linewidth=0.6)

    ax2.axhline(0, color='black', linewidth=1.0, linestyle='-')
    ax2.set_ylabel('Perubahan Bersih (ha)\n[Akresi - Abrasi]', fontsize=9.5, fontweight='bold')
    ax2.set_xlabel('Periode Pengamatan (Interval 5 Tahunan)', fontsize=10, fontweight='bold', labelpad=10)
    ax2.set_xticks(x)
    ax2.set_xticklabels(periodes, fontsize=9.5, fontweight='bold')
    ax2.tick_params(axis='x', pad=8)
    ax2.grid(axis='y', linestyle='--', alpha=0.5)

    # Berikan batas bawah yang cukup luas (-3.6) agar label tidak menabrak sumbu X
    y_max_net = max(net_ha)
    ax2.set_ylim(-3.6, y_max_net * 1.25)

    for rect, val in zip(rects_net, net_ha):
        if val >= 0:
            ax2.annotate(f'+{val:.2f} ha', xy=(rect.get_x() + rect.get_width() / 2, val),
                         xytext=(0, 4), textcoords="offset points",
                         ha='center', va='bottom', fontsize=8.5, color='#004D40', fontweight='bold')
        else:
            ax2.annotate(f'{val:.2f} ha', xy=(rect.get_x() + rect.get_width() / 2, val),
                         xytext=(0, -5), textcoords="offset points",
                         ha='center', va='top', fontsize=8.5, color='#B71C1C', fontweight='bold')

    legend_elements = [
        Patch(facecolor='#00897B', edgecolor='black', label='Surplus Daratan (Akresi Dominan)'),
        Patch(facecolor='#D32F2F', edgecolor='black', label='Defisit Daratan (Abrasi Dominan)')
    ]
    ax2.legend(handles=legend_elements, loc='upper right', frameon=True, fontsize=8)

    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)


def load_geotiff_with_extent(geotiff_path, fallback_bounds=None, as_rgb=False):
    """Membaca GeoTIFF beserta batas koordinat WGS84 dari tag ModelTransformation (34264)."""
    with Image.open(geotiff_path) as img:
        tags = img.tag_v2
        width, height = img.size
        extent = fallback_bounds

        transform = tags.get(34264)
        if transform and len(transform) >= 8:
            dx = float(transform[0])
            x0 = float(transform[3])
            dy = float(transform[5])
            y0 = float(transform[7])
            lon_min, lon_max = sorted([x0, x0 + width * dx])
            lat_min, lat_max = sorted([y0, y0 + height * dy])
            extent = (lon_min, lon_max, lat_min, lat_max)
        else:
            scale = tags.get(33550)
            tie = tags.get(33922)
            if scale and tie and len(scale) >= 2 and len(tie) >= 5:
                dx, dy = float(scale[0]), float(scale[1])
                x0, y0 = float(tie[3]), float(tie[4])
                extent = (x0, x0 + width * dx, y0 - height * dy, y0)

        arr = np.asarray(img.convert('RGB')) if as_rgb else np.asarray(img)
    return arr, extent


def _mask_to_rgba(binary_mask, rgb_hex, alpha=0.78):
    """Mengonversi mask biner (0/1) menjadi layer RGBA transparan untuk overlay peta."""
    from matplotlib.colors import to_rgb

    r, g, b = to_rgb(rgb_hex)
    rgba = np.zeros((*binary_mask.shape, 4), dtype=np.float32)
    active = binary_mask > 0
    rgba[active, 0] = r
    rgba[active, 1] = g
    rgba[active, 2] = b
    rgba[active, 3] = alpha
    return rgba


def _draw_scale_bar(ax, lon_start, lat_pos, length_m=500, ref_lat=-8.026):
    """Menggambar scale bar kartografi hitam-putih dalam satuan meter (WGS84)."""
    from matplotlib.patches import Rectangle

    meters_per_deg_lon = 111320.0 * np.cos(np.radians(ref_lat))
    total_deg = length_m / meters_per_deg_lon
    half_deg = total_deg / 2.0
    bar_h = 0.00023

    # Latar belakang kotak putih semi-transparan agar kontras di atas laut
    pad_x = 0.00042
    pad_y_bot = 0.00020
    pad_y_top = 0.00050
    ax.add_patch(
        Rectangle(
            (lon_start - pad_x, lat_pos - pad_y_bot),
            total_deg + 2 * pad_x,
            bar_h + pad_y_bot + pad_y_top,
            facecolor='white',
            edgecolor='#333333',
            linewidth=0.7,
            alpha=0.92,
            zorder=8,
        )
    )
    ax.add_patch(
        Rectangle((lon_start, lat_pos), half_deg, bar_h, facecolor='#111111', edgecolor='#111111', linewidth=0.7, zorder=9)
    )
    ax.add_patch(
        Rectangle((lon_start + half_deg, lat_pos), half_deg, bar_h, facecolor='white', edgecolor='#111111', linewidth=0.7, zorder=9)
    )

    label_y = lat_pos + bar_h + 0.00010
    ax.text(lon_start, label_y, '0', fontsize=7.6, fontweight='bold', color='#111111', ha='center', va='bottom', zorder=10)
    ax.text(lon_start + half_deg, label_y, f'{length_m // 2}', fontsize=7.6, fontweight='bold', color='#111111', ha='center', va='bottom', zorder=10)
    ax.text(lon_start + total_deg, label_y, f'{length_m} m', fontsize=7.6, fontweight='bold', color='#111111', ha='center', va='bottom', zorder=10)


def _draw_north_arrow(ax, x_frac=0.962, y_frac=0.875):
    """Menggambar panah utara (N) kartografi dalam kotak ringkas di sudut kanan atas."""
    from matplotlib.patches import FancyBboxPatch

    box = FancyBboxPatch(
        (x_frac - 0.025, y_frac - 0.095),
        0.050,
        0.165,
        boxstyle='round,pad=0.008',
        transform=ax.transAxes,
        facecolor='white',
        edgecolor='#333333',
        linewidth=0.8,
        alpha=0.92,
        zorder=8,
    )
    ax.add_patch(box)
    ax.annotate(
        '',
        xy=(x_frac, y_frac + 0.032),
        xytext=(x_frac, y_frac - 0.072),
        xycoords='axes fraction',
        textcoords='axes fraction',
        arrowprops=dict(arrowstyle='-|>,head_length=0.55,head_width=0.35', facecolor='#111111', edgecolor='#111111', lw=1.6),
        zorder=10,
    )
    ax.text(
        x_frac,
        y_frac + 0.038,
        'U',
        transform=ax.transAxes,
        ha='center',
        va='bottom',
        fontsize=9.5,
        fontweight='bold',
        color='#111111',
        zorder=10,
    )


def save_static_dynamics_map(
    rgb_tif_path,
    abrasi_tif_path,
    akresi_tif_path,
    roi_bounds,
    output_path,
    abrasi_ha=6.46,
    akresi_ha=15.38,
    net_ha=8.91,
    bg_label='Sentinel-2 SR 2026 (10 m)',
):
    """
    Membuat peta statis kartografi 3 panel beresolusi cetak (300 DPI) untuk publikasi paper:
      (a) Jejak Abrasi Kumulatif 30 Tahun (1996-2026)
      (b) Jejak Akresi Kumulatif 30 Tahun (1996-2026)
      (c) Peta Gabungan Dinamika Pesisir 1996-2026 dengan grid WGS84, skala jarak, panah utara, & legenda
    """
    from matplotlib.gridspec import GridSpec
    from matplotlib.patches import Patch

    rgb_arr, rgb_extent = load_geotiff_with_extent(rgb_tif_path, fallback_bounds=roi_bounds, as_rgb=True)
    abr_arr, abr_extent = load_geotiff_with_extent(abrasi_tif_path, fallback_bounds=roi_bounds, as_rgb=False)
    akr_arr, akr_extent = load_geotiff_with_extent(akresi_tif_path, fallback_bounds=roi_bounds, as_rgb=False)

    abr_mask = abr_arr > 0
    akr_mask = akr_arr > 0
    akr_only_mask = akr_mask & (~abr_mask)
    cyclic_mask = abr_mask & akr_mask
    abr_only_mask = abr_mask & (~akr_mask)

    lon_min, lon_max, lat_min, lat_max = roi_bounds
    mean_lat = (lat_min + lat_max) / 2.0
    geo_aspect = 1.0 / np.cos(np.radians(mean_lat))

    color_abrasi = '#FF1744'
    color_akresi = '#00E5FF'
    color_abrasi_edge = '#B71C1C'
    color_akresi_edge = '#006064'

    fig = plt.figure(figsize=(13.4, 10.9), dpi=300)
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 2.12], hspace=0.25, wspace=0.07)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, :])

    def _format_geo_axes(ax, show_xlabel=True, show_ylabel=True, tick_size=8.0):
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.set_aspect(geo_aspect)
        ax.set_xticks(np.arange(110.325, 110.346, 0.005))
        ax.set_yticks(np.arange(-8.030, -8.020, 0.002))
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:.3f}°BT'))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f'{abs(y):.3f}°LS'))
        ax.tick_params(labelsize=tick_size)
        ax.grid(True, linestyle=':', linewidth=0.55, color='white', alpha=0.55, zorder=6)
        if show_xlabel:
            ax.set_xlabel('Bujur (WGS84 / EPSG:4326)', fontsize=9.5, fontweight='bold', labelpad=6)
        if show_ylabel:
            ax.set_ylabel('Lintang', fontsize=9.5, fontweight='bold', labelpad=5)
        else:
            ax.set_yticklabels([])

    # Panel (a): Jejak Abrasi Kumulatif 1996-2026
    ax_a.imshow(rgb_arr, extent=rgb_extent, interpolation='bicubic', zorder=1)
    ax_a.imshow(_mask_to_rgba(abr_mask, color_abrasi, alpha=0.84), extent=abr_extent, interpolation='nearest', zorder=3)
    ax_a.set_title(
        f'(a) Jejak Abrasi Kumulatif 1996–2026\nTotal Luas = {abrasi_ha:.2f} ha ({int(abr_mask.sum())} piksel Landsat 30 m)',
        fontsize=10.2,
        fontweight='bold',
        pad=8,
    )
    _format_geo_axes(ax_a, show_xlabel=False, show_ylabel=True, tick_size=7.6)

    # Panel (b): Jejak Akresi Kumulatif 1996-2026
    ax_b.imshow(rgb_arr, extent=rgb_extent, interpolation='bicubic', zorder=1)
    ax_b.imshow(_mask_to_rgba(akr_mask, color_akresi, alpha=0.75), extent=akr_extent, interpolation='nearest', zorder=3)
    ax_b.set_title(
        f'(b) Jejak Akresi Kumulatif 1996–2026\nTotal Luas = {akresi_ha:.2f} ha ({int(akr_mask.sum())} piksel Landsat 30 m)',
        fontsize=10.2,
        fontweight='bold',
        pad=8,
    )
    _format_geo_axes(ax_b, show_xlabel=False, show_ylabel=False, tick_size=7.6)

    # Panel (c): Peta Utama Gabungan Dinamika Pesisir 30 Tahun
    ax_c.imshow(rgb_arr, extent=rgb_extent, interpolation='bicubic', zorder=1)
    ax_c.imshow(_mask_to_rgba(akr_only_mask, color_akresi, alpha=0.72), extent=akr_extent, interpolation='nearest', zorder=3)
    ax_c.imshow(_mask_to_rgba(abr_mask, color_abrasi, alpha=0.86), extent=abr_extent, interpolation='nearest', zorder=4)

    ax_c.set_title(
        f'(c) Peta Sebaran Spasial Zona Dinamika Pesisir Pantai Parangtritis (1996–2026)\n'
        f'Perubahan Kumulatif Bersih = +{net_ha:.2f} ha | Latar: {bg_label}',
        fontsize=11.0,
        fontweight='bold',
        pad=9,
    )
    _format_geo_axes(ax_c, show_xlabel=True, show_ylabel=True, tick_size=8.6)

    # Anotasi geografis halus di area laut kosong (tengah-bawah, bebas legenda)
    ax_c.text(
        110.3335,
        -8.0297,
        'SAMUDRA HINDIA',
        fontsize=9.5,
        fontweight='bold',
        fontstyle='italic',
        color='white',
        alpha=0.84,
        ha='center',
        va='center',
        zorder=7,
    )

    # Scale bar di sudut kiri bawah (area laut kosong) & Panah Utara di sudut kanan atas
    _draw_scale_bar(ax_c, lon_start=110.3238, lat_pos=-8.0305, length_m=500, ref_lat=mean_lat)
    _draw_north_arrow(ax_c, x_frac=0.962, y_frac=0.875)

    # Legenda lengkap di sudut kiri bawah (di atas scale bar dengan spasi aman)
    legend_handles = []
    if abr_only_mask.any():
        legend_handles.append(
            Patch(facecolor=color_abrasi, edgecolor=color_abrasi_edge, alpha=0.86, label=f'Abrasi Kumulatif ({abrasi_ha:.2f} ha)')
        )
    elif cyclic_mask.any():
        legend_handles.append(
            Patch(
                facecolor=color_abrasi,
                edgecolor=color_abrasi_edge,
                alpha=0.86,
                label=f'Zona Abrasi–Akresi Siklikal / Pernah Terabrasi ({abrasi_ha:.2f} ha)',
            )
        )
    legend_handles.append(
        Patch(
            facecolor=color_akresi,
            edgecolor=color_akresi_edge,
            alpha=0.76,
            label=f'Akresi Murni Tanpa Abrasi ({net_ha:.2f} ha | Total Akresi: {akresi_ha:.2f} ha)',
        )
    )
    ax_c.legend(
        handles=legend_handles,
        loc='lower left',
        bbox_to_anchor=(0.015, 0.165),
        frameon=True,
        facecolor='white',
        edgecolor='#333333',
        framealpha=0.93,
        fontsize=8.2,
        title='Legenda Perubahan Garis Pantai (MNDWI + Opening)',
        title_fontsize=8.4,
    )

    fig.suptitle(
        'Peta Spasial Abrasi dan Akresi Kumulatif Pantai Parangtritis (1996–2026)\n'
        'Analisis Deret Waktu Landsat 5/7/8/9 (30 m) — Segmen ROI ±2,6 km',
        fontsize=13.0,
        fontweight='bold',
        y=0.972,
    )
    fig.subplots_adjust(left=0.075, right=0.985, top=0.872, bottom=0.055)
    fig.savefig(output_path, dpi=300, bbox_inches='tight', pad_inches=0.14)
    plt.close(fig)




