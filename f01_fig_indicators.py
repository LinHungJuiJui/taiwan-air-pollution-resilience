# -*- coding: utf-8 -*-
"""
f01_fig_indicators.py — Results 3.1 'Resilience Indicators and Weighting' 主圖

版面：上兩列 = 九個指標 500 m 原始值地圖（列 1：減少交通排放 5 項；列 2：降低濃度 2 項 +
      減少暴露 2 項 + 共用圖例格）；下列 = CRITIC-M 權重橫條 + 四種替代權重算法標記（敏感度）。
地圖配色：原始值高 → 有利韌性者用藍階，原始值高 → 不利韌性者用紅階；各圖自適應 p2–p98。
輸出：output/figures/fig_indicators_weights.png / .pdf
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from config import *

plt.rcParams.update({
    'font.family': 'Arial', 'font.size': 8.5, 'axes.edgecolor': AXIS, 'axes.linewidth': 0.6,
    'text.color': INK, 'axes.labelcolor': INK2, 'savefig.dpi': 300, 'pdf.fonttype': 42,
})
CM_BLUE = LinearSegmentedColormap.from_list('jblue', [J_NEUT] + J_BLUE5)
CM_RED  = LinearSegmentedColormap.from_list('jred',  [J_NEUT, '#d8bdbc', J_RED, '#7e3f44'])

# 地圖標題（地圖顯示原始值；emission 顯示 2024 基線排放量）與原始值方向（高值是否不利韌性）
MAP_TITLE = {
    'bus': 'Bus stop density', 'walk': 'Sidewalk coverage', 'bike': 'Cycling lane density',
    'slope': 'Terrain slope', 'emission': 'Road-transport PM$_{2.5}$\n(2024 baseline)',
    'height': 'Surface height', 'ndvi': 'Vegetation greenness', 'vulnerable': 'Facility exposure',
    'popden': 'Population density',
}
RAW_NEG = {'slope', 'height', 'vulnerable', 'popden'}       # 原始值高 → 不利（emission 圖為淨減量，正向）
BAR_LABEL = {'bus': 'Bus stop density', 'walk': 'Sidewalk coverage', 'bike': 'Cycling lane density',
             'slope': 'Terrain slope', 'emission': 'Emission reduction',
             'height': 'Surface height', 'ndvi': 'Vegetation greenness',
             'vulnerable': 'Facility exposure', 'popden': 'Population density'}
SCHEME_STYLE = [('critic_m13', 'CRITIC-M with correlation term', 'X', '#dfa64e'),
                ('critic', 'Original CRITIC', 'o', '#b06a43')]


def build_raster(sg):
    """500 m 原生解析度 raster 器：回傳 (grid_fn, extent)。"""
    m = sg[sg['main_island']]
    x0, x1 = m['x'].min() - 250, m['x'].max() + 250
    y0, y1 = m['y'].min() - 250, m['y'].max() + 250
    nx, ny = int(round((x1 - x0) / 500)), int(round((y1 - y0) / 500))
    ix = ((m['x'] - x0) / 500).astype(int).clip(0, nx - 1)
    iy = ((m['y'] - y0) / 500).astype(int).clip(0, ny - 1)

    def grid(vals):
        r = np.full((ny, nx), np.nan)
        r[ny - 1 - iy.values, ix.values] = vals.reindex(m.index).values
        return r
    return grid, (x0, x1, y0, y1), m.index


def county_borders():
    t = gpd.read_file(TOWN_SHP).to_crs(3826)
    t['COUNTYNAME'] = t['COUNTYNAME'].map(norm)
    t = t[~t['COUNTYNAME'].isin(['澎湖縣', '金門縣', '連江縣'])]
    return t.dissolve('COUNTYNAME').boundary


def style(ax, extent):
    pad = 0.035
    dx, dy = extent[1] - extent[0], extent[3] - extent[2]
    ax.set_xlim(extent[0] - pad * dx, extent[1] + pad * dx)
    ax.set_ylim(extent[2] - pad * dy, extent[3] + pad * dy)
    ax.set_facecolor('#fbfaf8')
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color(AXIS); s.set_linewidth(0.5)


def main():
    sg = pd.read_parquet(SCORES_GRID)[['county', 'x', 'y', 'main_island']]
    raw = pd.read_parquet(DAT / 'indicators_raw.parquet')
    W = pd.read_csv(DAT / 'weights_schemes.csv', index_col=0)
    grid, extent, midx = build_raster(sg)
    borders = county_borders()

    # 兩排版面：列 1 = 減排 5 張 + 降濃度 2 張；列 2 = 減暴露 2 張 + (j) 權重
    T2 = {'bus': 'Bus stop density', 'walk': 'Sidewalk coverage', 'bike': 'Cycling lanes',
          'slope': 'Terrain slope', 'emission': 'Emission reduction', 'height': 'Surface height',
          'ndvi': 'Greenness (NDVI)', 'vulnerable': 'Facility exposure', 'popden': 'Population density'}
    UNIT = {'slope': '°', 'height': 'm', 'emission': 'g yr$^{-1}$'}
    fig = plt.figure(figsize=(7.2, 4.8))
    gs = fig.add_gridspec(2, 7, hspace=0.16, wspace=0.07,
                          left=0.012, right=0.988, top=0.895, bottom=0.075)
    row1 = ['bus', 'walk', 'bike', 'slope', 'emission', 'height', 'ndvi']
    slots = [(0, i) for i in range(7)] + [(1, 0), (1, 1)]
    for (r, c), k, letter in zip(slots, row1 + ['vulnerable', 'popden'], 'abcdefghi'):
        ax = fig.add_subplot(gs[r, c])
        v = raw[f'raw_{k}']
        if k == 'ndvi':
            v = v - 1.0            # 原檔為 NDVI+1 平移值（range 0–1.92），顯示時還原
        lo_, hi_ = np.nanpercentile(v.reindex(midx), [2, 98])
        if k == 'popden' or lo_ < 0.02 * hi_:
            lo_ = 0.0              # 近零下界直接從 0 起算（含 (i) popden）
        im = ax.imshow(grid(v), cmap=CM_RED if k in RAW_NEG else CM_BLUE,
                       vmin=lo_, vmax=hi_, extent=extent, interpolation='nearest')
        borders.plot(ax=ax, color='#b4b1aa', linewidth=0.3, zorder=3)
        style(ax, extent)
        sgn = ' (+)' if SIGN[k] > 0 else ' (−)'
        ax.set_title(f'({letter}) {T2[k]}{sgn}', loc='left', fontsize=5.4,
                     color=INK, fontweight='bold', pad=2.0)
        cax = ax.inset_axes([0.55, 0.05, 0.40, 0.028])
        cb = fig.colorbar(im, cax=cax, orientation='horizontal')
        cb.set_ticks([lo_, hi_])
        cb.ax.set_xticklabels([f'{lo_:.3g}', f'{hi_:.3g}'], fontsize=4.3, color=INK2)
        tl = cb.ax.get_xticklabels()
        tl[0].set_ha('left'); tl[-1].set_ha('right')
        cb.outline.set_linewidth(0.3)
        cax.tick_params(length=1.2, pad=0.8)
        if k in UNIT:
            cax.set_title(UNIT[k], fontsize=4.6, color=INK2, pad=1.0)

    # (j) 權重：第二排右側
    axw = fig.add_subplot(gs[1, 2:])
    p = axw.get_position()
    axw.set_position([p.x0 + 0.135, p.y0 + 0.018, p.width - 0.135, p.y1 - p.y0 - 0.018])  # 軸頂=格頂，標題與 (h)(i) 同高
    order = W['critic_m'].sort_values().index
    ypos = np.arange(len(order))
    hbar = axw.barh(ypos, W.loc[order, 'critic_m'], 0.58, color=J_BLUE5[2], label='CRITIC-M (main)')
    handles = [hbar]
    for key, lab, mk, col in SCHEME_STYLE:
        h, = axw.plot(W.loc[order, key], ypos, mk, color=col, markersize=4.0,
                      markerfacecolor='none', markeredgewidth=1.0,
                      linestyle='none', label=lab, zorder=5)
        handles.append(h)
    for y0, k in zip(ypos, order):
        axw.text(W.loc[k, 'critic_m'] + 0.004, y0 + 0.38, f"{W.loc[k, 'critic_m']:.3f}",
                 fontsize=5.0, va='center', color=INK2, zorder=6)
    axw.set_yticks(ypos, [BAR_LABEL[k].replace('\n', ' ') for k in order], fontsize=5.6)
    axw.set_xlabel('Indicator weight', fontsize=6.2, labelpad=1.5)
    axw.tick_params(labelsize=5.6)
    axw.xaxis.grid(True, color='#e5e2dc', linewidth=0.5); axw.set_axisbelow(True)
    axw.spines[['top', 'right']].set_visible(False)
    axw.set_xlim(0, float(W[['critic_m', 'critic_m13', 'critic']].values.max()) * 1.14)
    axw.legend(handles=handles, fontsize=5.4, loc='lower right', frameon=False,
               handlelength=1.3, labelspacing=0.35)       # 主方法排第一
    axw.set_title('(j) Indicator weights: CRITIC-M and alternatives',
                  loc='left', fontsize=5.4, fontweight='bold', color=INK, pad=2.0)

    # capacity 分組標題（粗斜體，貼近子圖標題）
    def cap_label(r, c, text):
        pos = fig.axes[0].get_gridspec()[r, c].get_position(fig)
        fig.text(pos.x0, pos.y1 + 0.026, text, fontsize=6.6, color=INK,
                 fontweight='bold', style='italic', va='bottom')
    cap_label(0, 0, 'Capacity to decrease traffic-related emissions')
    cap_label(0, 5, 'Capacity to decrease concentrations')
    cap_label(1, 0, 'Capacity to decrease exposure')

    for ext in ('png', 'pdf'):
        fig.savefig(FIG / f'fig_indicators_weights.{ext}')
    plt.close(fig)
    print('written:', FIG / 'fig_indicators_weights.png')


if __name__ == '__main__':
    main()
