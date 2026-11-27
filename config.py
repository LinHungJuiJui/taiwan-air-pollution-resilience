# -*- coding: utf-8 -*-
"""
config.py — code_v2 共用設定（對應論文 Methodology 新架構：3 個 capacity、9 指標）

資料來源全部指向舊管線 code/ 下的檔案；本資料夾只放「新架構」的計算與出圖。
執行順序見 run_all.py；交接說明見 README.md。
"""
from pathlib import Path

HERE = Path(__file__).parent
OLD  = HERE.parent / 'code'                                   # 舊管線根目錄（資料來源）

# ---- 輸入（已複製進 input/，本資料夾可獨立重跑；原始出處見 README「資料出處」）
INP = HERE / 'input'
NORMALIZED_DIR = INP / 'normalized'                             # 原指標標準化檔（含 MEAN 原始值欄）
EMISSION_GRID  = INP / 'grid' / 'emission_grid_g.parquet'       # 舊管線 r01 輸出：各情境網格排放 (g)
SCORES_GRID    = INP / 'grid' / 'scores_grid.parquet'           # 舊管線 r01 輸出：x/y/county/main_island
OLD_WEIGHTS    = INP / 'grid' / 'weights.csv'                   # 舊管線權重（i02 交叉驗證用）
POP_PROJ_CSV   = INP / 'population' / '全國人口推估.csv'          # 國發會全國推估 × NLMA 配適縣市占比
TOWN_SHP       = INP / 'boundaries' / 'TOWN' / 'TOWN_MOI_1140318.shp'

# ---- 輸出
OUT  = HERE / 'output'
DAT, FIG, TAB = OUT / 'data', OUT / 'figures', OUT / 'tables'

BASE_YEAR = 2024
YEARS     = [2024, 2030, 2050]        # 現行錨點年；若改採論文新情境(2035/2050)需同步改排放端（見 README 待辦）
POP_PROJ_VARIANT = '中推估'

# ---- 指標註冊表（論文 Table：3 capacities × 9 indicators）
#   key, 檔名, 標準化欄位, 英文標籤, capacity, 方向(+1/-1)
INDICATORS = [
    ('bus',        'a_bus_400m_fish_normalized.csv',    'normalize',     'Bus stop density',            'Decrease traffic-related emissions', +1),
    ('walk',       'b_walk_den_fish_normalized.csv',    'normalize',     'Sidewalk coverage',           'Decrease traffic-related emissions', +1),
    ('bike',       'c_bike_fish_normalized.csv',        'normalize',     'Cycling lane density',        'Decrease traffic-related emissions', +1),
    ('slope',      'd_slope_fish_normalized_neg.csv',   'normalize_neg', 'Terrain slope',               'Decrease traffic-related emissions', -1),
    ('emission',   None,                                'normalize_neg', 'Electrification-related\nemission reduction',
                                                                         'Decrease traffic-related emissions', +1),
    ('height',     'e_dsmdem_fish_normalized_neg.csv',  'normalize_neg', 'Surface height',              'Decrease concentrations',            -1),
    ('ndvi',       'h_NDVI_fish_normalized2.csv',       'normalize',     'Vegetation greenness (NDVI)', 'Decrease concentrations',            +1),
    ('vulnerable', 'f_funeral_fish_normalized_neg.csv', 'normalize_neg', 'Facility exposure',           'Decrease exposure',                  -1),
    ('popden',     'g_people_fish_normalized_neg.csv',  'normalize_neg', 'Population density',          'Decrease exposure',                  -1),
]
STATIC_KEYS = [k for k, f, *_ in INDICATORS if f is not None and k != 'popden']   # popden、emission 為動態
LABEL = {k: lab for k, _, _, lab, _, _ in INDICATORS}
CAP   = {k: cap for k, _, _, _, cap, _ in INDICATORS}
SIGN  = {k: s for k, _, _, _, _, s in INDICATORS}
ORDER = [k for k, *_ in INDICATORS]
CAPACITIES = ['Decrease traffic-related emissions', 'Decrease concentrations', 'Decrease exposure']

# ---- 期刊圖風格（與舊管線 r03 一致）
J_BLUE5 = ['#9cb1cb', '#869ab8', '#6e85a7', '#567092', '#1b3e67']
J_RED, J_NAVY, J_NEUT = '#a15d5e', '#1b3e67', '#f4f2ee'
INK, INK2, AXIS = '#2b2b2b', '#4a4a4a', '#9a9892'
SCHEME_COLORS = {'critic_m': '#567092', 'critic_m13': '#dfa64e', 'critic': '#b06a43',
                 'equal9': '#74777f', 'equal3cap': '#7e3f44'}


def norm(s):
    """縣市名正規化（台→臺），與舊管線 code/pipeline/config.py 完全一致。"""
    return str(s).replace('台', '臺').strip()
