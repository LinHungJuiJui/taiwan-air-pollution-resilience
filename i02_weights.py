# -*- coding: utf-8 -*-
"""
i02_weights.py — CRITIC-M 權重與各種算法的敏感度（論文 §2.2.3 / Results 3.1）

主方法 critic_m：Žižović et al. (2020) 式 (14)  w_j ∝ [μ_j/(1−μ_j)]·σ_j（作者推薦，無相關項）
敏感度：
  critic_m13  式 (13)：再乘 Σ_k(1−r_jk)（含指標間相關/衝突項）
  critic      原始 CRITIC（Diakoulaki 1995）：σ_j·Σ_k(1−r_jk)
  equal9      九指標等權
  equal3cap   三個 capacity 等權、capacity 內再等分（新架構 5/2/2）
動態指標（emission、popden）以三個錨點年堆疊進入統計量；驗證 critic_m 與舊管線 weights.csv 一致。
輸出：output/data/weights_schemes.csv、criticm_diagnostics.csv、tables/tab_weights.csv
"""
import numpy as np
import pandas as pd
from config import *


def load_matrix():
    """堆疊決策矩陣：靜態欄複製三份；emission/popden 以 2024/2030/2050 堆疊（列對齊）。"""
    d = pd.read_parquet(DAT / 'indicators_norm.parquet')
    X = pd.concat([d[[f'norm_{k}' for k in STATIC_KEYS]]] * len(YEARS), ignore_index=True)
    X.columns = STATIC_KEYS
    for k in ('popden', 'emission'):
        X[k] = np.concatenate([d[f'norm_{k}_{y}'].values for y in YEARS])
    return X[ORDER].dropna()


def weights_all(M):
    mu, sd = M.mean(), M.std(ddof=1)
    conflict = (1 - M.corr()).sum()
    amp = mu / (1 - mu)
    W = pd.DataFrame({
        'critic_m':   amp * sd,                 # 式 (14)（主方法）
        'critic_m13': amp * sd * conflict,      # 式 (13)
        'critic':     sd * conflict,            # 原始 CRITIC
        'equal9':     pd.Series(1.0, index=M.columns),
    })
    cap = pd.Series(CAP)
    W['equal3cap'] = ((1.0 / len(CAPACITIES)) / cap.map(cap.value_counts())).reindex(M.columns)
    W = W / W.sum()
    diag = pd.DataFrame({'mean': mu, 'one_minus_mean': 1 - mu, 'std': sd,
                         'amplifier': amp, 'conflict': conflict})
    return W.reindex(ORDER), diag.reindex(ORDER)


def main():
    M = load_matrix()
    W, diag = weights_all(M)
    W.insert(0, 'label', pd.Series(LABEL))
    W.insert(1, 'capacity', pd.Series(CAP))
    W.insert(2, 'direction', pd.Series(SIGN))
    W.to_csv(DAT / 'weights_schemes.csv', encoding='utf-8-sig')
    diag.to_csv(DAT / 'criticm_diagnostics.csv', encoding='utf-8-sig')
    W.drop(columns='direction').round(4).to_csv(TAB / 'tab_weights.csv', encoding='utf-8-sig')

    # ---- 驗證：主方法應與舊管線 family='main' 權重一致
    try:
        w0 = pd.read_csv(OLD_WEIGHTS)
        w0 = w0[w0['family'] == 'main'].set_index('indicator')['W']
        dmax = float((W['critic_m'] - w0.reindex(W.index)).abs().max())
        print(f'validation vs code/pipeline weights.csv (family=main): max |ΔW| = {dmax:.2e}')
    except FileNotFoundError:
        print('old weights.csv not found — skip validation')
    print(f"numerical checks: min(1−μ) = {diag['one_minus_mean'].min():.4f} "
          f"({diag['one_minus_mean'].idxmin()}); degenerate (σ=0): "
          f"{diag.index[diag['std'] == 0].tolist() or 'none'}")
    print(W.drop(columns=['label']).round(4).to_string())
    return W


if __name__ == '__main__':
    main()


def county_scores_by_scheme():
    """各權重方案 × 狀態（2024 / 2050 REF / 2050 BEV / BEV 道路端無電廠）之縣市平均 R。
    排放/popden 標準化常數沿用 i01（pooled），供 f03/f04 權重敏感度疊圖。"""
    d = pd.read_parquet(DAT / 'indicators_norm.parquet')
    W = pd.read_csv(DAT / 'weights_schemes.csv', index_col=0)
    nc = pd.read_csv(DAT / 'normalization_constants.csv').set_index('indicator')
    mx, hi, lo = [float(nc.loc['emission', k]) for k in ('mx', 'hi', 'lo')]
    E = pd.read_parquet(EMISSION_GRID).reindex(d.index)
    xe = {'2024': hi + lo - E['R2024_corr_official'] / mx,
          'REF':  hi + lo - E['R2050_corr_noelec'] / mx,
          'BEV':  hi + lo - E['R2050_corr_official'] / mx,
          'ROAD': hi + lo - E['R2050_corr'] / mx}           # BEV 道路端（無電廠層）
    xp = {'2024': d['norm_popden_2024'], 'REF': d['norm_popden_2050'],
          'BEV': d['norm_popden_2050'], 'ROAD': d['norm_popden_2050']}
    Xs = d[[f'norm_{k}' for k in STATIC_KEYS]].copy()
    Xs.columns = STATIC_KEYS
    m = d['main_island'].values
    cty = d['county'].values[m]
    out = []
    schemes = [c for c in W.columns if c not in ('label', 'capacity', 'direction')]
    for s in schemes:
        w = W[s]
        sp = (Xs * w[STATIC_KEYS]).sum(axis=1)
        for st in xe:
            R = sp + (w['popden'] * xp[st]).fillna(0.0) + w['emission'] * xe[st]
            cm = pd.Series(R.values[m]).groupby(cty).mean()
            out.append(pd.DataFrame({'scheme': s, 'state': st, 'county': cm.index, 'R': cm.values}))
    res = pd.concat(out, ignore_index=True)
    res.to_csv(DAT / 'county_scores_schemes.csv', index=False, encoding='utf-8-sig')
    # 驗證：critic_m 的 BEV 應重現舊管線縣市平均
    chk = res[(res['scheme'] == 'critic_m') & (res['state'] == 'BEV')].set_index('county')['R']
    ref = pd.read_csv(INP / 'grid' / 'county_scores.csv').set_index('county')['R2050_corr_official']
    print(f'scheme scores validation (critic_m BEV vs county_scores): '
          f'max |diff| = {float((chk - ref.reindex(chk.index)).abs().max()):.2e}')
    return res
