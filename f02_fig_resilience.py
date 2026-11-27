# -*- coding: utf-8 -*-
"""
f02_fig_resilience.py — Results 3.2 / 3.3 兩張主圖（2024 Baseline / 2050 REF / 2050 BEV 架構）

設定對應（§2.2.2）：
  2050 BEV = R2050_corr_official（電動化政策 + 電網轉型 + 電廠層 + 人口推估）
  2050 REF = R2050_corr_noelec （2050 車隊規模與人口，EV 滲透凍結 2024，無額外 EV 用電）
  ΔR_transition = BEV2050 − 2024；ΔR_policy = BEV2050 − REF2050（= 道路 + 電廠，逐單元可加）

fig_R_transition（Fig.3，§3.2）：(a) R 2024、(b) R 2050 BEV、(c) ΔR_transition（鄉鎮）、
                                 (d) 人口加權平均 R 逐年軌跡
fig_policy_effect（Fig.4，§3.3）：(a) 道路貢獻、(b) 電廠貢獻（細尺度+電廠標記）、
                                  (c) 淨政策效果（ΔR<0 鄉鎮框線）
輸出：output/figures/fig_R_transition.{png,pdf}、fig_policy_effect.{png,pdf}
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, BoundaryNorm, TwoSlopeNorm, Normalize
from matplotlib.lines import Line2D
from shapely.geometry import box
from config import *
from f01_fig_indicators import build_raster, county_borders

GAS_CONVERTED = ['協和發電廠', '興達發電廠', '台中發電廠', '大林發電廠']
FLEET_2050 = ['大潭發電廠', '通霄發電廠', '協和發電廠', '興達發電廠', '台中發電廠', '大林發電廠']
R_CLASS_BREAKS = [0.0, 0.6, 0.7, 0.8, 0.9, 1.0]
DIV_J = LinearSegmentedColormap.from_list('divj', [
    (0.00, '#8d4a4e'), (0.18, J_RED), (0.42, '#ddbfbd'), (0.50, J_NEUT),
    (0.56, J_BLUE5[0]), (0.70, J_BLUE5[2]), (0.85, J_BLUE5[3]), (1.00, J_NAVY)])
CM_LOSS = LinearSegmentedColormap.from_list('redj', [J_RED, J_NEUT])


def frame(ax, title, extent, pad=0.035):
    x0, x1, y0, y1 = extent
    dx, dy = (x1 - x0) * pad, (y1 - y0) * pad
    ax.set_xlim(x0 - dx, x1 + dx); ax.set_ylim(y0 - dy, y1 + dy)
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor(AXIS); s.set_linewidth(0.6)
    ax.set_facecolor('#f2f2ef')
    ax.set_title(title, loc='left', fontsize=7.4, fontweight='bold', pad=3, color=INK)


def add_north(ax, x=0.08, y=0.97):
    ax.annotate('N', xy=(x, y), xycoords='axes fraction', ha='center', va='top',
                fontsize=7, fontweight='bold', color=INK)
    ax.annotate('', xy=(x, y - 0.015), xytext=(x, y - 0.085), xycoords='axes fraction',
                textcoords='axes fraction', arrowprops=dict(arrowstyle='-|>', color=INK, lw=0.8))


def add_scalebar(ax, km=50):
    import matplotlib.patches as mpatches
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    L, sx, sy, h = km * 1e3, x0 + 0.05 * (x1 - x0), y0 + 0.038 * (y1 - y0), 0.012 * (y1 - y0)
    for i, c in enumerate([INK, 'white']):
        ax.add_patch(mpatches.Rectangle((sx + i * L / 2, sy), L / 2, h, facecolor=c,
                                        edgecolor=INK, linewidth=0.5, zorder=6))
    for v, t in [(0, '0'), (km // 2, f'{km // 2}'), (km, f'{km} km')]:
        ax.text(sx + v * 1e3, sy - h * 0.8, t, ha='center' if v < km else 'left', va='top',
                fontsize=5.5, color=INK2, zorder=6)


def hcbar(fig, ax, mappable, label, ticks=None):
    cax = ax.inset_axes([0.04, -0.115, 0.92, 0.042])    # 貼在地圖正下方，跟著等比後的軸移動
    cb = fig.colorbar(mappable, cax=cax, orientation='horizontal', ticks=ticks)
    cb.set_label(label, fontsize=7)
    cb.ax.tick_params(labelsize=6)
    cb.outline.set_linewidth(0.5)
    return cb


def load_all():
    sg = pd.read_parquet(SCORES_GRID)
    grid, extent, midx = build_raster(sg[['county', 'x', 'y', 'main_island']])
    t = gpd.read_file(INP / 'grid' / 'township_scores.gpkg').to_crs(3826)
    t = gpd.clip(t, box(extent[0], extent[2], extent[1], extent[3]))
    t['dR_trans'] = t['R2050_corr_official'] - t['R2024_corr_official']
    t['dR_road'] = t['R2050_corr'] - t['R2050_corr_noelec']
    t['dR_policy'] = t['R2050_corr_official'] - t['R2050_corr_noelec']
    t['dR_power'] = t['dR_policy'] - t['dR_road']
    return sg, grid, extent, t


# ------------------------------------------------------------------ Fig.3 轉型
def county_study_panel(ax, extent):
    """(a) 研究區縣市圖：縣 / 市不同底色 + 英文名標註。"""
    towns = gpd.read_file(TOWN_SHP).to_crs(3826)
    towns['COUNTYNAME'] = towns['COUNTYNAME'].map(norm)
    towns = towns[~towns['COUNTYNAME'].isin(['澎湖縣', '金門縣', '連江縣'])]
    cty = towns.dissolve('COUNTYNAME')
    cty = gpd.clip(cty, box(extent[0], extent[2], extent[1], extent[3]))
    en = pd.read_csv(INP / 'grid' / 'county_scores.csv').set_index('county')['county_en']
    amb = {'新竹市': 'Hsinchu City', '新竹縣': 'Hsinchu County',
           '嘉義市': 'Chiayi City', '嘉義縣': 'Chiayi County'}   # 與同名縣市區辨
    cty['en'] = [amb.get(i, en.get(i, i).replace(' City', '').replace(' County', ''))
                 for i in cty.index]
    cty['is_city'] = [i.endswith('市') for i in cty.index]
    cty[cty['is_city']].plot(ax=ax, color='#9cb1cb', edgecolor='white', linewidth=0.6, zorder=2)
    cty[~cty['is_city']].plot(ax=ax, color='#e7e3da', edgecolor='white', linewidth=0.6, zorder=2)
    offs = {'Keelung': (13, 5), 'Hsinchu City': (-26, -1), 'Chiayi City': (-14, -3),
            'Chiayi County': (14, -2), 'New Taipei': (6, -14), 'Taipei': (0, 2)}
    for i, r in cty.iterrows():
        pt = r.geometry.representative_point()
        dx, dy = offs.get(r['en'], (0, 0))
        ax.annotate(r['en'], (pt.x, pt.y), textcoords='offset points', xytext=(dx, dy),
                    ha='center', va='center', fontsize=5.4, color=INK, fontweight='bold', zorder=5)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor='#9cb1cb', edgecolor='white', label='City'),
                       Patch(facecolor='#e7e3da', edgecolor='white', label='County')],
              fontsize=5.8, loc='lower right', frameon=False, handlelength=1.1, borderaxespad=0.3)
    frame(ax, '(a) Study area', extent)
    ax.set_anchor('N')          # 跨兩列：靠頂對齊 (b)–(d)，底部讓給 (e)
    add_scalebar(ax); add_north(ax)


def fig_transition(sg, grid, extent, t):
    fig = plt.figure(figsize=(7.2, 6.2))
    gs = fig.add_gridspec(2, 4, width_ratios=[2.55, 1, 1, 1], height_ratios=[2.05, 1.55],
                          hspace=0.28, wspace=0.10,
                          left=0.012, right=0.985, top=0.945, bottom=0.075)
    cmap_r, nrm_r = ListedColormap(J_BLUE5), BoundaryNorm(R_CLASS_BREAKS, 5)
    cbd = county_borders()

    county_study_panel(fig.add_subplot(gs[:, 0]), extent)

    for i, (col, title) in enumerate([('R2024_corr_official', '(b) Resilience score, 2024'),
                                      ('R2050_corr_official', '(c) Resilience score, 2050')]):
        ax = fig.add_subplot(gs[0, i + 1])
        im = ax.imshow(grid(sg[col]), cmap=cmap_r, norm=nrm_r, extent=extent,
                       interpolation='nearest', zorder=2)
        cbd.plot(ax=ax, color='white', linewidth=0.3, zorder=3)
        frame(ax, title, extent)
        ax.set_anchor('N')
        hcbar(fig, ax, im, 'Resilience score (R)', ticks=R_CLASS_BREAKS)

    ax = fig.add_subplot(gs[0, 3])
    v = np.nanpercentile(np.abs(t['dR_trans']), 99)
    nm = TwoSlopeNorm(0, -v, v)
    t.plot(column='dR_trans', cmap=DIV_J, norm=nm, ax=ax, edgecolor='white', linewidth=0.15,
           missing_kwds={'color': '#e6e6e6'}, zorder=2)
    cbd.plot(ax=ax, color='#9b9a92', linewidth=0.4, zorder=3)
    frame(ax, '(d) Change, 2024–2050', extent)
    ax.set_anchor('N')
    hcbar(fig, ax, plt.cm.ScalarMappable(cmap=DIV_J, norm=nm), 'ΔR')

    # (e) 人口加權平均 R 軌跡（2024 固定人口權重；水準值 + 貢獻分層）
    ax = fig.add_subplot(gs[1, 1:])
    pos = ax.get_position()
    ax.set_position([pos.x0 + 0.042, pos.y0 + 0.028, pos.width - 0.042, pos.height + 0.016])   # 右移避開 (a)；底抬高、頂上延，減少上下留白
    tr = pd.read_csv(INP / 'grid' / 'trend_mean_R.csv')
    d = tr[tr['variant'] == 'official'].sort_values('year')
    mk = [2024, 2030, 2035, 2040, 2045, 2050]
    yr = d['year'].values
    y0 = float(d[d['year'] == 2024]['popw_mean_R'].iloc[0])
    lv_e = d['popw_mean_R_2024pop'].values                     # 基線 + 電動化/電網（人口凍結 2024）
    lv_t = d['popw_mean_R'].values                             # + 人口推估 = 總水準
    ax.fill_between(yr, y0, lv_e, color='#6e85a7', alpha=0.85, label='Electrification + grid', zorder=2)
    ax.fill_between(yr, lv_e, lv_t, color='#d8d5cf', label='Projected population change', zorder=2)
    ax.plot(yr, lv_t, color=J_NAVY, linewidth=1.4, label='Total', zorder=4)
    ax.axhline(y0, color=AXIS, linewidth=0.6, zorder=1)
    m = d['year'].isin(mk).values
    ax.plot(yr[m], lv_t[m], 'o', color=J_NAVY, markersize=3,
            markerfacecolor='white', markeredgewidth=1.0, zorder=5)
    ax.legend(fontsize=6.0, loc='upper left', frameon=False, handlelength=1.4, labelspacing=0.3)
    y1 = float(lv_t[-1])
    ax.annotate(f'{y0:.3f}', (2024, y0), textcoords='offset points', xytext=(2, 6),
                fontsize=6.0, color=INK2)
    ax.annotate(f'{y1:.3f}  (+{(y1 / y0 - 1) * 100:.1f}%)', (2050, y1), textcoords='offset points',
                xytext=(-6, 6), ha='right', fontsize=6.0, color=INK2)
    ax.set_xticks(mk, [str(y) for y in mk])
    ax.set_xlim(2023.4, 2050.6)
    ax.tick_params(labelsize=7)
    ax.set_ylabel('Pop.-weighted mean R', fontsize=6.5, labelpad=1.5)
    ax.yaxis.grid(True, color='#e5e2dc', linewidth=0.5); ax.set_axisbelow(True)
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_title('(e) Population-weighted mean resilience, 2024–2050',
                 loc='left', fontsize=7.4, fontweight='bold', color=INK)

    for ext in ('png', 'pdf'):
        fig.savefig(FIG / f'fig_R_transition.{ext}')
    plt.close(fig)
    print(f'transition: popw R {y0:.4f} -> {y1:.4f} (+{(y1 / y0 - 1) * 100:.2f}%); map scale ±{v:.3f}')


# ------------------------------------------------------------------ Fig.4 政策效果
def fig_policy(sg, grid, extent, t):
    v_ac = np.nanpercentile(np.abs(pd.concat([t['dR_road'], t['dR_policy']])), 99)
    v_b = max(np.nanpercentile(np.abs(t['dR_power']), 99.5), 1e-6)
    fig, axs = plt.subplots(1, 3, figsize=(6.0, 4.6),
                            gridspec_kw={'wspace': 0.10, 'left': 0.015, 'right': 0.985,
                                         'top': 0.92, 'bottom': 0.10})
    cbd = county_borders()
    specs = [('dR_road', DIV_J, TwoSlopeNorm(0, -v_ac, v_ac), '(a) Road Transport Contribution'),
             ('dR_power', CM_LOSS, Normalize(-v_b, 0.0), '(b) Power Sector Contribution'),
             ('dR_policy', DIV_J, TwoSlopeNorm(0, -v_ac, v_ac), '(c) Net Electrification Effect')]
    for ax, (col, cm, nm, title) in zip(axs, specs):
        t.plot(column=col, cmap=cm, norm=nm, ax=ax, edgecolor='white', linewidth=0.15,
               missing_kwds={'color': '#e6e6e6'}, zorder=2)
        cbd.plot(ax=ax, color='#9b9a92', linewidth=0.4, zorder=3)
        frame(ax, title, extent)
        hcbar(fig, ax, plt.cm.ScalarMappable(cmap=cm, norm=nm), 'ΔR')
    add_scalebar(axs[0]); add_north(axs[0])

    pl = pd.read_csv(INP / 'grid' / 'plants.csv')
    pg = gpd.GeoDataFrame(pl, geometry=gpd.points_from_xy(pl['lon'], pl['lat']), crs=4326).to_crs(3826)
    conv = pg['plant'].isin(GAS_CONVERTED)
    gas0 = pg['plant'].isin(FLEET_2050) & ~conv
    ret = ~pg['plant'].isin(FLEET_2050)
    bx = axs[1]
    bx.scatter(pg[gas0].geometry.x, pg[gas0].geometry.y, marker='^', s=34, facecolor='#a15d5e59',
               edgecolor='#7e3f44', linewidth=0.9, zorder=5)
    bx.scatter(pg[conv].geometry.x, pg[conv].geometry.y, marker='^', s=34, facecolor='#dfa64e66',
               edgecolor='#a9771f', linewidth=0.9, zorder=5)
    bx.scatter(pg[ret].geometry.x, pg[ret].geometry.y, marker='o', s=30, facecolor='#74777f40',
               edgecolor='#5f626a', linewidth=0.9, zorder=5)
    bx.legend(handles=[
        Line2D([], [], marker='^', ls='none', markerfacecolor='#a15d5e59', markeredgecolor='#7e3f44',
               markersize=5, label='Gas plant (existing)'),
        Line2D([], [], marker='^', ls='none', markerfacecolor='#dfa64e66', markeredgecolor='#a9771f',
               markersize=5, label='Converted to gas by 2050'),
        Line2D([], [], marker='o', ls='none', markerfacecolor='#74777f40', markeredgecolor='#5f626a',
               markersize=4.5, label='Retired by 2050')],
        loc='lower right', fontsize=5.0, frameon=False, handletextpad=0.25, borderaxespad=0.15)

    neg = t[t['dR_policy'] < 0]
    if len(neg):
        neg.boundary.plot(ax=axs[2], color='#7e3f44', linewidth=0.45, zorder=4)
        axs[2].legend(handles=[Line2D([], [], color='#7e3f44', lw=0.8, label='Township ΔR < 0')],
                      loc='lower right', fontsize=5.2, frameon=False, handlelength=1.2,
                      borderaxespad=0.15)

    for ext in ('png', 'pdf'):
        fig.savefig(FIG / f'fig_policy_effect.{ext}')
    plt.close(fig)
    print('policy: negative townships:')
    print(neg[['TOWNNAME', 'COUNTYNAME', 'dR_policy', 'dR_power', 'pop_2024']].to_string(index=False))
    print(f'scales: ±{v_ac:.4f} (a/c), −{v_b:.4f}–0 (b)')


def main():
    sg, grid, extent, t = load_all()
    fig_transition(sg, grid, extent, t)
    fig_policy(sg, grid, extent, t)
    print('written:', FIG / 'fig_R_transition.png', '|', FIG / 'fig_policy_effect.png')


if __name__ == '__main__':
    main()
