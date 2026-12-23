\# 遊戲直播長紅熱度預測模型（Weka 實驗紀錄）



本模組對應研究目的 \*\*03：建立遊戲直播熱度預測模型\*\*，透過遊戲靜態特徵與發售初期（前 2 個月）的 Twitch 直播表現，預測遊戲於發售後 4–12 個月內是否能持續維持熱門（`persistent\_top200`）。



\---



\## 1. 資料切分與防洩漏設計



為模擬真實世界「用過去預測未來」並避免時間洩漏（Time Leakage），由 `scripts/05\_evaluation/export\_weka\_arff.py` 產出獨立的訓練與測試集（對應 Holdout Method）：



\* \*\*訓練集 (`results/weka\_train.arff`)\*\*：2016–2019 年發售遊戲，共 \*\*620 筆\*\*、75 個特徵。

\* \*\*緩衝期\*\*：跳過 2020 年，避開跨年重疊與疫情異常波動。

\* \*\*測試集 (`results/weka\_test.arff`)\*\*：2021–2023 年發售遊戲，共 \*\*430 筆\*\*（`no`: 384 筆、`yes`: 46 筆，長紅正例僅佔 \*\*10.7%\*\*，具明顯 Class Imbalance 問題）。

\* \*\*防洩漏原則\*\*：所有資料平衡與特徵篩選皆透過 Weka 的 `FilteredClassifier` 封裝，確保前處理\*\*僅作用於訓練集\*\*，測試集完全維持原始分布。



\---



\## 2. 實驗一：四種基準分類演算法比較



在未做資料平衡、使用全部 75 個特徵與 `Supplied test set` 條件下，比較四種經典分類流派（指標皆針對少數正例 `yes`）：



| 分類演算法（對應流派） | 整體 Accuracy | `yes` Precision | `yes` Recall | `yes` F-Measure | `yes` ROC Area | TP / FN / FP |

| :--- | :---: | :---: | :---: | :---: | :---: | :---: |

| \*\*RandomForest\*\*（整合學習 / Bagging） | \*\*93.95%\*\* | \*\*0.813\*\* | 0.565 | \*\*0.667\*\* | \*\*0.911\*\* | 26 / 20 / \*\*6\*\* |

| \*\*J48\*\*（決策樹 / C4.5） | 89.07% | 0.491 | 0.587 | 0.535 | 0.709 | 27 / 19 / 28 |

| \*\*NaiveBayes\*\*（樸素貝氏） | 86.98% | 0.429 | \*\*0.652\*\* | 0.517 | 0.853 | \*\*30\*\* / \*\*16\*\* / 40 |

| \*\*IBk\*\*（懶惰學習 / k-NN） | 77.67% | 0.216 | 0.413 | 0.284 | 0.617 | 19 / 27 / 69 |



\* \*\*小結\*\*：`RandomForest` 綜合區辨力最強（ROC Area 0.911、Precision 0.813），但受類別不平衡影響偏向保守（漏抓 20 款）；`IBk` 因 75 維特徵產生維度災難，表現最弱。



\---



\## 3. 實驗二：類別不平衡（Class Imbalance）處理對照



以基準最強的 \*\*`RandomForest`\*\* 為底層分類器，透過 `FilteredClassifier` 比較兩種資料平衡策略：



| 實驗設定 | 整體 Accuracy | `yes` Precision | `yes` Recall | `yes` F-Measure | `yes` ROC Area | TP / FN / FP |

| :--- | :---: | :---: | :---: | :---: | :---: | :---: |

| \*\*原始 RandomForest\*\*（未平衡） | \*\*93.95%\*\* | \*\*0.813\*\* | 0.565 | \*\*0.667\*\* | 0.911 | 26 / 20 / \*\*6\*\* |

| \*\*RF + ClassBalancer\*\*（實例加權） | 91.86% | 0.608 | 0.674 | 0.639 | \*\*0.916\*\* | 31 / 15 / 20 |

| \*\*RF + SpreadSubsample (`-M 1.0`)\*\*（欠採樣 1:1） | 84.88% | 0.404 | \*\*0.870\*\* | 0.552 | 0.906 | \*\*40\*\* / \*\*6\*\* / 59 |



\* \*\*小結\*\*：

