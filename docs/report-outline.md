# 書面報告素材

圖表在 `results/` 下，數字的完整出處與限制見 [評估與結論](analysis.md#評估與結論)。引用句可以直接用，改寫時保留「相關」「上過前 200 名的遊戲」這類範圍限定。

## 1 研究動機與目的

- 內容：沿用提案的研究動機與研究目的 1–6。
- 引用句：「本研究的對象是 2016–2023 年發售、且曾進入 Twitch 每月前 200 名的遊戲。」

## 2 資料與前處理

- 內容：資料來源（[資料](../README.md#資料)）、名稱對應、相對月份對齊、搶先體驗判定、非遊戲分類排除。
- 重點數字：研究範圍 1,381 款遊戲（`clustering/groups.csv`）；Steam 驗證用的對齊樣本 854 款（`describe/steam_peak_timing_summary.csv`）。
- 匹配情形（`data/processed/`）：`games.csv` 有 1,016 款配到 Steam，其中 964 款的 AppID 在 `steamcharts_clean.csv`，`panel_monthly.csv` 有在線人數的是 957 款。
- 來源筆數：`steam_clean.csv` 有 1,027 個 AppID、`steamcharts_clean.csv` 有 971 個；一款遊戲可有多個 AppID，這兩個數字不是遊戲款數。
- 引用句：「不同年份的觀看量以占全平台當月總量的比例比較。」
- 引用句：「掉出前 200 名的月份視為缺值，不當成 0。」

## 3 研究方法

- 內容：描述分析、熱度曲線分群（KMeans，EM 對照）、關聯規則（apriori）、分類（決策樹、RandomForest、NaiveBayes）。
- 圖表：`clustering/stability.png`
- 重點數字：k = 3 時 10 個種子的平均 adjusted Rand index 0.93；分類樣本 1,138 款，訓練 620、不使用 130、測試 388。
- 引用句：「標籤定義為發售後第 4–12 月至少 6 個月在前 200 名。」
- 與提案的差異要寫明：提案列的工具是 Weka、R、Excel，實作用 Python；決策樹是 CART 不是 C4.5。

### 方法對照表

任務類型說明方法的用途，學習方式說明是否以已知標籤訓練。前處理依資料清理、整合、縮減與轉換標示。`data/processed/` 的連結指向本機前處理輸出。 [Han、Kamber 與 Pei，第 3 章 Data Preprocessing](https://hanj.cs.illinois.edu/bk3/bk3_slidesindex.htm)

| 專案部分 | 方法與實作 | 任務類型 | 學習方式 | 程式 | 輸出 |
|---|---|---|---|---|---|
| 前處理／去重和修正 | pandas 依遊戲與月份去重、移除非遊戲分類、標準化型別。Steam 評論在已知觀察窗內的空月補 0 | 資料前處理／資料清理 | 不適用 | [clean.py](../scripts/02_preprocessing/clean.py) | [twitch_clean.csv](../data/processed/twitch_clean.csv)<br>[steam_reviews_clean.csv](../data/processed/steam_reviews_clean.csv) |
| 前處理／合併與選欄 | 用名稱對照、Twitch 分類編號和 Steam AppID（應用程式編號）跨來源對應，移除研究範圍外的列，保留指定欄位 | 資料前處理／資料整合、資料縮減（屬性子集選擇） | 不適用 | [mapping.py](../scripts/01_collection/mapping.py)<br>[clean.py](../scripts/02_preprocessing/clean.py) | [igdb_clean.csv](../data/processed/igdb_clean.csv)<br>[steam_clean.csv](../data/processed/steam_clean.csv) |
| 轉換／特徵與月面板 | 占比正規化（以當月平台量縮放）、multi-hot（多標籤各用一個 0/1 欄位）、相對月份對齊、上榜月數彙整 | 資料前處理／資料轉換、資料整合 | 不適用 | [clean.py](../scripts/02_preprocessing/clean.py)<br>[tables.py](../scripts/03_transformation/tables.py) | [games.csv](../data/processed/games.csv)<br>[panel_monthly.csv](../data/processed/panel_monthly.csv) |
| 描述分析 | 中位數與四分位（第 25、50、75 百分位），Spearman 等級相關（比較排名的單調關係），Steam 指標對第 1 個月取比值 | 描述型／統計描述 | 不適用 | [twitch_describe.py](../scripts/04_mining/twitch_describe.py)<br>[igdb_describe.py](../scripts/04_mining/igdb_describe.py)<br>[steam_describe.py](../scripts/04_mining/steam_describe.py) | [twitch_metric_correlation.csv](../results/describe/twitch_metric_correlation.csv)<br>[igdb_hypes.csv](../results/describe/igdb_hypes.csv)<br>[steam_retention.csv](../results/describe/steam_retention.csv) |
| 熱度曲線分群 | scikit-learn KMeans（K 平均分群），GaussianMixture（高斯混合模型，採 EM 期望值最大化）、min–max 最小最大正規化與 13 個月視窗作對照；ARI（調整後蘭德指數）比較分組一致度 | 描述型／分群與穩定性評估 | 非監督式 | [clustering.py](../scripts/04_mining/clustering.py) | [groups.csv](../results/clustering/groups.csv)<br>[stability.csv](../results/clustering/stability.csv)<br>[comparison.csv](../results/clustering/comparison.csv) |
| 關聯規則 | 期待度等頻離散化（依排名切成約等量的組別），mlxtend Apriori（逐層找頻繁項目集）與 association_rules（產生關聯規則），並以支持度、信賴度、提升度及 Wilson 比例區間呈現 | 描述型／關聯分析。資料前處理／資料轉換 | 非監督式（探索項目共現，群別作為規則後件） | [rules.py](../scripts/04_mining/rules.py) | [rules_hypes_zero.csv](../results/rules/rules_hypes_zero.csv)<br>[rules_hypes_missing.csv](../results/rules/rules_hypes_missing.csv) |
| 分類資料轉換 | one-hot（單值類別展開成 0/1 欄位）、連續變數以訓練集三分位離散化、觀眾占比取對數 | 資料前處理／資料轉換 | 不適用 | [classify_data.py](../scripts/04_mining/classify_data.py)<br>[classify_models.py](../scripts/04_mining/classify_models.py) | [features.csv](../results/classification/features.csv) |
| 分類 | scikit-learn CART（分類與迴歸樹）、RandomForest（隨機森林）、CategoricalNB（類別型樸素貝氏），決策樹用分層五折交叉驗證選修剪強度 | 預測型／分類 | 監督式 | [classify_models.py](../scripts/04_mining/classify_models.py)<br>[classify.py](../scripts/04_mining/classify.py) | [predictions.csv](../results/classification/predictions.csv)<br>[tree_rules.txt](../results/classification/tree_rules.txt) |
| 評估 | 時間切分測試、混淆矩陣、PR（精確率與召回率）曲線與平均精確率、bootstrap（有放回重抽樣）區間與配對比較，跨方法方向與門檻敏感度 | 預測型／分類評估。描述型／跨方法比較。統計推論／重抽樣區間 | 受評分類模型為監督式，跨方法比較與重抽樣區間不適用 | [classify.py](../scripts/04_mining/classify.py)<br>[classify_figures.py](../scripts/04_mining/classify_figures.py)<br>[evaluate.py](../scripts/05_evaluation/evaluate.py) | [metrics.csv](../results/classification/metrics.csv)<br>[bootstrap.csv](../results/classification/bootstrap.csv)<br>[factor_sensitivity.csv](../results/evaluation/factor_sensitivity.csv) |
| 直播時數變化 | 頻道占比按相對月份取中位數及四分位，並列觀眾榜的在榜率 | 描述型／統計描述 | 不適用 | [twitch_describe.py](../scripts/04_mining/twitch_describe.py) | [twitch_channels_curve.csv](../results/describe/twitch_channels_curve.csv) |
| 實況主數量與最高觀看人數 | 同日曆月百分位、按標籤分組的箱型圖與 Spearman 等級相關 | 描述型／統計描述 | 不適用 | [early_performance.py](../scripts/05_evaluation/early_performance.py) | [early_streamers.csv](../results/evaluation/early_streamers.csv)<br>[early_peak_viewers.csv](../results/evaluation/early_peak_viewers.csv) |
| 類型與題材的頻道占比 | 第 0 月在榜遊戲依多值標記分組，比較中位數及四分位 | 描述型／統計描述 | 不適用 | [igdb_describe.py](../scripts/04_mining/igdb_describe.py) | [igdb_genre.csv](../results/describe/igdb_genre.csv)<br>[igdb_theme.csv](../results/describe/igdb_theme.csv) |
| 初期與後續觀看人數 | 逐月 Spearman 等級相關，並列只用在榜實測值及用第 200 名占比代入落榜 | 描述型／統計描述與敏感度分析 | 不適用 | [early_performance.py](../scripts/05_evaluation/early_performance.py) | [early_later_viewers.csv](../results/evaluation/early_later_viewers.csv) |
| 初期 Steam 好評率 | 累計好負評、好評率、分組四分位與 Spearman 等級相關，比較最低評論數門檻 | 描述型／統計描述與敏感度分析 | 不適用 | [early_performance.py](../scripts/05_evaluation/early_performance.py)<br>[samples.py](../scripts/04_mining/samples.py) | [early_steam_approval.csv](../results/evaluation/early_steam_approval.csv) |
| Steam 玩家指標的類型、題材及模式 | 按 IGDB 標記分組，以好評率及初期在線人數的中位數與四分位對照全體 | 描述型／統計描述 | 不適用 | [steam_describe.py](../scripts/04_mining/steam_describe.py) | [steam_player_preferences.csv](../results/describe/steam_player_preferences.csv) |

## 4 熱度變化（目的 1）

- 圖：`describe/twitch_curve.png`、`describe/twitch_channels_curve.png`、`describe/twitch_peak_month.png`、`describe/twitch_examples.png`
- 重點數字：在榜比例第 0 月 76%、第 1 月 51%、第 2 月 25%。67% 的遊戲高峰在發售當月。第 0、2、12 月在榜者的平均頻道數占比中位數為 0.055%、0.112%、0.091%，各用 1,045、345、177 款遊戲。
- 引用句：「以平均頻道數占比近似直播時數占比。未取整的平均數可乘上當月時數換算，來源整數精度會影響低頻道數的估計。曲線限各月依觀眾量排名進榜的遊戲。」
- 引用句：「多數遊戲在發售後兩個月內就退出前 200 名，熱度高度集中在發售初期。」

## 5 類型比較（目的 3）

- 圖：`describe/igdb_genre_share.png`、`describe/igdb_genre_months.png`、`describe/igdb_theme_months.png`、`describe/igdb_genre_channels_share.png`、`describe/igdb_theme_channels_share.png`
- 表：`evaluation/category_compare.csv`
- 重點數字：當月在榜至少 20 款的類型中，射擊 0.16% 最高、指向點擊 0.04% 最低；運動類型在榜月數中位數 3 個月、寫實題材 4 個月；29 個類別中 13 個「發售當月占比」和「持續上榜」方向不同。
- 引用句：「各類型的發售當月占比分布大幅重疊，發售時受關注的類型不一定比較能持續上榜。」
- 頻道占比中位數：全體 0.055%，射擊 0.101%（249 款）與潛行 0.125%（67 款）在各自比較中居首。多數類別的四分位範圍重疊，樣本限發售當月在觀眾量前 200 名。

## 6 熱度曲線與遊戲特徵（目的 5）

- 圖：`clustering/curves.png`、`evaluation/group_label.png`
- 表：`evaluation/factors.csv`、`evaluation/factor_sensitivity.csv`、[關聯規則](analysis.md#關聯規則)的規則表
- 重點數字：期待度與發售當月占比 Spearman 0.45；期待度高 → 多月在榜提升度 1.38（空值當 0，`rules/rules_hypes_zero.csv`）與 1.76（空值當缺值，`rules/rules_hypes_missing.csv`）；多人模式正例率 21%、其他 4%；獨立 3%、其他 20%。
- 引用句：「期待度高與有多人模式的遊戲較常留在觀眾榜，冒險與獨立類型較少。實況主面向只比較觀眾榜內的類型與題材的開播供給，期待度與遊玩模式缺直接的開播分析。」
- 引用句：「分群是連續分布上的切法，穩固的是由短到長的順序，而不是群的界線。」
- Steam 好評率與 Twitch 後期持續上榜：`evaluation/early_steam_approval.csv`。發售當月及下月合計至少 20 則評論，正例 62 款的好評率中位數 82.4%［71.8–90.6%］，負例 676 款為 83.9%［73.5–91.8%］。10、20、50、100 則門檻的 Spearman 均約 −0.03。
- Steam 玩家指標與類型、題材及模式：`describe/steam_player_preferences.csv`。首 12 月評論至少 20 則的 844 款，好評率中位數 84.4%，平台跳躍 92.8%。前 3 個完整月都有在線人數的 798 款，典型在線人數中位數 406 人，寫實題材 2,057 人，大型多人線上 1,670 人。在線人數維持絕對數，受發售年份組成影響。
- 遊玩時間只有抓取當下的累計值，沒有發售初期資料。

## 7 初期表現與預測模型（目的 2、4、6）

- 圖：`classification/pr_curves.png`、`classification/rf_importance.png`、`classification/threshold_sensitivity.png`、`evaluation/early_streamers.png`、`evaluation/early_peak_viewers.png`
- 表：[分類模型結果表](analysis.md#結果)、`classification/metrics.csv`、`classification/bootstrap.csv`、`classification/train_positive_rates.csv`
- 重點數字：第 1 月在榜者正例率 22%、不在榜者 0.4%；RandomForest 第 1 個月版本 PR 下面積 0.771、精確率 70%、召回率 62%；全猜負 0.108。
- 引用句：「以發售當月及次月的 Twitch 指標搭配 IGDB 屬性，模型分辨持續上榜遊戲的能力明顯優於全猜負。」
- 引用句：「模型只適用於發售初期就進入前 200 名的遊戲。」
- 實況主數量與最高觀看人數：第 0、1 月分別按同一日曆月的在榜研究遊戲排名。兩項指標的百分位都以正例較高。實況主數量 Spearman 0.37、0.41，最高觀看人數 0.24、0.29。
- 後續觀看人數：`evaluation/early_later_viewers.csv`。第 4–12 月只比在榜者，Spearman 為 0.45–0.58，各月 158–215 款；落榜以當月第 200 名占比上限代入，為 0.25–0.31，每月 1,138 款。前者只代表留在榜上的遊戲，後者用上限代替未知真值，排序也可能改變。正相關限這兩種指定處理，完整樣本真值的方向仍未知。

## 8 Steam 驗證

- 圖：`describe/steam_curves.png`、`describe/steam_retention.png`
- 重點數字：第 12 個月在線人數相對第 1 個月的中位數，仍在榜的 68 款是 49%（`describe/steam_curves.csv`，圖上的線），不加在榜條件的 764 款是 31%（`describe/steam_curves_unconditional.csv`）；在榜月數與在線人數留存的 Spearman -0.01（737 款）。
- 引用句：「Twitch 上持續上榜的遊戲，Steam 在線人數不一定留得比較好。」
- 引用句：「Twitch 與 Steam 都只有月資料。判斷何者先達到高峰需要日或週資料。」

## 9 結論、限制與後續方向

- 表：[總表](analysis.md#總表)、[限制表](analysis.md#限制與效度威脅)、[後續方向](analysis.md#後續方向)與[提案對照表](analysis.md#提案對照表)，另有 `evaluation/proposal_coverage.csv`。
- 引用句：「本研究的結果是相關性，不能推論直播造成銷量或人氣。」
