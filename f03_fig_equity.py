# -*- coding: utf-8 -*-
"""
f03_fig_equity.py — Results 3.4 '電動化政策對不平等與環境正義的影響' 合併主圖（Fig.5）

尺度：鄉鎮（n = 352，主文）；縣市版留作 SI 尺度穩健性（MAUP check）。
全圖統一政策口徑：2050 REF（EV 滲透凍結 2024）vs 2050 BEV（電動化政策），同年、同人口、
同電網轉型、同 CRITIC-M 權重與標準化常數。
弱勢指標：低收入比例為真·鄉鎮資料；65+ 與所得中位數為縣市值代入鄉鎮（caveat 於 Methods）。
負值處理：ΔR_policy 於茄萣、通霄為負（合計約 0.4% 人口），CI/Gini 照常計算並於文字點名。
  (a) R 水準 Lorenz（REF vs BEV）    (b) 政策效益 Lorenz（絕對 / 相對）
  (c) 人口加權 Gini(R)：REF/BEV × {2050 推估人口（主）、固定 2024} + 替代權重標記
  (d) 政策效益集中曲線（3 指標 + CI） (e) 散佈：低收入 vs 效益 + Spearman
  (f) CI 分解（道路 / 電廠負擔 / 淨）+ 替代權重標記（同年對比 → 應完全重合）
輸出：output/figures/fig_policy_equity.{png,pdf}、
      output/data/{inequality,justice}_township.csv、township_scores_schemes.csv
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from scipy.stats import spearmanr
from config import *
from i01_indicators import popden_factors

plt.rcParams.update({'font.family': 'Arial', 'savefig.dpi': 300, 'pdf.fonttype': 42})

CREF, CBEV = '#b06a43', '#1b3e67'
MARKERS = [('lowincome_pct', 'Low-income share', False, '#1b3e67'),
           ('elderly_2045', 'Aged 65+ share', False, '#dfa64e'),
           ('income_2024', 'Median income', True, '#b06a43')]   # ascending=True：所得低 = 弱勢在前
ALT_SCHEMES = [('critic_m13', 'X', '#dfa64e', 'CRITIC-M w/ correlation'),
               ('critic', 'o', '#b06a43', 'Original CRITIC')]


def lorenz(y, w=None):
    y = np.asarray(y, float)
    w = np.ones_like(y) if w is None else np.asarray(w, float)
    o = np.argsort(y)
    y, w = y[o], w[o]
    cw = np.concatenate([[0], np.cumsum(w) / w.sum()])
    cy = np.concatenate([[0], np.cumsum(w * y) / (w * y).sum()])
    gini = 1 - np.sum((cw[1:] - cw[:-1]) * (cy[1:] + cy[:-1]))
    return cw, cy, gini


def conc_curve(df, marker, ascending, y, wcol):
    d = df.sort_values(marker, ascending=ascending)              # 弱勢在前
    w = d[wcol].values / df[wcol].sum()
    yy = d[y].values
    cw = np.concatenate([[0], np.cumsum(w)])
    cy = np.concatenate([[0], np.cumsum(w * yy) / np.sum(w * yy)])
    rank = cw[:-1] + w / 2
    ci = 2 * np.sum(w * yy * (rank - 0.5)) / np.sum(w * yy)
    return cw, cy, ci


def township_table():
    t = pd.read_csv(INP / 'grid' / 'township_ses.csv', dtype={'TOWNCODE': str}).set_index('TOWNCODE')
    t['R_REF'] = t['R2050_corr_noelec']
    t['R_BEV'] = t['R2050_corr_official']
    t['dR_policy'] = t['R_BEV'] - t['R_REF']
    t['dR_rel'] = t['dR_policy'] / t['R_REF']
    t['dR_road'] = t['R2050_corr'] - t['R2050_corr_noelec']
    t['burden'] = -(t['dR_policy'] - t['dR_road'])
    t['pop_2050'] = t['pop_2024'] * t['COUNTYNAME'].map(popden_factors().loc[2050])
    # 高齡主口徑：縣市 2045 推估占比（國發會 2023 區域推估研究，已對照原始 PDF 表2 驗證；
    # 以 2045——縣市層級最長推估年——代理 2050 排序）；2024 版保留為敏感度
    e45 = pd.read_csv(INP / 'population' / 'county_elderly_2045_ndc2023.csv'
                      ).set_index('county')['elderly_pct_2045']
    t['elderly_2045'] = t['COUNTYNAME'].map(e45)
    keep = ['COUNTYNAME', 'TOWNNAME', 'TOWNENG', 'pop_2024', 'pop_2050',
            'lowincome_pct', 'elderly_pct', 'elderly_2045', 'income_2024',
            'R_REF', 'R_BEV', 'dR_policy', 'dR_rel', 'dR_road', 'burden']
    t = t[keep].dropna(subset=['pop_2024', 'lowincome_pct', 'elderly_2045', 'income_2024', 'R_REF'])
    neg = t[t['dR_policy'] < 0]
    print(f'townships n={len(t)}; ΔR_policy<0: {len(neg)} '
          f'({neg["pop_2024"].sum() / t["pop_2024"].sum() * 100:.2f}% of population): '
          + ', '.join(neg['TOWNNAME']))
    return t


def township_scheme_scores():
    """各權重方案 × 狀態之鄉鎮平均 R（網格中心點落入法，與 r01 相同）。"""
    d = pd.read_parquet(DAT / 'indicators_norm.parquet')
    W = pd.read_csv(DAT / 'weights_schemes.csv', index_col=0)
    nc = pd.read_csv(DAT / 'normalization_constants.csv').set_index('indicator')
    mx, hi, lo = [float(nc.loc['emission', k]) for k in ('mx', 'hi', 'lo')]
    E = pd.read_parquet(EMISSION_GRID).reindex(d.index)
    xe = {'REF': hi + lo - E['R2050_corr_noelec'] / mx,
          'BEV': hi + lo - E['R2050_corr_official'] / mx,
          'ROAD': hi + lo - E['R2050_corr'] / mx}
    xp = d['norm_popden_2050']
    Xs = d[[f'norm_{k}' for k in STATIC_KEYS]].copy()
    Xs.columns = STATIC_KEYS

    towns = gpd.read_file(TOWN_SHP).to_crs(3826)
    towns = towns[~towns['COUNTYNAME'].map(norm).isin(['澎湖縣', '金門縣', '連江縣'])]
    m = d['main_island'].values
    pts = gpd.GeoDataFrame({'fid': d.index.values[m]},
                           geometry=gpd.points_from_xy(d['x'].values[m], d['y'].values[m]), crs=3826)
    j = gpd.sjoin(pts, towns[['TOWNCODE', 'geometry']], how='inner', predicate='within')
    j = j.drop_duplicates('fid').set_index('fid')['TOWNCODE'].astype(str)

    out = []
    schemes = [c for c in W.columns if c not in ('label', 'capacity', 'direction')]
    for s in schemes:
        w = W[s]
        sp = (Xs * w[STATIC_KEYS]).sum(axis=1) + (w['popden'] * xp).fillna(0.0)
        for st, xev in xe.items():
            R = (sp + w['emission'] * xev).reindex(j.index)
            tm = R.groupby(j.values).mean()
            out.append(pd.DataFrame({'scheme': s, 'state': st, 'TOWNCODE': tm.index, 'R': tm.values}))
    res = pd.concat(out, ignore_index=True)
    res.to_csv(DAT / 'township_scores_schemes.csv', index=False, encoding='utf-8-sig')
    # 驗證：critic_m 的 BEV 應重現 township_scores
    ref = pd.read_csv(INP / 'grid' / 'township_ses.csv', dtype={'TOWNCODE': str}
                      ).set_index('TOWNCODE')['R2050_corr_official']
    chk = res[(res['scheme'] == 'critic_m') & (res['state'] == 'BEV')].set_index('TOWNCODE')['R']
    print(f'scheme scores validation (critic_m BEV vs township_ses): '
          f'max |diff| = {float((chk - ref.reindex(chk.index)).abs().max()):.2e}')
    return res


def main():
    t = township_table()
    sch = township_scheme_scores()
    rows_i, rows_j = [], []

    fig, axes = plt.subplots(2, 3, figsize=(7.0, 5.15),
                             gridspec_kw={'wspace': 0.26, 'hspace': 0.38})
    (ax_a, ax_b, ax_c), (ax_d, ax_e, ax_f) = axes

    # (a) R 水準 Lorenz：REF vs BEV
    ax_a.plot([0, 1], [0, 1], color='#b9b7b0', linewidth=0.7, linestyle=(0, (3, 2)), zorder=1)
    for col, lab, colr, ls in [('R_REF', '2050 REF', CREF, (0, (4, 2))),
                               ('R_BEV', '2050 BEV', CBEV, 'solid')]:
        cw, cy, g = lorenz(t[col])
        ax_a.plot(cw, cy, color=colr, linewidth=1.2, linestyle=ls,
                  label=f'{lab} (Gini {g:.4f})', zorder=3)
        rows_i.append(dict(panel='a', item=lab, gini=g, weighting='unweighted'))
    ax_a.set_title('(a) Inequality in Resilience Scores', loc='left', fontsize=6.8, fontweight='bold', color=INK, pad=3)

    # (b) 政策效益 Lorenz：絕對 / 相對（含 2 個負值鄉鎮 → 曲線起點微低於 0）
    ax_b.plot([0, 1], [0, 1], color='#b9b7b0', linewidth=0.7, linestyle=(0, (3, 2)), zorder=1)
    for col, lab, colr in [('dR_policy', 'Absolute improvement', '#dfa64e'),
                           ('dR_rel', 'Relative improvement', '#6e85a7')]:
        cw, cy, g = lorenz(t[col])
        ax_b.plot(cw, cy, color=colr, linewidth=1.2, label=f'{lab} (Gini {g:.3f})', zorder=3)
        rows_i.append(dict(panel='b', item=lab, gini=g, weighting='unweighted'))
    ax_b.set_title('(b) Inequality in Policy Improvements', loc='left', fontsize=6.8,
                   fontweight='bold', color=INK, pad=3)

    for ax in (ax_a, ax_b):
        ax.set_xlim(0, 1)
        ax.set_aspect('equal'); ax.set_anchor('N')
        ax.set_xlabel('Cumulative share of townships', fontsize=5.8, labelpad=1.5)
        ax.set_xticks([0, 0.5, 1]); ax.set_yticks([0, 0.5, 1])
        ax.tick_params(labelsize=5.6)
        ax.spines[['top', 'right']].set_visible(False)
        ax.legend(fontsize=4.8, loc='upper left', frameon=False, handlelength=1.2,
                  borderaxespad=0.1, labelspacing=0.4)
    ax_a.set_ylim(0, 1)
    ax_a.set_ylabel('Cumulative share of resilience', fontsize=5.8, labelpad=1.5)
    ax_b.set_ylabel('Cumulative share of policy benefits', fontsize=5.8, labelpad=1.5)

    # (c) 人口加權 Gini(R)：REF vs BEV × 兩種人口口徑 + 權重方案標記
    states = [('2050 REF', 'R_REF', 'REF', CREF), ('2050 BEV', 'R_BEV', 'BEV', CBEV)]
    g_main = [lorenz(t[col], t['pop_2050'])[2] for _, col, _, _ in states]
    g_fix = [lorenz(t[col], t['pop_2024'])[2] for _, col, _, _ in states]
    for (lab, _, _, _), a, b in zip(states, g_main, g_fix):
        rows_i += [dict(panel='c', item=lab, gini=a, weighting='projected 2050 pop'),
                   dict(panel='c', item=lab, gini=b, weighting='fixed 2024 pop')]
    x = np.arange(2)
    ax_c.bar(x - 0.17, g_main, 0.34, color=[cl for *_, cl in states], label='Projected 2050 population')
    ax_c.bar(x + 0.17, g_fix, 0.34, color=[cl for *_, cl in states], alpha=0.45,
             label='Fixed 2024 population')
    for xi, (a, b) in zip(x, zip(g_main, g_fix)):
        ax_c.text(xi - 0.17, a + 0.0048, f'{a:.3f}', ha='center', fontsize=4.6, color=INK2)
        ax_c.text(xi + 0.17, b + 0.0048, f'{b:.3f}', ha='center', fontsize=4.6, color=INK2)
    ymax = max(g_main + g_fix)
    p50 = t['pop_2050'].copy()
    p50.index = t.index
    for sname, mk, colr, lab in ALT_SCHEMES:
        gs_ = []
        for _, _, st, _ in states:
            sub = sch[(sch['scheme'] == sname) & (sch['state'] == st)].set_index('TOWNCODE')['R']
            ww = p50.reindex(sub.index)
            ok = ww.notna()
            _, _, g = lorenz(sub[ok].values, ww[ok].values)
            gs_.append(g)
            rows_i.append(dict(panel='c', item=st, gini=g, weighting=f'projected pop ({sname})'))
        ymax = max(ymax, max(gs_))
        ax_c.plot(x - 0.17, gs_, mk, color=colr, markersize=3.6, markerfacecolor='none',
                  markeredgewidth=0.9, linestyle='none', label=lab, zorder=5)
    ax_c.set_xticks(x, [s for s, *_ in states], fontsize=5.6)
    ax_c.set_ylabel('Population-weighted Gini coefficient', fontsize=5.8, labelpad=1.5)
    ax_c.tick_params(labelsize=5.6)
    ax_c.set_ylim(0, ymax * 1.42)
    ax_c.yaxis.grid(True, color='#e5e2dc', linewidth=0.5); ax_c.set_axisbelow(True)
    ax_c.spines[['top', 'right']].set_visible(False)
    ax_c.set_title('(c) Pop.-Weighted Gini Coefficient', loc='left', fontsize=6.8,
                   fontweight='bold', color=INK, pad=3)
    ax_c.legend(fontsize=4.4, loc='upper right', frameon=False, handlelength=1.0,
                borderaxespad=0.1, labelspacing=0.3)

    # (d) 政策效益集中曲線
    ax_d.plot([0, 1], [0, 1], color='#b9b7b0', linewidth=0.7, linestyle=(0, (3, 2)), zorder=1)
    for col, lab, asc, colr in MARKERS:
        cw, cy, ci = conc_curve(t, col, asc, 'dR_policy', 'pop_2050')
        ax_d.plot(cw, cy, color=colr, linewidth=1.2, label=f'{lab} (CI {ci:+.3f})', zorder=3)
        rows_j.append(dict(marker=col, effect='policy', weights='pop_2050', CI=ci))
    ax_d.set_xlim(0, 1); ax_d.set_ylim(0, 1); ax_d.set_aspect('equal'); ax_d.set_anchor('N')
    ax_d.set_xlabel('Cumulative population share\n(most to least disadvantaged)', fontsize=5.6, labelpad=1.5)
    ax_d.set_ylabel('Cumulative share of policy benefits', fontsize=5.8, labelpad=1.5)
    ax_d.set_xticks([0, 0.5, 1]); ax_d.set_yticks([0, 0.5, 1])
    ax_d.tick_params(labelsize=5.6)
    ax_d.spines[['top', 'right']].set_visible(False)
    ax_d.set_title('(d) Benefits by Socioeconomic Status', loc='left', fontsize=6.8,
                   fontweight='bold', color=INK, pad=3)
    ax_d.legend(fontsize=4.8, loc='upper left', frameon=False, handlelength=1.2, borderaxespad=0.1)

    # (e) 散佈：低收入 vs 政策效益（n=352；標注極端鄉鎮）
    sz = t['pop_2050'] / t['pop_2050'].max() * 60 + 2
    ax_e.scatter(t['lowincome_pct'], t['dR_policy'], s=sz, facecolor='#6e85a74d',
                 edgecolor='#567092', linewidth=0.4, zorder=3)
    extremes = [t['dR_policy'].idxmax(), t['dR_policy'].idxmin()]
    for code in extremes:
        r = t.loc[code]
        name = str(r['TOWNENG']).split(' ')[0] if pd.notna(r['TOWNENG']) else r['TOWNNAME']
        ax_e.annotate(name, (r['lowincome_pct'], r['dR_policy']), textcoords='offset points',
                      xytext=(4, 2), fontsize=4.8, color=INK2)
    sp = {lab: spearmanr(t[col], t['dR_policy'])[0] for col, lab, _, _ in MARKERS}
    ax_e.text(0.97, 0.96, '\n'.join([f'ρ({k}) = {v:+.2f}' for k, v in sp.items()]),
              transform=ax_e.transAxes, ha='right', va='top', fontsize=4.9, color=INK2)
    ax_e.axhline(0, color=AXIS, linewidth=0.5)
    ax_e.set_xlabel('Low-income population share (%)', fontsize=5.8, labelpad=1.5)
    ax_e.set_ylabel('Policy-induced resilience improvement', fontsize=5.8, labelpad=1.5)
    ax_e.tick_params(labelsize=5.6)
    ax_e.yaxis.grid(True, color='#e5e2dc', linewidth=0.5); ax_e.set_axisbelow(True)
    ax_e.spines[['top', 'right']].set_visible(False)
    ax_e.set_title('(e) Benefits and Low-Income Population', loc='left', fontsize=6.8,
                   fontweight='bold', color=INK, pad=3)

    # (f) CI 分解 + 權重方案標記（同年對比 → 應完全重合）
    effects = [('dR_road', 'Road benefit'), ('burden', 'Power burden'), ('dR_policy', 'Net policy')]
    xf = np.arange(len(effects))
    width = 0.26
    cis_main = {}
    for k, (col, lab, asc, colr) in enumerate(MARKERS):
        cis = []
        for ecol, _ in effects:
            _, _, ci = conc_curve(t, col, asc, ecol, 'pop_2050')
            cis.append(ci)
            cis_main[(col, ecol)] = ci
            rows_j.append(dict(marker=col, effect=ecol, weights='pop_2050', CI=ci))
        ax_f.bar(xf + (k - 1) * width, cis, width, color=colr, label=lab)
    piv = sch.pivot_table(index=['scheme', 'TOWNCODE'], columns='state', values='R')
    dev, handles2 = 0.0, []
    for sname, mk, _, lab in ALT_SCHEMES[:2]:
        sub = piv.loc[sname]
        tt = t.copy()
        tt['dR_policy'] = (sub['BEV'] - sub['REF']).reindex(tt.index)
        tt['dR_road'] = (sub['ROAD'] - sub['REF']).reindex(tt.index)
        tt['burden'] = -(tt['dR_policy'] - tt['dR_road'])
        tt = tt.dropna(subset=['dR_policy'])
        for k, (col, _, asc, _) in enumerate(MARKERS):
            vals = []
            for ecol, _ in effects:
                _, _, ci = conc_curve(tt, col, asc, ecol, 'pop_2050')
                vals.append(ci)
                dev = max(dev, abs(ci - cis_main[(col, ecol)]))
            ax_f.plot(xf + (k - 1) * width, vals, mk, color='#2b2b2b', markersize=3.0,
                      markerfacecolor='none', markeredgewidth=0.8, linestyle='none', zorder=6)
        handles2.append(plt.Line2D([], [], marker=mk, ls='none', markerfacecolor='none',
                                   markeredgecolor='#2b2b2b', markersize=3.4, label=lab))
    print(f'weighting-scheme invariance check: max |ΔCI| = {dev:.2e}')
    leg2 = ax_f.legend(handles=handles2, fontsize=4.4, loc='lower right', frameon=False,
                       handlelength=1.0, borderaxespad=0.1, labelspacing=0.12)
    ax_f.add_artist(leg2)
    ax_f.axhline(0, color=AXIS, linewidth=0.6)
    ax_f.set_xticks(xf, [lab for _, lab in effects], fontsize=5.2)
    ax_f.set_ylabel('Concentration index', fontsize=5.8, labelpad=1.5)
    ax_f.tick_params(labelsize=5.6)
    ax_f.yaxis.grid(True, color='#e5e2dc', linewidth=0.5); ax_f.set_axisbelow(True)
    ax_f.spines[['top', 'right']].set_visible(False)
    ax_f.set_title('(f) Road Benefits vs. Power Burdens', loc='left', fontsize=6.8,
                   fontweight='bold', color=INK, pad=3)
    ax_f.legend(fontsize=4.6, loc='lower left', frameon=False, handlelength=1.0, borderaxespad=0.1)

    fig.subplots_adjust(left=0.065, right=0.99, top=0.95, bottom=0.09)
    for ext in ('png', 'pdf'):
        fig.savefig(FIG / f'fig_policy_equity.{ext}')
    plt.close(fig)

    # 敏感度：2024 固定人口權重下的政策效益 CI
    for col, lab, asc, _ in MARKERS:
        _, _, ci = conc_curve(t, col, asc, 'dR_policy', 'pop_2024')
        rows_j.append(dict(marker=col, effect='policy', weights='pop_2024 (sens.)', CI=ci))
    # 敏感度：高齡排序改回 2024 固定值
    _, _, ci24 = conc_curve(t, 'elderly_pct', False, 'dR_policy', 'pop_2050')
    rho24 = spearmanr(t['elderly_pct'], t['dR_policy'])[0]
    rows_j.append(dict(marker='elderly_pct_2024', effect='policy', weights='pop_2050 (sens.)', CI=ci24))
    print(f'aging sensitivity: main CI uses 2045 projection; 2024-fixed gives CI = {ci24:+.3f}, ρ = {rho24:+.3f}')
    pd.DataFrame(rows_i).to_csv(DAT / 'inequality_township.csv', index=False, encoding='utf-8-sig')
    out = pd.DataFrame(rows_j)
    out.to_csv(DAT / 'justice_township.csv', index=False, encoding='utf-8-sig')
    print(pd.DataFrame(rows_i).round(4).to_string(index=False))
    print(out.pivot_table(index='marker', columns=['effect', 'weights'], values='CI').round(3).to_string())
    print('Spearman (policy):', {k: round(v, 3) for k, v in sp.items()})
    county_si()
    print('written:', FIG / 'fig_policy_equity.png')


def county_si():
    """SI 尺度穩健性（MAUP check）：同一套不平等/正義指標在縣市層級（n=19）重算。
    與鄉鎮同構：縣市 R = 網格平均（input/grid/county_scores.csv）；低收入 = 鄉鎮人數加總÷人口；
    65+ 用 2045 推估（主口徑同鄉鎮）、所得為縣市原生值；人口權重 = 2050 推估（2024 為敏感度）。"""
    c = pd.read_csv(INP / 'grid' / 'county_scores.csv').set_index('county')
    c['R_REF'] = c['R2050_corr_noelec']
    c['R_BEV'] = c['R2050_corr_official']
    c['dR_policy'] = c['R_BEV'] - c['R_REF']
    c['dR_rel'] = c['dR_policy'] / c['R_REF']
    c['dR_road'] = c['R2050_corr'] - c['R2050_corr_noelec']
    c['burden'] = -(c['dR_policy'] - c['dR_road'])
    c['pop_2050'] = c['pop_2024'] * popden_factors().loc[2050]
    ses = pd.read_csv(INP / 'grid' / 'township_ses.csv')
    g = ses.groupby(ses['COUNTYNAME'].map(norm))
    c['lowincome_pct'] = g['lowincome_persons_2024'].sum() / g['pop_2024'].sum() * 100
    c['elderly_2045'] = pd.read_csv(INP / 'population' / 'county_elderly_2045_ndc2023.csv'
                                    ).set_index('county')['elderly_pct_2045']
    c['income_2024'] = g['income_2024'].first()
    assert not c[['lowincome_pct', 'elderly_2045', 'income_2024', 'pop_2050']].isna().any().any()
    rows_i, rows_j = [], []
    for col, lab in [('R_REF', '2050 REF'), ('R_BEV', '2050 BEV')]:
        rows_i.append(dict(panel='a', item=lab, gini=lorenz(c[col])[2], weighting='unweighted'))
        rows_i.append(dict(panel='c', item=lab, gini=lorenz(c[col], c['pop_2050'])[2],
                           weighting='projected 2050 pop'))
        rows_i.append(dict(panel='c', item=lab, gini=lorenz(c[col], c['pop_2024'])[2],
                           weighting='fixed 2024 pop'))
    for col, lab in [('dR_policy', 'Absolute improvement'), ('dR_rel', 'Relative improvement')]:
        rows_i.append(dict(panel='b', item=lab, gini=lorenz(c[col])[2], weighting='unweighted'))
    for col, _, asc, _ in MARKERS:
        for ecol in ('dR_road', 'burden', 'dR_policy'):
            _, _, ci = conc_curve(c, col, asc, ecol, 'pop_2050')
            rows_j.append(dict(marker=col, effect=ecol, weights='pop_2050', CI=ci))
        _, _, ci = conc_curve(c, col, asc, 'dR_policy', 'pop_2024')
        rows_j.append(dict(marker=col, effect='dR_policy', weights='pop_2024 (sens.)', CI=ci))
    pd.DataFrame(rows_i).to_csv(DAT / 'inequality_county.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(rows_j).to_csv(DAT / 'justice_county.csv', index=False, encoding='utf-8-sig')
    jj = pd.DataFrame(rows_j)
    bl = float(jj[(jj['marker'] == 'lowincome_pct') & (jj['effect'] == 'burden')]['CI'].iloc[0])
    print(f'county SI (n=19) rewritten; burden CI(low-income) county = {bl:+.3f} (township −0.412)')


if __name__ == '__main__':
    main()
