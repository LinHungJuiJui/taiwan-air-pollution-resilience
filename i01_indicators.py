# -*- coding: utf-8 -*-
"""
i01_indicators.py — 九個韌性指標的整理（500 m 網格，論文 §2.2.1 / Table 1）

輸入：原指標標準化檔（Normalized/*.csv，含 MEAN 原始值欄）、舊管線 r01 的排放網格
      （emission_grid_g.parquet，修正車隊、無電廠之 R{y}_corr 欄）、縣市人口推估。
處理：
  * 七個固定指標：直接沿用原檔的標準化欄位（與原發表一致）。
  * popden（動態）：原始密度 × 縣市人口倍率 f_c(y)（占比逐年正規化後 × 全國中推估；
    縣內均勻），三個錨點年 pooled 標準化（normalize_neg）。
  * emission（動態）：三個錨點年（修正車隊、無電廠）pooled 標準化（normalize_neg）。
輸出：output/data/indicators_norm.parquet   norm_<key>（popden/emission 為 norm_<key>_<year>）
      output/data/indicators_raw.parquet    raw_<key>（地圖用原始值；emission 為 g/格/年）
      output/data/popden_county_factor.csv  縣市人口倍率（2024–2050 逐年）
"""
import numpy as np
import pandas as pd
from config import *


def popden_factors():
    """f_c(y) = 推估人口_c(y) / 推估人口_c(2024)。占比逐年正規化使加總 = 100%。"""
    p = pd.read_csv(POP_PROJ_CSV).set_index('年分')
    cols = [c for c in p.columns if '佔全國比例' in c]
    sh = p[cols].div(p[cols].sum(axis=1), axis=0)
    pop = sh.mul(p[f'全國_{POP_PROJ_VARIANT}'], axis=0)
    pop.columns = [norm(c.replace('人口佔全國比例(%)', '')) for c in cols]
    return pop.div(pop.loc[BASE_YEAR], axis=1)


def normalize_neg_pooled(frame):
    """反向指標、多欄 pooled 標準化：x = hi + lo − X/mx（hi/lo 為 pooled X/mx 的最大/最小）。"""
    mx = float(np.nanmax(frame.values))
    nrm = frame.values / mx
    hi, lo = float(np.nanmax(nrm)), float(np.nanmin(nrm))
    return hi + lo - frame / mx, dict(mx=mx, hi=hi, lo=lo)


def main():
    for d in (DAT, FIG, TAB):
        d.mkdir(parents=True, exist_ok=True)
    sg = pd.read_parquet(SCORES_GRID)[['county', 'x', 'y', 'main_island']]

    raw, nrm = {}, {}
    for k, fn, col, *_ in INDICATORS:
        if fn is None:
            continue
        d = pd.read_csv(NORMALIZED_DIR / fn, usecols=['FID_fishne', 'MEAN', col]).set_index('FID_fishne')
        raw[k] = d['MEAN'].reindex(sg.index)
        if k != 'popden':
            nrm[k] = d[col].reindex(sg.index)

    # ---- popden：逐年縣市倍率 × pooled 標準化
    f = popden_factors()
    f.round(6).to_csv(DAT / 'popden_county_factor.csv', encoding='utf-8-sig')
    P = pd.DataFrame({y: raw['popden'] * sg['county'].map(f.loc[y]).fillna(1.0).values for y in YEARS})
    XP, cp = normalize_neg_pooled(P)

    # ---- emission：三錨點年（修正車隊、無電廠）pooled 標準化
    EG = pd.read_parquet(EMISSION_GRID)
    E = EG[[f'R{y}_corr' for y in YEARS]].reindex(sg.index)
    E.columns = YEARS
    XE, ce = normalize_neg_pooled(E)
    # 地圖展示用原始值 = 淨減量（道路減排 − 電廠增排；official 路徑，2024→2050），
    # 對應論文指標 Electrification-related emission reduction (+)
    raw['emission'] = (EG['R2024_corr_official'] - EG['R2050_corr_official']).reindex(sg.index)

    out_n = sg.join(pd.DataFrame({f'norm_{k}': v for k, v in nrm.items()}))
    for y in YEARS:
        out_n[f'norm_popden_{y}'] = XP[y]
        out_n[f'norm_emission_{y}'] = XE[y]
    out_n.to_parquet(DAT / 'indicators_norm.parquet')
    sg.join(pd.DataFrame({f'raw_{k}': v for k, v in raw.items()})).to_parquet(DAT / 'indicators_raw.parquet')

    pd.DataFrame([dict(indicator='popden', **cp), dict(indicator='emission', **ce)]
                 ).to_csv(DAT / 'normalization_constants.csv', index=False, encoding='utf-8-sig')
    print(f'grids {len(sg):,} (main island {int(sg.main_island.sum()):,}); '
          f'popden factor 2050: {f.loc[2050].min():.3f}–{f.loc[2050].max():.3f}; '
          f'norm consts popden mx={cp["mx"]:.4g}, emission mx={ce["mx"]:.4g} g')
    return out_n


if __name__ == '__main__':
    main()