&#x20; \* \*\*`ClassBalancer`（最終主力模型定案）\*\*：在不刪減樣本的前提下調高少數類權重，將 Recall 從 56.5% 提升至 \*\*67.4%\*\*，同時維持 \*\*60.8%\*\* 精確率與全場最高 \*\*0.916 ROC Area\*\*。

&#x20; \* \*\*`SpreadSubsample`（1:1 欠採樣）\*\*：Recall 大幅提升至 \*\*87.0%\*\*（僅漏抓 6 款），但 Precision 降至 40.4%，清楚呈現 Precision 與 Recall 的消長關係。



\---



\## 4. 實驗三：特徵重要性與特徵組合比較



\### (1) 單一特徵重要性排序（Information Gain Top 10）

透過 `Select attributes`（`InfoGainAttributeEval`）計算各特徵對長紅的資訊增益，前 9 名皆為\*\*發售頭兩個月（m0、m1）的直播指標\*\*，第 10、11 名則為關鍵遊戲屬性：



1\. `early\_m0\_Avg\_channels\_share` (0.1439)

2\. `early\_m0\_Avg\_viewers\_share` (0.1391)

3\. `early\_m1\_Avg\_viewers\_share` (0.1256)

4\. `early\_m1\_Avg\_channels\_share` (0.1144)

5\. `early\_m0\_m1\_hits` (0.1118)

6\. `early\_m0\_Streamers` (0.1082)

7\. `early\_m1\_Streamers` (0.0773)

8\. `early\_m1\_Peak\_viewers` (0.0544)

9\. `early\_m0\_Peak\_viewers` (0.0538)

10\. `genre\_indie` (0.0537) \*(第 11 名為 `mode\_multiplayer`, 0.0472)\*



\### (2) 全特徵 vs. 去冗餘精選特徵（`CfsSubsetEval`）

透過 `FilteredClassifier` 搭配 `AttributeSelection`（`CfsSubsetEval` + `BestFirst`）自動去除冗餘指標，將 75 個特徵精簡為 \*\*11 個核心特徵\*\*（`genre\_indie`, `genre\_racing`, `mode\_multiplayer`, `perspective\_auditory`, `early\_m0\_Avg\_viewers\_share`, `early\_m0\_Avg\_channels\_share`, `early\_m0\_Streamers`, `early\_m1\_Avg\_viewers\_share`, `early\_m1\_Avg\_channels\_share`, `early\_m1\_Peak\_viewers`, `early\_m0\_m1\_hits`）：



| 特徵組合（底層皆為 RandomForest） | 特徵數 | 整體 Accuracy | `yes` Precision | `yes` Recall | `yes` F-Measure | `yes` ROC Area | TP / FN / FP |

| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |

| \*\*全特徵（原始 RF）\*\* | 75 | \*\*93.95%\*\* | \*\*0.813\*\* | \*\*0.565\*\* | \*\*0.667\*\* | \*\*0.911\*\* | 26 / 20 / 6 |

| \*\*精選特徵（AttributeSelection + RF）\*\* | \*\*11\*\* | 93.49% | 0.781 | 0.543 | 0.641 | 0.902 | 25 / 21 / 7 |



\* \*\*小結\*\*：移除 85% 特徵後，準確率僅微降 0.46%（只多漏 1 款），證明這 11 個特徵已涵蓋絕大多數預測力；因全特徵版本仍略勝一籌，最終主力模型維持全特徵設定。



\---



\## 5. 可解釋規則與商業結論（J48 決策樹萃取）



結合 `J48` 決策樹分支，可整理出給業務端與行銷團隊參考的 \*\*IF-THEN 篩選條件\*\*：



\* \*\*基本門檻\*\*：若發售頭兩個月未連續進入 Top 200（`early\_m0\_m1\_hits <= 1`），幾乎無法成為長紅遊戲（長紅機率僅約 \*\*1.3%\*\*）。

\* \*\*高潛力黃金組合\*\*：

&#x20; > `IF` 頭兩月連續上榜 (`early\_m0\_m1\_hits > 1`)

&#x20; > `AND` 第 1 個月頻道佔比 > 0.4% (`early\_m1\_Avg\_channels\_share > 0.004`)

&#x20; > `AND` 具備多人模式 (`mode\_multiplayer = 1`)

&#x20; > `AND` 非獨立遊戲 (`genre\_indie = 0`)

&#x20; > `THEN` 長紅機率高達 \*\*86%\*\*。

