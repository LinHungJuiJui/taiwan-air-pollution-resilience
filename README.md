# code_v2 — 韌性論文（JTG 投稿版)計算與出圖(交接用)

對應論文新架構(§2 Methodology:3 capacities × 9 indicators;Results 3.1–3.4)。
本資料夾是**乾淨重構版**:每個模組對應論文一節,輸出集中在 `output/`。
舊管線在 `../code/pipeline/`(s01–s04 排放與電廠、r01–r05 韌性/不平等/敏感度),
其資料與中間產物仍是本資料夾的輸入來源——**不要刪除 ../code**。

## 執行

```bash
cd code_v2
python run_all.py          # 或逐一執行 i01 → i02 → f01
```

環境:`/opt/anaconda3/bin/python`(pandas, numpy, geopandas, matplotlib, pyarrow)。

## 模組與輸出

| 模組 | 對應論文 | 內容 | 輸出 |
|---|---|---|---|
| `config.py` | §2 | 路徑、指標註冊表(3 capacities)、色票、縣市名正規化 | — |
| `i01_indicators.py` | §2.2.1 | 九指標整理:7 固定沿用原標準化檔;popden 逐年(縣市人口倍率,縣內均勻,pooled 標準化);emission 三錨點 pooled 標準化 | `output/data/indicators_{norm,raw}.parquet`、`popden_county_factor.csv`、`normalization_constants.csv` |
| `i02_weights.py` | §2.2.3 | CRITIC-M 式(14)主權重 + 敏感度(式13/原始CRITIC/等權9/capacity等權);μ→1 與退化診斷;與舊管線權重交叉驗證(≤4e-7) | `weights_schemes.csv`、`criticm_diagnostics.csv`、`tables/tab_weights.csv` |
| `f02_fig_resilience.py` | Results 3.2+3.3 | Fig.3 轉型(R 2024/2050 BEV、ΔR_transition、popw 軌跡)+ Fig.4 政策(REF vs BEV:道路/電廠/淨) | `figures/fig_R_transition.*`、`fig_policy_effect.*` |
| `f03_fig_equity.py` | Results 3.4 | 政策口徑合併圖(Fig.5):上排不平等(REF vs BEV 的 R Lorenz、政策效益 Lorenz 絕對/相對、人口加權 Gini + 權重方案標記)+ 下排 EJ(集中曲線/散佈/CI 分解,2050 推估人口權重;**65+ 用 NDC 2023 縣市 2045 推估排序(主),2024 為敏感度**);`county_si()` 另產縣市層級(n=19)SI 檔(MAUP check) | `figures/fig_policy_equity.*`、`data/{inequality,justice}_{township,county}.csv` |
| `f01_fig_indicators.py` | Results 3.1 | 9 張 500 m 指標地圖(依 capacity 分組、藍=有利/紅=不利、p2–98 自適應)+ 權重橫條與替代算法標記 | `figures/fig_indicators_weights.{png,pdf}` |

## 資料出處(input lineage)

Stage-1 重跑所需資料**已全部複製進 `input/`(約 120 MB),本資料夾單獨拿走即可執行**;
以下記錄每筆資料的原始出處與再上游的重算路徑:

- `input/normalized/*.csv`:原發表研究的指標標準化檔(`MEAN`=原始值),
  來自 `../code/資料庫_新/csv/Normalized/`。NDVI 檔的 MEAN 是 **NDVI+1 平移值**
  (range 0–1.92),出圖時已還原 −1。
- `input/grid/emission_grid_g.parquet`、`scores_grid.parquet`、`weights.csv`:
  舊管線 r01 的輸出(修正車隊、TEDS12 空間型態、4 電網路徑)。
  **要重算排放情境(換 TEDS13、新 12 情境)必須回 `../code/pipeline` 跑 s01→s02→r01**,
  再把新的 parquet 覆蓋進 `input/grid/`。
- `input/population/全國人口推估.csv`:NLMA 程序配適縣市占比 × 國發會中推估;
  i01 逐年把占比正規化成加總=100% 再用。
- `input/boundaries/TOWN/`:內政部鄉鎮界 1140318 版。

## 方法要點(審稿常問)

- **CRITIC-M 用式 (14)**(Žižović et al. 2020 作者推薦、無相關項);式 (13) 含相關項列為敏感度,
  兩者權重差 <0.01、鄉鎮排序 Spearman 0.9996。μ/(1−μ) 奇異性檢查:min(1−μ)=0.0103(popden),
  無 σ=0 指標,全部權重有限。
