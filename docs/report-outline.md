# 書面報告素材

圖表在 `results/` 下，數字的完整出處與限制見 README 的「評估與結論」。引用句可以直接用，改寫時保留「相關」「上過前 200 名的遊戲」這類範圍限定。

## 1 研究動機與目的

- 內容：沿用提案的研究動機與研究目的 1–6。
- 引用句：「本研究的對象是 2016–2023 年發售、且曾進入 Twitch 每月前 200 名的遊戲。」

## 2 資料與前處理

- 內容：資料來源（README「資料」）、名稱對應、相對月份對齊、搶先體驗判定、非遊戲分類排除。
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

## 4 熱度變化（目的 1）

- 圖：`describe/twitch_curve.png`、`describe/twitch_peak_month.png`、`describe/twitch_examples.png`
- 重點數字：在榜比例第 0 月 76%、第 1 月 51%、第 2 月 25%；67% 的遊戲高峰在發售當月。
- 引用句：「多數遊戲在發售後兩個月內就退出前 200 名，熱度高度集中在發售初期。」

## 5 類型比較（目的 3）

- 圖：`describe/igdb_genre_share.png`、`describe/igdb_genre_months.png`、`describe/igdb_theme_months.png`
- 表：`evaluation/category_compare.csv`
- 重點數字：當月在榜至少 20 款的類型中，射擊 0.16% 最高、指向點擊 0.04% 最低；運動類型在榜月數中位數 3 個月、寫實題材 4 個月；29 個類別中 13 個「發售當月占比」和「持續上榜」方向不同。
- 引用句：「各類型的發售當月占比分布大幅重疊，發售時受關注的類型不一定比較能持續上榜。」

## 6 熱度曲線與遊戲特徵（目的 5）

- 圖：`clustering/curves.png`、`evaluation/group_label.png`
- 表：`evaluation/factors.csv`、`evaluation/factor_sensitivity.csv`、README「關聯規則」的規則表
- 重點數字：期待度與發售當月占比 Spearman 0.45；期待度高 → 多月在榜提升度 1.38（空值當 0，`rules/rules_hypes_zero.csv`）與 1.76（空值當缺值，`rules/rules_hypes_missing.csv`）；多人模式正例率 21%、其他 4%；獨立 3%、其他 20%。
- 引用句：「期待度高與有多人模式的遊戲較常在榜較久，冒險與獨立類型較少。」
- 引用句：「分群是連續分布上的切法，穩固的是由短到長的順序，而不是群的界線。」

## 7 初期表現與預測模型（目的 2、4、6）

- 圖：`classification/pr_curves.png`、`classification/rf_importance.png`、`classification/threshold_sensitivity.png`
- 表：README「分類模型」的結果表、`classification/metrics.csv`、`classification/bootstrap.csv`、`classification/train_positive_rates.csv`
- 重點數字：第 1 月在榜者正例率 22%、不在榜者 0.4%；RandomForest 第 1 個月版本 PR 下面積 0.771、精確率 70%、召回率 62%；全猜負 0.108。
- 引用句：「以發售當月及次月的 Twitch 指標搭配 IGDB 屬性，模型分辨持續上榜遊戲的能力明顯優於全猜負。」
- 引用句：「模型只適用於發售初期就進入前 200 名的遊戲。」

## 8 Steam 驗證

- 圖：`describe/steam_curves.png`、`describe/steam_retention.png`
- 重點數字：第 12 個月在線人數相對第 1 個月的中位數，仍在榜的 68 款是 49%（`describe/steam_curves.csv`，圖上的線），不加在榜條件的 764 款是 31%（`describe/steam_curves_unconditional.csv`）；在榜月數與在線人數留存的 Spearman -0.01（737 款）。
- 引用句：「Twitch 上持續上榜的遊戲，Steam 在線人數不一定留得比較好。」
- 引用句：「現有資料無法判斷 Twitch 熱度與 Steam 在線人數何者先達到高峰。」

## 9 結論、限制與後續方向

- 表：README「評估與結論」的總表、限制表、後續方向。
- 引用句：「本研究的結果是相關性，不能推論直播造成銷量或人氣。」