- **popden 推估**:縣市占比獨立配適會使加總漂移(2050 達 100.6%),已逐年正規化;
  縣內均勻縮放(鄉鎮以下無官方推估)。
- **權重不變性**:同年情境對比 ΔR = W_e·Δx_e(與權重無關);跨年 2024→2050 多了 popden 項,
  由敏感度表實證(見 ../code/pipeline/r05)。

## 待辦/待確認(新 Methodology 與現行計算的差異)

1. **TEDS13**:論文寫 TEDS13(國道/省道用全國型態、縣道以下用縣內型態分攤);
   現行計算用 TEDS12 kriging 網格 + 縣市總量縮放。需要拿到 TEDS13 線源資料後改 s01/s02。
2. **12 情境(3 運輸需求 × 2 電動化政策 × 2035/2050)**:現行是 4 條電網路徑
   (official/stalled/accelerated/frozen)× 2024/2030/2050。新情境需車隊模型的
   low/medium/high 需求與 reference/BEV 輸出;錨點年若改 2035,排放與 popden 的
   pooled 標準化、權重都要重算(i01/i02 的 YEARS 已參數化)。
3. **Facility exposure 分母**:論文表格寫「占網格面積比例」,原研究處理是「設施面積落在
   污染 buffer 內的比例」;底層檔名 f_funeral,需向原作者確認處理細節與措辭一致。
4. ~~**EJ 尺度**~~(已定案 2026-11-27):**主文 = 鄉鎮(n=352),縣市(n=19)= SI 的 MAUP check**,
   兩者都由 f03 自動產出(`{inequality,justice}_{township,county}.csv`)。
   高齡排序主口徑 = NDC 2023 縣市 **2045** 推估(`input/population/county_elderly_2045_ndc2023.csv`,
   已對照原始 PDF 表2 驗證;吳彥緯 2023,台灣經濟論衡 21(2):47–53),2024 固定值為敏感度。
5. 第二階段模組(規劃):`s0x` 情境排放(新情境)→ `r0x` 韌性分數/不平等/EJ → `f02–f04` 出圖,
   命名比照本資料夾(模組=論文小節)。

## 重要決策（2026-11-26）

**情境軸已移除**：不再比較 official/stalled/accelerated/frozen 電網路徑，全文採**單一參考軌跡**
（車隊模型電動化 + 官方電網轉型 f_renew 0.12→0.30→0.65（機組演進含轉氣）+ 縣市人口推估）。
同年反事實分解（道路/電廠）保留——那是分解不是情境。舊管線仍會算四路徑（r02/r04/r05 輸出保留，
可當 SI 穩健性），但 code_v2 的圖與正文只用 official。f02 的 (e) 為單軌跡貢獻堆疊圖。

## 2026-11 現況(交接版)

全部五張主圖與資料表可由 `python run_all.py` 一鍵重現(2026-11-27 全管線驗證通過)。
**正式輸出檔名一律帶 `fig_` 前綴**(`fig_indicators_weights`、`fig_R_transition`、
`fig_policy_effect`、`fig_policy_equity`);`output/figures/` 裡其他不帶前綴的 png
(如 `R_transition.png`、`policy_equity.png`)是手動改名的舊複本,重跑**不會**更新它們,
交接後建議刪除以免混淆。

- 圖與主文狀態:Fig.2 指標+權重、Fig.3 轉型(含研究區大圖)、Fig.4 政策分解、
  Fig.5 不平等+正義(鄉鎮)均定稿;方法文字同步於 `../Methods_draft.md`(§2.1–2.3)。
- 情境命名:**2024 Baseline / 2050 REF(EV 滲透凍結 2024)/ 2050 BEV(官方電動化)**;
  ΔR_transition = BEV−2024(Fig.3)、ΔR_policy = BEV−REF(Fig.4/5)。
- 稿件一律寫 **TEDS 12**(車輛 EF、1 km 線源空間型態、電廠點源係數皆是);
  TEDS13 只是未來升級選項(見待辦 1),目前任何計算都沒用到。
- 排放只計 ICE 尾氣(`INCLUDE_EV_NONEXHAUST=False`),非排氣(煞車/輪胎)全動力系統不計。
- 現行可投稿結果(4 電網路徑版,僅供 SI 穩健性)完整存於 `../code/結果/韌性重建/`。
