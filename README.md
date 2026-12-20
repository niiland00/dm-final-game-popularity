# dm-final-game-popularity

從 Twitch 實況資料出發，研究遊戲在 Twitch 上的熱度表現，以及它和遊戲本身特徵、後續玩家熱度之間的關係。範圍是 2016–2023 年發售的遊戲。

## 研究方向

```mermaid
flowchart TD
    T["Twitch 實況資料（主體）<br/>熱門程度、話題性、熱度隨時間的變化"]
    F["IGDB／Steam 的遊戲特徵<br/>類型、題材、遊玩模式、期待度、評分、價格"]
    V["SteamCharts 在線人數、Steam 每月評論數<br/>玩家與買家的趨勢"]
    T -- 用遊戲特徵解釋：什麼樣的遊戲容易紅 --> F
    T -- 用玩家趨勢驗證：直播熱度和玩家趨勢是否呼應 --> V
```

| 資料 | 角色 |
|---|---|
| Twitch | 研究主體：每款遊戲在 Twitch 上的熱度與變化 |
| IGDB | 遊戲特徵：類型、題材、遊玩模式、視角、系列作、發售前期待度、評分；也是 Twitch 接到 Steam 的橋梁 |
| Steam | 驗證趨勢：在線人數與每月評論數；補 IGDB 沒有的價格、是否免費 |

### Twitch 指標

| 概念 | 用什麼衡量 |
|---|---|
| 熱門 | 觀眾量：平均觀看人數 |
| 話題性 | 實況主數量，或最高觀看人數除以平均觀看人數 |
| 觀眾集中度 | 平均每個頻道的觀眾數（`Avg_viewer_ratio`） |

`Hours_watched` 幾乎等於 `Avg_viewers` 乘上當月時數，`Hours_streamed` 和 `Avg_channels` 也是，實況主數與頻道數又高度相關。這些欄位不要一起放進模型，否則會互相搶解釋力。

各遊戲的數字要除以 Twitch 平台當月總量（`twitch_global_monthly.csv`），換成占全平台的比例，不同年份才能比較。

### 分析順序

提案的研究目的 1–5 是探索與描述，目的 6 的預測模型最後做：

1. 發售前後的直播熱度變化
2. 直播數據與後續人氣的關係
3. 不同類型的熱門程度
4. 發售初期表現對後續人氣的影響
5. 容易受到關注的遊戲特徵
6. 用前面的結果定義「熱門」、挑選特徵，建立預測模型，再拿模型挑出的重要因素和前面的分析對照

### 分析時要守的限制

- 預測模型的特徵只能用發售初期的資料，標籤來自之後的月份，兩段時間不能重疊。Steam 的評論總數、擁有者數這類抓取當下的累計值不能當特徵。
- 研究對象是進過 Twitch 每月前 200 名的遊戲，也就是至少熱門過一次的遊戲。能預測的是已上榜遊戲之後的熱度走向，不能預測沒上過榜的遊戲會不會紅。
- 描述、關聯規則、分群用全部樣本。分類預測只用發售當月或下個月就在前 200 名的遊戲，也就是 `games.csv` 的 `early_top200` 為 1 的列；發售後才上榜的慢熱型遊戲，能進樣本是因為已知它後來熱門了，放進預測模型等於偷看答案。
- `games.csv` 有些欄位不能當預測特徵，分析時要先拿掉：

  | 欄位 | 原因 |
  |---|---|
  | `rating`、`aggregated_rating`、`total_rating` 與各自的 `_count`、`steam_metacritic_score` | 發售後才有的評價 |
  | `steam_price`、`steam_is_free`、`steam_dlc_count`、`steam_achievements`、`steam_supported_languages`、`is_series` | 抓取當下的值；有些遊戲後來才轉免費 |
  | `twitch_peak_month`、`twitch_months_in_top200` | 取相對月份 0–12 的全期結果，預測時點還不知道 |
  | `twitch_months_observed` | 榜單涵蓋月數，由發售月和榜單截止月算出；只用來篩選完整樣本 |
  | `twitch_share_month3_to_month1` | 第 1 個月結束時還不知道；第 3 個月的對照版本也沒採用 |

  分類的「後期持續上榜」標籤另外定義：相對月份 4–12 至少 6 個月在榜。

  `is_series` 會偷看到未來：Among Us 在 2018 年發售時不是系列作，後來才出衍生作，欄位卻是 1。
- 做 Steam 驗證，也就是比較 Twitch 和 SteamCharts 或評論時，只用 `games.csv` 的 `steam_aligned` 為 1 的遊戲。`panel_monthly.csv` 同一列的 Twitch 是首發後第 N 個月，Steam 是 Steam 上架後第 N 個月，兩個發售日差距大的遊戲，這兩者不是同一段時間。只做 Twitch 分析時全部遊戲照用。
- 結論是相關，不能說成直播造成銷量或人氣。
- 遊戲掉出前 200 名的月份沒有數字，記成「低於當月第 200 名」，不要當成 0。
- 發售前就進前 200 名的遊戲不多，而且混有搶先體驗、其他平台先發售與同名誤配，「發售前」的分析要先清理。
- Twitch 前 200 名混有 Just Chatting、Music、Art、Slots 這類非遊戲分類，前處理第一步要拿掉。

### 分析設計

```mermaid
flowchart LR
    D["描述分析<br/>熱度怎麼變化"] --> C["熱度曲線分群<br/>第 0–9 月的曲線"]
    C --> R["關聯規則<br/>遊戲特徵 → 群別"]
    E["發售初期資訊<br/>第 0–1 月的 Twitch、發售時的遊戲屬性"] --> M["分類<br/>後期是否持續上榜"]
```

分群與分類是兩條分開的線：群別由第 0–9 月的曲線算出，不當分類特徵。

#### 後續人氣

標籤是「後期持續上榜」：發售後第 4–12 月至少 6 個月在前 200 名，不要求連續。只用 Twitch，Steam 只做驗證。

#### 熱度曲線分群

- 第 0–9 月「從未上榜」和「只上榜 1 個月」的遊戲直接標成兩組，不進演算法。
- 其餘遊戲每月取兩個值：是否在榜（0/1），以及榜內強度 `log(實測占比 / 第 200 名占比)` 的非負部分，落榜記 0。
- scikit-learn 的 KMeans 為主、GaussianMixture（EM，期望值最大化）對照，比較不同群數與亂數種子的穩定性。
- 第 0–12 月完整的遊戲另跑 13 個月版本對照。

#### 關聯規則

- mlxtend 的 `apriori` 與 `association_rules`，一款一列，只保留結論是群別的規則。
- 前件只放遊戲特徵。連續欄位（期待度）等頻三分，類型、題材、模式、視角維持有／無。
- 最低支持度試 2% 與 5%。每條規則列共同筆數、支持度、信賴度、群別基準率、提升度。
- 期待度 `hypes` 的缺值分別當 0 和當缺值各跑一次。

#### 分類

| 項目 | 設定 |
|---|---|
| 樣本 | `early_top200` = 1 且第 0–12 月榜單完整涵蓋（`twitch_months_observed` = 13），約 1,138 款，正例約 12.6% |
| 預測時點 | 主版本在第 1 個月結束，只用第 0–1 月的 Twitch 資訊和發售時就知道的遊戲屬性；對照版本在第 3 個月結束，可用第 0–3 月 |
| 基準 | 「全猜負」；對照版本另加「第 3 個月還在榜就猜正例」 |
| 不當特徵 | 事後欄位（見上面「分析時要守的限制」）、第 3 對第 1 月比值、分群結果、依後期結果挑出的規則；抓取當下價格衍生的欄位要先確認時間點 |
| 切分 | 依發售時間切訓練與測試，訓練遊戲的第 12 月在測試期開始前結束；特徵、切點、重抽樣、模型設定只用訓練資料決定 |
| 模型 | 決策樹、RandomForest、NaiveBayes 用同一切分。觀眾量與實況台數相關 0.79，NaiveBayes 的特徵要精簡 |
| 指標 | 測試集正例率、混淆矩陣、正例精確率與召回率、PR 曲線下面積 |
| 敏感度 | 標籤門檻 4–8 個月，主結果用 6 |

## 資料夾

| 路徑 | 放什麼 |
|---|---|
| `scripts/01_collection/` | 資料蒐集：抓取原始資料 |
| `scripts/02_preprocessing/` | 前處理：清理缺值與重複、統一格式 |
| `scripts/03_transformation/` | 轉換：合併資料、產生分析用的欄位 |
| `scripts/04_mining/` | 探勘：描述分析、分群、關聯規則、分類與預測模型 |
| `scripts/05_evaluation/` | 評估與呈現：跨方法對照、畫圖 |
| `results/` | 產出的圖表與分析結果 |
| `docs/` | 書面報告的素材 |
| `data/raw/` | 原始資料，由程式抓到本機，不進 git |
| `data/processed/` | 清理、合併後的分析用資料，不進 git |

## 開始使用

1. 安裝 [uv](https://docs.astral.sh/uv/)。
2. 到 [Twitch 開發者後台](https://dev.twitch.tv/console/apps)註冊一個應用程式，取得 Client ID 與 Client Secret，抓 IGDB 資料與 Twitch 分類編號要用。
3. 把 `.env.example` 複製成 `.env`，填入這兩個值。`.env` 不會進 git。
4. 抓資料：

```
uv run scripts/01_collection/init_data.py
```

已經有的檔案會跳過，中斷後重跑就會接著抓。SteamCharts 與 Steam 評論數要逐款抓取，每秒最多一個請求，第一次分別約需 30 分鐘與 20 分鐘。

IGDB 每次都抓最新內容，筆數可能與表中不同。要讓全組的結果一致，就由一個人抓好，把 `igdb_games_2016_2023.csv` 放進其他人的 `data/raw/`。檔名裡的 2016–2023 是研究期間：除了首次發售日落在期間內的遊戲，也收搶先體驗在期間內開始、正式版較晚或還沒有的遊戲（IGDB 沒記 Early Access 的付費測試靠對照表指定的遊戲補收）。舊版抓的檔案沒有後者，要刪掉重抓。

## 資料

| 資料 | 來源 | 檔案 |
|---|---|---|
| Twitch 每月前 200 名遊戲（2016-01 至 2024-09） | [Kaggle](https://www.kaggle.com/datasets/rankirsh/evolution-of-top-games-on-twitch/data)，CC0 | `data/raw/twitch_top_games_monthly.csv` |
| Twitch 平台每月總量（2016-01 至 2024-09） | 同上 | `data/raw/twitch_global_monthly.csv` |
| IGDB 遊戲資訊（127,697 款） | [IGDB API](https://api-docs.igdb.com/) | `data/raw/igdb_games_2016_2023.csv` |
| Twitch 分類編號 | [Twitch Helix API](https://dev.twitch.tv/docs/api/reference/#get-games) | `data/raw/twitch_categories.csv` |
| Steam 遊戲資訊（124,146 款） | [Steam Games Dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset)，MIT | `data/raw/steam_games.csv` |
| SteamCharts 發售後 12 個月在線人數 | [SteamCharts](https://steamcharts.com/) | `data/raw/steamcharts_first_12_months.csv` |
| Steam 每月評論數 | [Steam 商店](https://store.steampowered.com/)的評論圖表 | `data/raw/steam_reviews_monthly.csv` |

使用時要注意：

- Twitch 遊戲榜混用編碼：多數列是 UTF-8，少數列是 cp1252，另有名稱把字元寫成 `<U+00E9>` 這樣的文字。用 `scripts/01_collection/mapping.py` 的 `read_twitch()` 讀；前處理後的 `twitch_clean.csv` 已經轉好。
- Twitch 遊戲榜只有名稱，對應方式是：用 Twitch Helix API 把名稱換成分類編號，再對 IGDB 的 `twitch_game_id`，最後用 IGDB 的 `steam_appid` 接到 Steam。IGDB 的兩個欄位有多個值時以 `|` 分隔。
- Helix 比對名稱不分大小寫與重音符號，標點與空格要相同。有些分類改名後用榜上的舊名查不到，有些查到的是同名的另一個分類，例如原版而不是重製版。
- `scripts/01_collection/twitch_igdb_overrides.csv` 是人工核對的對照表，直接指定 Twitch 名稱對到哪一筆 IGDB，優先於分類編號。`evidence` 是 IGDB 頁面，`from_month`、`until_month` 用在同一個名稱先後指不同遊戲的情況。`twitch_game_id` 是經 Helix 查證的分類編號，查不到就留空；`release_date` 與 `release_date_source` 是修正的發售日與日期的實際出處，有搶先體驗的填各平台最早的開始日；`steam_appid` 有值的遊戲，Steam 也用 `release_date`，只有 Steam 晚到不同月份才開始的遊戲另填 `steam_release_date`（出處是 Steam 評論圖表第一天）；`exclude_reason` 有值的遊戲整個排除，目前有延續舊作的 Counter-Strike 2 與 2016 年的 Minecraft 移植版。只核對了觀看時數較高的遊戲，其他對不到的遊戲不在分析範圍內。發現漏掉或對錯的遊戲就加一列，再重跑抓取與前處理。
- Steam 的 `tags`、`user_score`、`score_rank` 在來源版本裡幾乎沒有值。
- Steam 的評論數、擁有者數、`peak_ccu` 與遊玩時間是抓取當下的數字，不是發售初期的。
- SteamCharts 與 Steam 評論數只抓 2016–2023 年在 Steam 發售或開始搶先體驗、且能對應到 Twitch 前 200 名的遊戲。檔案裡可能有目前選樣以外的遊戲，前處理時排除。
- 研究範圍的 1,027 個 Steam AppID 中，971 個有 SteamCharts 資料；缺的 56 個是頁面固定回傳 HTTP 500，重新抓取的結果可能不同。另有遊戲在發售後某些月份沒有紀錄，欄位是空的。`Month1` 是發售後第一個完整日曆月。`init_data.py` 遇到檔案已存在會跳過，要重試失敗的遊戲請直接重跑：`uv run scripts/01_collection/steamcharts_to_csv.py -o data/raw/steamcharts_first_12_months.csv`。
- Steam 評論數是一款遊戲一個月一列（`Month` 為 UTC 的 `YYYY-MM`），包含所有語言，含發售當月與更早的搶先體驗期間。最後一個月是抓取當月，未滿一個月。沒有評論的月份不會有列，月份並不連續，分析時要補 0。
- Steam 評論數的加總和 `steam_games.csv` 的 `positive`、`negative` 不相等：抓取時間不同，部分遊戲的差距超過三成，兩者不要混用。
- 少數遊戲（剛發售或已下架）的評論圖表只有週彙整或沒有內容，Steam 評論數檔案裡沒有。

## 前處理與轉換

```
uv run scripts/02_preprocessing/run.py
```

讀 `data/raw/`，一次跑完 `02_preprocessing` 與 `03_transformation`，覆蓋 `data/processed/`。同樣的原始檔會得到完全相同的輸出。CSV 是 UTF-8 with BOM，可以直接用 Excel 開。

```mermaid
flowchart LR
    R["data/raw/"] --> C["*_clean.csv<br/>各資料分別清理"]
    C --> G["games.csv<br/>一款一列"]
    C --> P["panel_monthly.csv<br/>一款一個月一列"]
```

| 檔案 | 內容 |
|---|---|
| `twitch_clean.csv` | 對得到研究期間 IGDB 遊戲的榜單列，加上占比 `Avg_viewers_share`、`Avg_channels_share`（除以平台同月總量） |
| `igdb_clean.csv` | 一款遊戲一列；一個分類有多筆 IGDB 時取 Main Game，其次最早發售 |
| `steam_clean.csv` | 研究範圍內的 Steam 遊戲，加 `is_free`；不含評論數、擁有人數、`peak_ccu`、遊玩時間 |
| `steamcharts_clean.csv` | 12 個月寬表，加 `Month3_to_Month1_Avg` |
| `steam_reviews_clean.csv` | 從第一個有評論的月份到抓取前一個月，中間沒有評論的月份補 0。原始檔沒記抓取時間，所以假設每款遊戲自己最後一個有評論的月份就是抓取當月，不納入；很久沒有新評論的遊戲會因此少掉最後一個月 |
| `games.csv` | 分析用：一款遊戲一列 |
| `panel_monthly.csv` | 分析用：一款遊戲一個月一列 |

同一款遊戲同一個月在榜單出現兩次時（改名、同名的兩個分類），只留名次高的一列。

### 月份怎麼對齊

相對月份 0 是發售當月。Twitch 用 `twitch_release_date`：IGDB 的首次發售日，有搶先體驗或 IGDB 日期失真的遊戲由對照表的 `release_date` 修正。逐款查證的範圍是發售日前 4 個月以上就進過前 200 名的遊戲，以及 Steam 評論早於 Steam 發售月的遊戲，結論與來源在 `scripts/01_collection/early_access_review.csv`；搶先體驗的判定規則見下一段，標為查無依據的遊戲不改日期。發售日（有搶先體驗的是開始日）要在 2016-01-01 到 2023-12-31 之間，不在期間內的遊戲排除。搶先體驗早於 2016 年開始的遊戲（例如 Rust、DayZ）和延續舊作一樣排除：它們不是研究期間的新遊戲，Twitch 資料也涵蓋不到發售初期。SteamCharts 與評論用 Steam 的發售日，搶先體驗在 Steam 上進行的遊戲用在 Steam 上開始搶先體驗的日期，所以 `panel_monthly.csv` 同一列的 Twitch 與 Steam 數字可能來自不同的日曆月（`month` 與 `steam_month`）。

搶先體驗的判定規則：任何人付費就能玩、而且一直開放到正式版的版本算搶先體驗，不論名稱是 Early Access、alpha、beta、創始包或贊助者方案，開始日是第一次能這樣付費遊玩的日期。限期的預購測試、正式版前幾天的提前遊玩、免費公開測試、受邀分批的測試與外服先發不算。

免費公開測試不算發售，所以在測試期就能免費玩到的遊戲，第 0 個月是付費存取或正式版開始那個月，不是第一次能玩到的時間；`early_top200` 與曲線特徵描述的可能是成熟期。

SteamCharts 的 `Month1` 是 Steam 發售後第一個完整日曆月：

| Steam 發售日 | `Month{i}` 的相對月份 | 相對月份 0 |
|---|---|---|
| 某月 1 日 | i − 1 | `Month1` |
| 其他日期 | i | 沒有資料 |

SteamCharts 只有 12 個月，相對月份 -3 到 -1 一律空白。

### `games.csv` 欄位

| 欄位 | 說明 |
|---|---|
| `twitch_game_id`、`igdb_id`、`steam_appid` | 三個編號，一款遊戲以 `igdb_id` 識別；對照表指定的遊戲可能沒有 `twitch_game_id`，也可能兩款共用同一個（Overwatch 與 Overwatch 2 都是 515025），合併資料時不要拿它當唯一鍵。對不到 Steam 資料時 `steam_appid` 與所有 `steam_` 欄位空白：可能是沒出 Steam、已下架或不在 Steam 資料集，或 2024 年後才上 Steam，不能一律當成沒出 Steam。有多個 appid 時取 Steam 資料集裡評論數最多的 |
| `name`、`game_type` | IGDB 的名稱與類型 |
| `igdb_release_date`、`twitch_release_date`、`steam_release_date` | IGDB 首次發售日、Twitch 對齊用的發售日、Steam 對齊用的發售日。IGDB 首次發售日不含搶先體驗，正式版較晚的遊戲可能晚於 2023 年 |
| `release_gap_months` | Steam 發售月減 `twitch_release_date` 的月份 |
| `steam_aligned` | 有 Steam 版時，`release_gap_months` 的絕對值小於等於 1 記 1，否則記 0；沒有 Steam 版時空白。Steam 驗證的樣本用它篩 |
| `hypes` | IGDB 的發售前期待度 |
| `rating`、`aggregated_rating`、`total_rating` 與各自的 `_count` | 玩家、媒體、綜合評分與評分數，是抓取當下的值 |
| `is_series` | 1 代表 IGDB 有登記系列作 |
| `genre_*`、`theme_*`、`mode_*`、`perspective_*` | 0/1：類型、題材、遊玩模式、視角 |
| `steam_name_on_steam` | Steam 上的名稱 |
| `steam_genres`、`steam_categories`、`steam_supported_languages`、`steam_developers`、`steam_publishers` | 以 `\|` 分隔 |
| `steam_price`、`steam_is_free` | 抓取當下的價格；價格 0 視為免費 |
| `steam_metacritic_score`、`steam_required_age`、`steam_dlc_count`、`steam_achievements` | Steam 資料集的原值 |
| `steam_windows`、`steam_mac`、`steam_linux` | 0/1：支援的作業系統 |
| `early_top200` | 1 代表發售當月或下個月在前 200 名；0 代表兩個月都不在；榜單沒涵蓋而無法判斷時空白。分類預測用它篩樣本 |
| `twitch_peak_month` | 相對月份 0–12 內觀眾占比最高的月份；這段期間沒進過前 200 名時空白 |
| `twitch_months_in_top200` | 相對月份 0–12 內在前 200 名的月數 |
| `twitch_months_observed` | 相對月份 0–12 內榜單涵蓋的月數；小於 13 代表超出 2016-01 至 2024-09 |
| `twitch_share_month3_to_month1` | 相對月份 3 的觀眾占比除以相對月份 1 的；任一個月不在前 200 名時空白 |

### `panel_monthly.csv` 欄位

每款遊戲固定 16 列，相對月份 -3 到 12。

| 欄位 | 說明 |
|---|---|
| `twitch_game_id`、`igdb_id`、`steam_appid`、`name` | 同 `games.csv` |
| `month_offset` | 相對月份 |
| `month`、`steam_month` | 這一列的 Twitch 日曆月與 Steam 日曆月 |
| `in_top200` | 1 在榜、0 不在榜；榜單沒涵蓋的月份空白 |
| `Rank`、`Hours_watched`、`Hours_streamed`、`Peak_viewers`、`Peak_channels`、`Streamers`、`Avg_viewers`、`Avg_channels`、`Avg_viewer_ratio` | Twitch 原始值；不在榜時空白，不是 0 |
| `Avg_viewers_share`、`Avg_channels_share` | 占平台同月總量的比例 |
| `rank200_viewers_share` | 當月第 200 名的觀眾占比，不在榜的遊戲可拿它當上限 |
| `steam_avg_players`、`steam_peak_players` | SteamCharts 在線人數 |
| `reviews_up`、`reviews_down` | 當月好評與負評數；第一個有評論的月份之前、該款最後一個有評論的月份起空白 |

## 描述分析

研究目的 1–5 的探索與描述。先跑完前處理，再跑：

```
uv run scripts/04_mining/describe.py
```

圖（PNG）與摘要數字（CSV）寫到 `results/describe/`。圖用系統的正體中文字型，依序找 Microsoft JhengHei、Noto Sans TC、Noto Sans CJK TC、PingFang TC，都沒有時直接報錯。

所有結果都是相關，不是因果。不在前 200 名的月份沒有數字，不當成 0，所以只用在榜資料的數字偏向留得住的遊戲。「榜單完整涵蓋」指相對月份 0–12 都在 2016-01 至 2024-09 之內。

### Twitch

| 圖 | 看什麼 | 主要發現 |
|---|---|---|
| `twitch_curve` | 在榜遊戲觀眾占比的中位數、四分位範圍與第 200 名下限，下圖是在榜比例 | 在榜比例在發售當月 76%，第 1 個月 51%，第 2 個月 25%，第 5 個月以後約 13–15%。在榜遊戲的占比中位數在第 0 個月是 0.10%，之後在 0.07–0.09% 之間；第 200 名的占比約 0.03%，掉出榜的遊戲不在中位數裡，曲線的平坦有一部分來自這個下限。發售前 3 個月只有 30–102 款在榜 |
| `twitch_channels_curve` | 同樣的相對月份下，在榜遊戲的直播時數占比，以平均頻道數占比表示 | 在榜者中位數第 0 月 0.055%、第 2 月 0.112%、第 12 月 0.091%。榜單按觀眾量排名，頻道占比沒有對應的上榜門檻 |
| `twitch_examples` | 六款代表遊戲的曲線 | 見下表 |
| `twitch_metric_correlation` | 原始指標的 Spearman 相關，樣本是在榜的 4,354 個遊戲月 | 觀眾量和供給量有 0.79 的相關。每台平均觀眾和平均觀看人數是 -0.02，和平均頻道數是 -0.59。觀看時數與平均觀看人數、實況時數與平均頻道數的 1.00 是同一個量換單位造成的。指標可歸成觀眾量、供給量、集中度三類，但三類並非互相獨立；最高觀看人數和平均觀看人數只有 0.68 |
| `twitch_viewers_vs_channels` | 一款一點，觀眾占比對頻道數占比 | 1,287 款中 936 款（73%）每台平均觀眾高於全平台平均，351 款低於。兩個占比各取在榜月份的中位數，分界是兩者相等。前 200 名依觀眾數排名，這個比例偏高 |
| `twitch_peak_month` | 高峰月份分布 | 榜單完整涵蓋且進過榜的 1,243 款，67% 高峰在第 0 個月，87% 在第 0 或第 1 個月 |
| `twitch_months_listed` | 相對月份 0–12 的在榜月數 | 1,335 款中位數 1 個月，51% 不超過 1 個月，79 款 13 個月都在榜 |
| `twitch_month3_to_month1` | 第 3 個月占比除以第 1 個月 | 兩個月都在榜的 239 款，中位數 0.42，90% 低於 1 |

這份資料每款每月只有觀眾數與頻道數的合計與平均，沒有各頻道的分布，分不出一款遊戲是少數大台撐起來，還是很多人播、各台都有一些觀眾。這是資料限制，散布圖只呈現每台平均觀眾高低。

代表遊戲依曲線類型挑選，都是大部分月份在榜、曲線看得出形狀的知名遊戲。它們是說明用的例子，不代表各類型的比例：

| 遊戲 | 挑選理由 |
|---|---|
| Fortnite | 發售後持續成長 |
| Valorant | 長期維持高檔的服務型遊戲 |
| Elden Ring | 單機大作，首月高、快速下降 |
| Fall Guys | 爆紅後快速退燒 |
| FIFA 21 | 年度運動系列 |
| Phasmophobia | 小團隊遊戲意外爆紅 |

Fortnite 的第 0 個月是付費搶先體驗的開始月，大逃殺模式在第 2 個月才推出，「持續成長」有一部分來自這個對齊方式。Valorant 第 -2、-1 個月的高點是封測期間看實況抽測試資格（掉寶）帶來的觀看，不是資料錯誤。

### IGDB

一張圖實際用來計算的款數少於 20 的類別不畫進那張圖，CSV 仍保留。圖說列出省略的類別及有效款數。一款遊戲可屬於多個類別。發售當月占比只用當月在榜的遊戲，在榜月數只用榜單完整涵蓋的遊戲。

| 圖 | 看什麼 | 主要發現 |
|---|---|---|
| `igdb_genre_share` | 各類型發售當月觀眾占比，括號附發售當月在榜比例 | 全體中位數 0.10%。射擊 0.16%、砍殺與清版 0.15% 最高，指向點擊 0.04% 最低。各類型的四分位範圍大幅重疊。在榜比例在畫出的類型之間是 61%（卡牌與桌遊）到 87%（砍殺與清版）；視覺小說只有 25%（20 款中 5 款） |
| `igdb_genre_months` | 各類型在榜月數中位數 | 運動 3 個月最高，卡牌與桌遊 2.5 個月，其餘 1–2 個月 |
| `igdb_theme_share` | 各題材發售當月觀眾占比，括號附發售當月在榜比例 | 潛行 0.26%、開放世界 0.18% 最高，懸疑 0.08%、喜劇 0.08% 最低。在榜比例在畫出的題材之間是 55%（派對）到 94%（寫實） |
| `igdb_theme_months` | 各題材在榜月數中位數 | 寫實 4 個月，其餘 1–2 個月 |
| `igdb_genre_channels_share` | 各類型發售當月頻道占比 | 全體中位數 0.055%。射擊 0.101% 最高，指向點擊 0.018% 最低 |
| `igdb_theme_channels_share` | 各題材發售當月頻道占比 | 潛行 0.125% 最高，派對 0.024% 最低。多數類別的四分位範圍重疊 |
| `igdb_hypes` | 期待度對發售當月觀眾占比 | 1,381 款有 946 款（69%）有期待度；其中當月在榜的 800 款，Spearman 0.45。IGDB 的期待度最小值是 1，空值可能代表 0；空值當 0 重算是 0.44（1,045 款）。只用當月在榜的遊戲，占比範圍被截斷，相關通常會偏低 |

### Steam 驗證

只用 `steam_aligned` = 1 的遊戲。

| 圖 | 看什麼 | 主要發現 |
|---|---|---|
| `steam_curves` | 三個指標除以自己第 1 個月的值，逐月取中位數；只算當月仍在 Twitch 前 200 名、且三者都有值的遊戲月，各月組成不同 | 第 12 個月（68 款）Twitch 28%、評論數 29%、在線人數 49%。這是仍在榜遊戲的數字；不加在榜條件時，第 12 個月在線人數是 31%（764 款）、評論數是 22%（845 款），見 `steam_curves_unconditional.csv` |
| `steam_curves_balanced` | 同上，但只用第 1–12 個月全部有值的 25 款 | 第 4–11 個月在線人數 26–37%，Twitch 19–30%。款數少，只能當對照 |
| `steam_retention` | 在榜月數和在線人數第 12 個月對第 1 個月的比值 | 737 款的 Spearman 是 -0.01，沒有單調關係。分組中位數是：0 個月 65%，1–6 個月 24–31%，7 個月以上 42% |

基準用第 1 個月，因為 SteamCharts 只有 1 日發售的遊戲有第 0 個月。

Steam 玩家指標的類型、題材與模式比較見[目的 5](#目的-5容易受關注的特徵)。有足夠評論的 844 款，好評率中位數為 84.4%。前三個完整月都有在線人數的 798 款，典型在線人數中位數為 406 人。逐類別的款數與四分位見 [steam_player_preferences.csv](results/describe/steam_player_preferences.csv)。

#### 高峰先後

這份資料回答不了 Twitch 與 Steam 高峰的先後，所以沒有圖，數字在 `steam_peak_timing_summary.csv`。

- 854 款 `steam_aligned` 的遊戲裡，只有 33 款的 SteamCharts 有第 0 個月，比較期間幾乎都從發售後第一個完整月開始。
- 在兩邊可比的 477 款中，54% 的 Twitch 高峰（相對月份 0–12）在第 0 個月，多半落在比較期間外。
- 期間內同月高峰占 78%。只看 Twitch 在期間內至少上榜 2 個月（219 款）或 3 個月（153 款）的遊戲，同月仍有 72% 與 73%；這兩組各有 61% 的遊戲，兩邊高峰都在期間第一個月。

同月反映的是兩邊都從第一個完整月開始衰退，不是誰先誰後。

## 熱度曲線分群與關聯規則

跑完前處理後，一個指令做完分群與規則，結果寫到 `results/clustering/` 與 `results/rules/`：

```
uv run scripts/04_mining/patterns.py
```

亂數種子固定，同樣的資料重跑得到相同的檔案。

### 熱度曲線分群

全部 1,381 款。110 款第 0–9 月從未上榜、620 款只上榜 1 個月，其餘 651 款進演算法。距離是不做正規化的歐氏距離：強度都是同一個 log 比值，不同月份、不同遊戲的大小可以直接比。

群數取 3：它是 10 個種子兩兩 adjusted Rand index（兩種分組的一致程度，1 為相同）平均仍在 0.9 以上的最大群數。2、3、4、5 群依序是 0.98、0.93、0.71、0.69。3 群的最低值是 0.88，代表少數種子會分得不一樣；採用的是群內平方和最小的那個種子。這些數字只代表同一種做法每次的結果接近；換成 EM 或把各欄正規化，和主結果的 adjusted Rand index 只有 0.4 左右。圖是 `stability.png`，數字在 `stability.csv`。

| 群別 | 款數 | 第 0–9 月在榜月數中位數（四分位距） | 第 9 月在榜比例 | 在榜者觀眾占比中位數，第 0 月 → 第 9 月 |
|---|---|---|---|---|
| 從未上榜 | 110 | 0（0–0） | 0% | — |
| 只上榜 1 個月 | 620 | 1（1–1） | 1% | 0.06% → 0.04%（6 款） |
| 短暫上榜 | 466 | 2（2–3） | 10% | 0.14% → 0.05% |
| 多月在榜 | 143 | 9（7–10） | 73% | 0.59% → 0.07% |
| 高占比常駐 | 42 | 10（10–10） | 100% | 2.08% → 0.52% |

![各群的熱度曲線](results/clustering/curves.png)

三個演算法群的分界主要是上榜月數與占比高低，沒有分出「慢熱」的群。群內仍有差異，名稱描述的是整群的中位數與比例：短暫上榜有 58 款第 0–9 月在榜 5 個月以上，其中 1 款 10 個月都在榜；多月在榜有 15 款只在榜 3–5 個月。

`groups.csv` 是每款的群別，`inputs.csv` 是分群用的向量，`curves.csv` 是圖上各月的款數與數值。

分組對做法的敏感程度：

| 和主結果比較 | 款數 | 分到同一群的比例 | adjusted Rand index |
|---|---|---|---|
| 改用第 0–12 月（13 個月版本） | 634 | 91% | 0.74 |
| GaussianMixture（EM） | 651 | 68% | 0.40 |
| 各欄做最小最大正規化 | 651 | 60% | 0.42 |

13 個月版本的 634 款是 651 款裡第 0–12 月榜單都有涵蓋的。逐群的重合程度（Jaccard：兩邊都在該群的款數除以任一邊在該群的款數）是短暫上榜 0.91、多月在榜 0.65、高占比常駐 0.71。EM 與正規化版本裡，42 款高占比常駐仍在同一群，但和許多多月在榜的遊戲併在一起，短暫上榜與多月在榜的界線也不同。上榜月數與占比高低比較像一條連續的帶子，三群是這個距離定義下在帶子上的切法，不是資料裡自然分開的類型；穩固的是由低到高的順序。

### 關聯規則

前件是發售時就知道的欄位：類型、題材、遊玩模式、視角、期待度；類別是上面的五個群別。評分、Metacritic、系列作標記、價格、是否免費是發售後或抓取當下的值，都不放。

類型等 0/1 欄位只有「有」是項目，所以規則只有「具備某特徵」。幾十個多數為「無」的欄位若也當成項目，項目集組合會爆炸。

期待度等頻三分。同一個值不能拆到兩段，所以三段款數不完全相等：

| 缺值處理 | 低 | 中 | 高 | 2% 規則數 | 5% 規則數 |
|---|---|---|---|---|---|
| 當 0 | 0，也就是沒有期待度資料的 435 款 | 1–4 | 5 以上 | 2,560 | 414 |
| 當缺值 | 1–2 | 3–9 | 10 以上 | 2,212 | 359 |

下表的缺值欄是規則出自哪種期待度處理。所列規則的提升度 95% 區間都不含 1。

| 前件 | 群別 | 缺值 | 共同筆數 | 信賴度 | 基準率 | 提升度 | 支持度 5% |
|---|---|---|---|---|---|---|---|
| 期待度低 | 從未上榜 | 當 0 | 78 | 17.9% | 8.0% | 2.25 | 是 |
| 冒險、獨立、期待度低 | 只上榜 1 個月 | 當 0 | 75 | 68.8% | 44.9% | 1.53 | 是 |
| 解謎、單人、期待度中 | 只上榜 1 個月 | 當缺值 | 32 | 69.6% | 44.9% | 1.55 | 否 |
| 模擬、期待度高 | 短暫上榜 | 當缺值 | 30 | 57.7% | 33.7% | 1.71 | 否 |
| 期待度高 | 多月在榜 | 當缺值 | 58 | 18.2% | 10.4% | 1.76 | 否 |
| 期待度高 | 多月在榜 | 當 0 | 69 | 14.3% | 10.4% | 1.38 | 否 |
| 單人、多人、期待度高 | 多月在榜 | 當缺值 | 35 | 22.3% | 10.4% | 2.15 | 否 |
| 多人、奇幻 | 多月在榜 | 兩者相同 | 45 | 21.2% | 10.4% | 2.05 | 否 |
| 合作、多人 | 高占比常駐 | 兩者相同 | 31 | 5.8% | 3.0% | 1.89 | 否 |

讀這些規則要注意：

- 群別的邊界會隨分群做法改變，涉及多月在榜、高占比常駐的規則尤其如此。比較站得住的是順序上的說法：期待度高的遊戲比較常落在在榜較久的那一端。換幾種「在榜較久」的定義重算，提升度在缺值當缺值時是 1.58–1.85，當 0 時是 1.30–1.49（`robustness_hypes_high.csv`）。
- 期待度的處理會改變結果。當 0 時「低」就是沒有期待度資料，它和從未上榜的關聯來自缺資料的遊戲；當缺值時沒有這條規則。「期待度高 → 多月在榜」兩種處理都在，提升度是 1.76 與 1.38。
- 高占比常駐只有 42 款，信賴度最高的規則也遠低於一半，這些特徵不能用來認出哪款會常駐。
- 表中共同筆數 30–40 的規則只略高於門檻。CSV 的 `few` 標共同筆數低於 30，`unstable_lift` 標提升度 95% 區間（信賴度的 Wilson 區間除以基準率）跨過 1；2% 的規則裡，當 0 版本有 1,819 條、當缺值版本有 1,604 條提升度不穩。
- 規則之間大量巢狀、彼此不獨立。區間沒有做多重比較校正。兩千多條規則裡一定有一部分只是碰巧，這些結果是探索用的線索。
- 價格和是否免費沒有放進前件，有些遊戲發售後才轉免費，抓取當下的值不代表發售時。免費與否可能是很重要的因素，這裡看不到。

全部規則在 `rules_hypes_zero.csv`、`rules_hypes_missing.csv`，`meets_5pct` 標出支持度 5% 也成立的規則。`top_rules_*.csv` 是每群提升度最高、筆數足夠且穩定的前幾條，`summary.csv` 是各版本的規則數與期待度切點。

## 分類模型

預測發售初期已上榜的遊戲之後會不會持續上榜。先跑完前處理，再跑（約 2 分鐘）：

```
uv run scripts/04_mining/classify.py
```

結果寫到 `results/classification/`。模型用 scikit-learn，亂數種子固定為 1：

| 模型 | 設定 |
|---|---|
| 決策樹 `DecisionTreeClassifier` | 演算法是 CART，不是 C4.5：只做二元切分，用 Gini 不純度。修剪強度 `ccp_alpha` 在訓練資料上用 5 折交叉驗證的 average precision 挑。折是隨機分層，不照時間，因為訓練集只有 85 個正例，再按時間切每折太少 |
| `RandomForestClassifier` | 500 棵樹，其他是預設 |
| `CategoricalNB` | 預設平滑。連續欄位依訓練資料的三分位離散化，缺值自成一類 |

Naive Bayes 選 `CategoricalNB`：特徵多半是 0/1 的類型、題材與模式，`GaussianNB` 會把它們當常態分布，也不接受缺值；離散化後不在榜的月份可以直接當成一個類別。

### 資料

| 項目 | 定義 |
|---|---|
| 樣本 | `early_top200` = 1 且相對月份 0–12 榜單完整涵蓋，1,138 款 |
| 正例 | 相對月份 4–12 至少 6 個月在 Twitch 前 200 名，不要求連續；143 款（12.6%） |
| 主版本 | 第 1 個月結束時預測，69 個特徵 |
| 對照版本 | 第 3 個月結束時預測，79 個特徵 |

特徵分兩種，逐欄的來源月份與「預測時點已知」的理由在 `features.csv`：

- 發售時就知道的：發售月份（NaiveBayes 當 12 個類別，樹與 RandomForest 當數值切分）、遊戲版本類型、期待度、IGDB 的類型、題材、模式、視角。IGDB 的標記是抓取當下的版本，發售後才補標的內容分不出來。
- 第 0 月到預測時點的每個月：是否在榜、觀眾占比（取對數）、頻道數占比、每台平均觀眾、最高／平均觀看人數。不在榜的月份是缺值，不是 0。

評分、Metacritic、系列作標記、全期的 `twitch_*` 摘要與 `steam_` 欄位都不用。NaiveBayes 假設特徵互相獨立，所以少放和觀眾占比相關 0.79 的頻道數占比。

### 切分

| 集合 | 發售月 | 款數 | 正例 | 正例率 |
|---|---|---|---|---|
| 訓練 | 2016-01 至 2019-12 | 620 | 85 | 13.7% |
| 不使用 | 2020 | 130 | 16 | 12.3% |
| 測試 | 2021-01 至 2023-09 | 388 | 42 | 10.8% |

訓練遊戲的第 12 個月都在 2021-01 之前。切點依各年的款數決定，沒有看模型結果。

### 結果

測試集、門檻 6、期待度空值當 0。「類別加權」讓兩類在建模時總權重相等，只作用在訓練資料：樹與 RandomForest 用 `class_weight="balanced"`，`CategoricalNB` 沒有這個參數，用等效的樣本權重。PR 曲線下面積是 average precision。

| 版本 | 模型 | 類別加權 | 混淆矩陣 TP／FP／FN／TN | 精確率 | 召回率 | PR 下面積 | 95% 區間 |
|---|---|---|---|---|---|---|---|
| 基準 | 全猜負 | — | 0／0／42／346 | 無 | 0% | 0.108 | 0.08–0.14 |
| 第 1 個月 | 決策樹 | 否 | 26／20／16／326 | 57% | 62% | 0.482 | 0.33–0.64 |
| 第 1 個月 | 決策樹 | 是 | 32／50／10／296 | 39% | 76% | 0.515 | 0.36–0.67 |
| 第 1 個月 | RandomForest | 否 | 26／11／16／335 | 70% | 62% | 0.771 | 0.65–0.87 |
| 第 1 個月 | RandomForest | 是 | 34／22／8／324 | 61% | 81% | 0.770 | 0.65–0.87 |
| 第 1 個月 | NaiveBayes | 否 | 39／74／3／272 | 35% | 93% | 0.649 | 0.51–0.80 |
| 第 1 個月 | NaiveBayes | 是 | 39／82／3／264 | 32% | 93% | 0.647 | 0.50–0.80 |
| 基準 | 第 3 個月在榜就猜正例 | — | 42／32／0／314 | 57% | 100% | 0.568 | 0.45–0.68 |
| 第 3 個月 | 決策樹 | 否 | 42／15／0／331 | 74% | 100% | 0.773 | 0.66–0.88 |
| 第 3 個月 | 決策樹 | 是 | 42／19／0／327 | 69% | 100% | 0.772 | 0.66–0.88 |
| 第 3 個月 | RandomForest | 否 | 38／10／4／336 | 79% | 90% | 0.897 | 0.81–0.96 |
| 第 3 個月 | RandomForest | 是 | 42／20／0／326 | 68% | 100% | 0.875 | 0.77–0.96 |
| 第 3 個月 | NaiveBayes | 否 | 41／27／1／319 | 60% | 98% | 0.907 | 0.83–0.96 |
| 第 3 個月 | NaiveBayes | 是 | 41／28／1／318 | 59% | 98% | 0.908 | 0.83–0.97 |

- 三個模型的 PR 下面積都高於全猜負。第 1 個月 RandomForest 的點估計最高（0.77），和 NaiveBayes（0.65）的差距在區間邊緣；第 3 個月 NaiveBayes 0.91、RandomForest 0.90。
- 第 3 個月的簡單規則抓到全部 42 個正例，但猜的 74 款裡有 32 款是錯的。
- 類別加權讓 RandomForest 的召回率提高、精確率下降，NaiveBayes 的混淆矩陣變化很小；兩者的 PR 下面積變化都在 0.03 以內。
- 測試集只有 42 個正例，一款遊戲就是 2.4 個百分點的召回率。精確率與召回率的 95% 區間多半寬達 ±10–15 個百分點。

區間是重抽測試集 2,000 次得到的，只反映測試集抽到哪些遊戲，不含訓練資料換一批的變動。模型之間用同一批重抽樣本相減（不加權，全部在 `bootstrap.csv`）：

| 版本 | PR 下面積的差 | 估計 | 95% 區間 | 能分出高下嗎 |
|---|---|---|---|---|
| 第 1 個月 | RandomForest − NaiveBayes | +0.122 | +0.000 到 +0.239 | 不能確定，區間下限在 0 附近，亂數種子 0–9 有 9 次下限不大於 0 |
| 第 1 個月 | RandomForest − 決策樹 | +0.288 | +0.198 到 +0.370 | 能 |
| 第 3 個月 | NaiveBayes − RandomForest | +0.010 | -0.042 到 +0.068 | 不能 |
| 第 3 個月 | RandomForest − 第 3 個月在榜 | +0.330 | +0.236 到 +0.432 | 能 |
| 第 3 個月 | NaiveBayes − 第 3 個月在榜 | +0.339 | +0.243 到 +0.443 | 能 |

圖：`pr_curves.png`。

### 敏感度

正例門檻改成 4–8（`threshold_sensitivity.png`），測試集正例 52 到 30 款：

| PR 下面積（不加權） | 第 1 個月 | 第 3 個月 |
|---|---|---|
| RandomForest | 0.77–0.81 | 0.86–0.92 |
| NaiveBayes | 0.65–0.75 | 0.87–0.92 |
| 決策樹 | 0.37–0.59 | 0.64–0.83 |
| 第 3 個月在榜 | — | 0.41–0.66 |

點估計上，第 1 個月版本在每個門檻都是 RandomForest 最高，第 3 個月版本在每個門檻都是 NaiveBayes 略高於 RandomForest，門檻 6 的差距在區間內分不出高下。單棵決策樹隨門檻起伏大，加權後在第 3 個月、門檻 8 只有 0.38，低於簡單規則的 0.41。

期待度空值改當缺值（門檻 6），PR 下面積的變化都在 0.015 以內。全部組合在 `metrics.csv`。

### 重要特徵

RandomForest（`rf_importance.csv`、`rf_importance.png`）用各特徵帶來的不純度總減少量。第 1 個月版本前四名是第 1 月頻道數占比 12.6%、第 0 月最高／平均觀看人數 11.6%、第 1 月觀眾占比 11.3%、第 1 月最高／平均觀看人數 10.9%；期待度只有 2.8%。第 3 個月版本前三名都是第 3 月的數字：最高／平均觀看人數 12.4%、觀眾占比 10.7%、頻道數占比 7.9%。這種算法偏好取值多的數值欄位，0/1 的類型與題材會被低估。

決策樹的規則在 `tree_rules.txt`。缺值走哪一側由訓練資料決定，規則文字沒有標出。不加權的樹很小：

- 第 1 個月版本 4 個葉節點，只用第 1 月頻道數占比和第 0 月最高／平均觀看人數。頻道數占比不超過 0.4% 且最高／平均大於 8.4 的 531 款，只有 21 款是正例。
- 第 3 個月版本 3 個葉節點，只用第 3 月觀眾占比和最高／平均觀看人數。觀眾占比不超過 0.053% 且最高／平均大於 13.5 的 518 款，只有 6 款是正例。

和描述分析對照，以下都是訓練集 620 款的數字（`train_positive_rates.csv`）：

| 描述分析的發現 | 訓練集 |
|---|---|
| 在榜比例隨月份快速下降，留得住的是少數 | 第 1 個月在榜的 389 款正例率 22%，不在榜的 231 款 0.4%；第 3 個月在榜的 140 款 59%，不在榜的 480 款 0.4% |
| 運動、寫實的在榜月數中位數最高 | 運動正例率 31%（其他 12%），寫實 31%（其他 13%） |
| 期待度和發售當月占比相關 0.45 | 期待度中位數：正例 9，負例 3 |
| 最高與平均觀看人數的相關只有 0.68 | 第 0 月最高／平均的中位數：正例 9，負例 34。觀看集中在短時間高峰的遊戲較少持續上榜 |

描述分析沒看的欄位裡，多人模式正例率 21%（其他 4%）、獨立遊戲 3%（其他 20%）。這些都是相關，不是因果，而且樣本限於發售初期就上榜的遊戲。

## 評估與結論

回答提案的研究目的 1–6，並把分群、關聯規則、分類與描述分析互相對照。下列指令產生跨方法對照表與初期表現的描述性分析，寫到 `results/evaluation/`。它沿用既有分類樣本與標籤，先準備前處理、描述分析、分群、規則與分類的結果。

```
uv run scripts/05_evaluation/evaluate.py
```

以下的「熱門」是指發售後第 4–12 月至少 6 個月在 Twitch 前 200 名。所有結論都是相關，不是因果，且只適用於上過前 200 名的遊戲。

### 總表

證據強度的意思：強是差距大、換做法仍成立；中是方向一致，但大小或範圍受做法與樣本限制；弱是差距小、分布重疊或款數少；回答不了是現有資料沒有辦法判斷；未分析是資料可能做得到，但本研究沒有做。

| 研究目的 | 結論 | 證據強度 |
|---|---|---|
| 1 發售後的觀眾熱度 | 多數遊戲的熱度集中在發售當月與下個月，之後快速退出前 200 名 | 強 |
| 1 發售前的觀眾熱度 | 發售前在榜的遊戲很少，看不出一般遊戲發售前的變化 | 弱 |
| 1 直播時數的變化 | 月 0、2、12 的在榜者直播時數占比中位數分別為 0.055%、0.112%、0.091%，各月在榜比例為 76%、25%、13% | 中，限當月在榜 |
| 2 直播數據與後續人氣 | 發售初期觀眾占比高、頻道數占比高、最高／平均觀看人數低的遊戲，較常持續上榜 | 中 |
| 2 實況主數量、最高觀看人數各自的關係 | 兩項指標的正例百分位中位數在第 0、1 月都較高。實況主數量的 Spearman 為 0.37、0.41，最高觀看人數為 0.24、0.29 | 中 |
| 2 Twitch 與 Steam 高峰先後 | 兩邊都只有月資料，需要日或週資料 | 回答不了 |
| 3 類型吸引觀眾的程度 | 各類型發售當月占比大幅重疊；運動類型與寫實題材在榜月數較長 | 弱 |
| 3 類型吸引實況主的程度 | 發售當月頻道占比中位數以射擊 0.101%、潛行 0.125% 居各類型、題材首位。全體為 0.055%，多數類別的四分位範圍重疊 | 弱 |
| 4 初期表現與後期持續上榜的關聯 | 發售初期就上榜的遊戲裡，初期在榜與否和後期是否持續上榜高度相關 | 強 |
| 4 與後續觀看人數的關係 | 初期觀眾占比與第 4–12 月占比呈正相關。只看在榜的 Spearman 為 0.45–0.58，落榜以第 200 名上限代入為 0.25–0.31 | 中 |
| 5 容易受關注的特徵 | 期待度高、有多人模式的遊戲較常在榜較久；冒險、獨立較少 | 中 |
| 5 玩家評價 | 初期 Steam 好評率中位數為正例 82.4%、負例 83.9%。最低評論數門檻 10–100 則下，Spearman 皆約 −0.03 | 弱 |
| 5 遊玩時間 | 只有抓取當下的累計值，沒有發售初期資料 | 回答不了 |
| 5 哪些類型與特徵較受 Steam 玩家喜愛 | 平台跳躍好評率中位數 92.8%，全體 84.4%。寫實題材典型在線人數中位數為 2,057 人、全體 406 人，寫實好評率中位數為 75.7% | 弱，兩個指標分布重疊，樣本及發售年份組成受限 |
| 6 預測模型 | 用第 0–1 月的 Twitch 指標與 IGDB 屬性，能明顯分出較可能持續上榜的遊戲 | 中 |

### 方法對照表

任務類型說明方法的用途，學習方式說明是否以已知標籤訓練。前處理依資料清理、整合、縮減與轉換標示。`data/processed/` 的連結指向本機前處理輸出。 [Han、Kamber 與 Pei，第 3 章 Data Preprocessing](https://hanj.cs.illinois.edu/bk3/bk3_slidesindex.htm)

| 專案部分 | 方法與實作 | 任務類型 | 學習方式 | 程式 | 輸出 |
|---|---|---|---|---|---|
| 前處理／去重和修正 | pandas 依遊戲與月份去重、移除非遊戲分類、標準化型別。Steam 評論在已知觀察窗內的空月補 0 | 資料前處理／資料清理 | 不適用 | [clean.py](scripts/02_preprocessing/clean.py) | [twitch_clean.csv](data/processed/twitch_clean.csv)<br>[steam_reviews_clean.csv](data/processed/steam_reviews_clean.csv) |
| 前處理／合併與選欄 | 用名稱對照、Twitch 分類編號和 Steam AppID（應用程式編號）跨來源對應，移除研究範圍外的列，保留指定欄位 | 資料前處理／資料整合、資料縮減（屬性子集選擇） | 不適用 | [mapping.py](scripts/01_collection/mapping.py)<br>[clean.py](scripts/02_preprocessing/clean.py) | [igdb_clean.csv](data/processed/igdb_clean.csv)<br>[steam_clean.csv](data/processed/steam_clean.csv) |
| 轉換／特徵與月面板 | 占比正規化（以當月平台量縮放）、multi-hot（多標籤各用一個 0/1 欄位）、相對月份對齊、上榜月數彙整 | 資料前處理／資料轉換、資料整合 | 不適用 | [clean.py](scripts/02_preprocessing/clean.py)<br>[tables.py](scripts/03_transformation/tables.py) | [games.csv](data/processed/games.csv)<br>[panel_monthly.csv](data/processed/panel_monthly.csv) |
| 描述分析 | 中位數與四分位（第 25、50、75 百分位），Spearman 等級相關（比較排名的單調關係），Steam 指標對第 1 個月取比值 | 描述型／統計描述 | 不適用 | [twitch_describe.py](scripts/04_mining/twitch_describe.py)<br>[igdb_describe.py](scripts/04_mining/igdb_describe.py)<br>[steam_describe.py](scripts/04_mining/steam_describe.py) | [twitch_metric_correlation.csv](results/describe/twitch_metric_correlation.csv)<br>[igdb_hypes.csv](results/describe/igdb_hypes.csv)<br>[steam_retention.csv](results/describe/steam_retention.csv) |
| 熱度曲線分群 | scikit-learn KMeans（K 平均分群），GaussianMixture（高斯混合模型，採 EM 期望值最大化）、min–max 最小最大正規化與 13 個月視窗作對照；ARI（調整後蘭德指數）比較分組一致度 | 描述型／分群與穩定性評估 | 非監督式 | [clustering.py](scripts/04_mining/clustering.py) | [groups.csv](results/clustering/groups.csv)<br>[stability.csv](results/clustering/stability.csv)<br>[comparison.csv](results/clustering/comparison.csv) |
| 關聯規則 | 期待度等頻離散化（依排名切成約等量的組別），mlxtend Apriori（逐層找頻繁項目集）與 association_rules（產生關聯規則），並以支持度、信賴度、提升度及 Wilson 比例區間呈現 | 描述型／關聯分析。資料前處理／資料轉換 | 非監督式（探索項目共現，群別作為規則後件） | [rules.py](scripts/04_mining/rules.py) | [rules_hypes_zero.csv](results/rules/rules_hypes_zero.csv)<br>[rules_hypes_missing.csv](results/rules/rules_hypes_missing.csv) |
| 分類資料轉換 | one-hot（單值類別展開成 0/1 欄位）、連續變數以訓練集三分位離散化、觀眾占比取對數 | 資料前處理／資料轉換 | 不適用 | [classify_data.py](scripts/04_mining/classify_data.py)<br>[classify_models.py](scripts/04_mining/classify_models.py) | [features.csv](results/classification/features.csv) |
| 分類 | scikit-learn CART（分類與迴歸樹）、RandomForest（隨機森林）、CategoricalNB（類別型樸素貝氏），決策樹用分層五折交叉驗證選修剪強度 | 預測型／分類 | 監督式 | [classify_models.py](scripts/04_mining/classify_models.py)<br>[classify.py](scripts/04_mining/classify.py) | [predictions.csv](results/classification/predictions.csv)<br>[tree_rules.txt](results/classification/tree_rules.txt) |
| 評估 | 時間切分測試、混淆矩陣、PR（精確率與召回率）曲線與平均精確率、bootstrap（有放回重抽樣）區間與配對比較，跨方法方向與門檻敏感度 | 預測型／分類評估。描述型／跨方法比較 | 監督式模型的評估。跨方法比較不適用 | [classify.py](scripts/04_mining/classify.py)<br>[classify_figures.py](scripts/04_mining/classify_figures.py)<br>[evaluate.py](scripts/05_evaluation/evaluate.py) | [metrics.csv](results/classification/metrics.csv)<br>[bootstrap.csv](results/classification/bootstrap.csv)<br>[factor_sensitivity.csv](results/evaluation/factor_sensitivity.csv) |
| 直播時數變化 | 頻道占比按相對月份取中位數及四分位，並列觀眾榜的在榜率 | 描述型／統計描述 | 不適用 | [twitch_describe.py](scripts/04_mining/twitch_describe.py) | [twitch_channels_curve.csv](results/describe/twitch_channels_curve.csv) |
| 實況主數量與最高觀看人數 | 同日曆月百分位、按標籤分組的箱型圖與 Spearman 等級相關 | 描述型／統計描述 | 不適用 | [early_performance.py](scripts/05_evaluation/early_performance.py) | [early_streamers.csv](results/evaluation/early_streamers.csv)<br>[early_peak_viewers.csv](results/evaluation/early_peak_viewers.csv) |
| 類型與題材的頻道占比 | 第 0 月在榜遊戲依多值標記分組，比較中位數及四分位 | 描述型／統計描述 | 不適用 | [igdb_describe.py](scripts/04_mining/igdb_describe.py) | [igdb_genre.csv](results/describe/igdb_genre.csv)<br>[igdb_theme.csv](results/describe/igdb_theme.csv) |
| 初期與後續觀看人數 | 逐月 Spearman 等級相關，並列只用在榜實測值及用第 200 名占比代入落榜 | 描述型／統計描述與敏感度分析 | 不適用 | [early_performance.py](scripts/05_evaluation/early_performance.py) | [early_later_viewers.csv](results/evaluation/early_later_viewers.csv) |
| 初期 Steam 好評率 | 累計好負評、好評率、分組四分位與 Spearman 等級相關，比較最低評論數門檻 | 描述型／統計描述與敏感度分析 | 不適用 | [early_performance.py](scripts/05_evaluation/early_performance.py)<br>[samples.py](scripts/04_mining/samples.py) | [early_steam_approval.csv](results/evaluation/early_steam_approval.csv) |
| Steam 玩家指標的類型、題材及模式 | 按 IGDB 標記分組，以好評率及初期在線人數的中位數與四分位對照全體 | 描述型／統計描述 | 不適用 | [steam_describe.py](scripts/04_mining/steam_describe.py) | [steam_player_preferences.csv](results/describe/steam_player_preferences.csv) |

### 提案對照表

依提案的研究目的 1–6 拆成 18 個小問題。結果欄可核對分析的範圍與數字。完整對照也見 [proposal_coverage.csv](results/evaluation/proposal_coverage.csv)。

| 小題 | 提案問題 | 分析 | 結果檔 | README 段落 | 涵蓋狀態 |
|---|---|---|---|---|---|
| 1.1 | 發售前後的直播時數如何變化？ | Twitch 相對月份曲線，以平均頻道數占比表示直播時數占比 | [twitch_channels_curve.csv](results/describe/twitch_channels_curve.csv)<br>[twitch_channels_curve.png](results/describe/twitch_channels_curve.png) | [目的 1：發售前後的熱度變化](#目的-1發售前後的熱度變化) | 已分析，限當月在榜 |
| 1.2 | 發售前後的觀看時數如何變化？ | Twitch 相對月份曲線，以平均觀看人數占比表示觀看時數占比 | [twitch_curve.csv](results/describe/twitch_curve.csv)<br>[twitch_metric_correlation.csv](results/describe/twitch_metric_correlation.csv) | [目的 1：發售前後的熱度變化](#目的-1發售前後的熱度變化) | 已分析 |
| 1.3 | 發售前後的觀看人數及各階段熱度如何變化？ | Twitch 相對月份的在榜比例、在榜者觀眾占比及高峰月份 | [twitch_curve.csv](results/describe/twitch_curve.csv)<br>[twitch_feature_counts.csv](results/describe/twitch_feature_counts.csv) | [目的 1：發售前後的熱度變化](#目的-1發售前後的熱度變化) | 已分析，發售前僅能描述少數在榜個案 |
| 2.1 | 平均觀看人數與後續人氣有何關係？ | 初期觀眾占比的正負例比較與分類特徵重要度 | [train_positive_rates.csv](results/classification/train_positive_rates.csv)<br>[rf_importance.csv](results/classification/rf_importance.csv) | [目的 2：直播數據與後續人氣](#目的-2直播數據與後續人氣) | 已分析 |
| 2.2 | 最高觀看人數與後續人氣有何關係？ | 分類樣本第 0–1 月最高觀看人數的同日曆月百分位，按後期上榜標籤比較 | [early_peak_viewers.csv](results/evaluation/early_peak_viewers.csv)<br>[early_peak_viewers.png](results/evaluation/early_peak_viewers.png) | [目的 2：直播數據與後續人氣](#目的-2直播數據與後續人氣) | 已分析 |
| 2.3 | 實況主數量與後續人氣有何關係？ | 分類樣本第 0–1 月實況主數量的同日曆月百分位，按後期上榜標籤比較 | [early_streamers.csv](results/evaluation/early_streamers.csv)<br>[early_streamers.png](results/evaluation/early_streamers.png) | [目的 2：直播數據與後續人氣](#目的-2直播數據與後續人氣) | 已分析 |
| 2.4 | 直播頻道數量與後續人氣有何關係？ | 初期平均頻道數占比的正負例比較與分類特徵重要度 | [train_positive_rates.csv](results/classification/train_positive_rates.csv)<br>[rf_importance.csv](results/classification/rf_importance.csv) | [目的 2：直播數據與後續人氣](#目的-2直播數據與後續人氣) | 已分析 |
| 3.1 | 哪些遊戲類型較能吸引觀眾？ | 比較 IGDB 類型與題材的發售當月觀眾占比及在榜月數 | [igdb_genre.csv](results/describe/igdb_genre.csv)<br>[igdb_theme.csv](results/describe/igdb_theme.csv)<br>[category_compare.csv](results/evaluation/category_compare.csv) | [目的 3：類型的熱門程度](#目的-3類型的熱門程度) | 已分析 |
| 3.2 | 哪些遊戲類型較能吸引實況主？ | 按 IGDB 類型與題材比較發售當月平均頻道數占比 | [igdb_genre.csv](results/describe/igdb_genre.csv)<br>[igdb_theme.csv](results/describe/igdb_theme.csv)<br>[igdb_genre_channels_share.png](results/describe/igdb_genre_channels_share.png)<br>[igdb_theme_channels_share.png](results/describe/igdb_theme_channels_share.png) | [目的 3：類型的熱門程度](#目的-3類型的熱門程度) | 已分析，以頻道占比衡量開播供給量 |
| 4.1 | 發售初期的直播表現與後續觀看人數有何關係？ | 初期觀眾占比與第 4–12 月逐月做相關，並列在榜實測及落榜上限代入 | [early_later_viewers.csv](results/evaluation/early_later_viewers.csv) | [目的 4：初期表現與後期持續上榜的關聯](#目的-4初期表現與後期持續上榜的關聯) | 已分析，落榜真值未知 |
| 4.2 | 發售初期的直播表現與後續熱門程度有何關係？ | 按初期在榜狀態比較後期持續上榜率 | [train_positive_rates.csv](results/classification/train_positive_rates.csv) | [目的 4：初期表現與後期持續上榜的關聯](#目的-4初期表現與後期持續上榜的關聯) | 已分析 |
| 4.3 | 發售初期熱度能否用來預測未來人氣？ | 初期指標的分類模型在時間切分測試集與基準比較 | [metrics.csv](results/classification/metrics.csv)<br>[bootstrap.csv](results/classification/bootstrap.csv) | [目的 4：初期表現與後期持續上榜的關聯](#目的-4初期表現與後期持續上榜的關聯) | 已分析，限初期上過榜的遊戲 |
| 5.1 | Steam 玩家評價與遊戲受關注程度有何關係？ | 分類樣本 Steam 發售當月及次月的合計好評率，按後期上榜標籤比較 | [early_steam_approval.csv](results/evaluation/early_steam_approval.csv) | [目的 5：容易受關注的特徵](#目的-5容易受關注的特徵) | 已分析，限發售月對齊且評論數達門檻 |
| 5.2 | Steam 遊玩時間與遊戲受關注程度有何關係？ | 現有 Steam 驗證比較在線人數留存，尚未使用每位玩家的遊玩時間 | [steam_retention.csv](results/describe/steam_retention.csv) | [Steam 驗證](#steam-驗證)<br>[目的 5：容易受關注的特徵](#目的-5容易受關注的特徵) | 回答不了，只有抓取當下的累計值，沒有發售初期資料 |
| 5.3 | 哪些遊戲類型與特徵較容易受實況主關注？ | 遊戲特徵對照 Twitch 熱度曲線分群與持續上榜率，類型別開播供給面見 3.2 | [factors.csv](results/evaluation/factors.csv)<br>[top_rules_hypes_zero.csv](results/rules/top_rules_hypes_zero.csv)<br>[top_rules_hypes_missing.csv](results/rules/top_rules_hypes_missing.csv)<br>[igdb_genre.csv](results/describe/igdb_genre.csv)<br>[igdb_theme.csv](results/describe/igdb_theme.csv) | [目的 5：容易受關注的特徵](#目的-5容易受關注的特徵) | 已分析，類型與題材的開播供給量用頻道占比衡量 |
| 5.4 | 哪些遊戲類型與特徵較容易受玩家喜愛？ | 依 IGDB 類型、題材及模式比較 Steam 首 12 個月好評率與前三個完整月在線人數 | [steam_player_preferences.csv](results/describe/steam_player_preferences.csv) | [Steam 驗證](#steam-驗證)<br>[目的 5：容易受關注的特徵](#目的-5容易受關注的特徵) | 已分析，在線人數未依年份校正 |
| 6.1 | 能否用發售初期的各項數據預測遊戲未來成為熱門？ | 決策樹、RandomForest 與 NaiveBayes 的時間切分測試 | [metrics.csv](results/classification/metrics.csv)<br>[pr_curves.png](results/classification/pr_curves.png) | [目的 6：預測模型](#目的-6預測模型) | 已分析，限預測初期上榜遊戲的後期持續上榜 |
| 6.2 | 影響預測結果的重要因素有哪些？ | RandomForest 不純度重要度與決策樹切分規則 | [rf_importance.csv](results/classification/rf_importance.csv)<br>[tree_rules.txt](results/classification/tree_rules.txt) | [重要特徵](#重要特徵)<br>[目的 6：預測模型](#目的-6預測模型) | 已分析，重要度受算法與特徵相關性影響 |

遊玩時間是唯一無法用現有資料回答的提案小題。Steam 的遊玩時間是抓取當下的累計值，缺發售初期數據。類型與特徵的玩家面分析使用好評率與在線人數。

### 目的 1：發售前後的熱度變化

| 相對月份 | 0 | 1 | 2 | 3 | 5–12 |
|---|---|---|---|---|---|
| 在榜比例 | 76% | 51% | 25% | 19% | 13–15% |

出處是 `results/describe/twitch_curve.csv`，圖是 `twitch_curve.png`。榜單完整涵蓋且進過榜的 1,243 款有 67% 高峰在第 0 個月、87% 在第 0 或第 1 個月（`twitch_feature_counts.csv`、`twitch_peak_month.png`）。這個下降在分群上也看得到：1,381 款裡 110 款第 0–9 月從未上榜、620 款只上榜 1 個月（`results/clustering/groups.csv`、`curves.png`）。

- 在榜者的占比中位數之後停在 0.07–0.09%，是因為掉出榜的遊戲不在裡面，不能解讀成熱度持平。
- 發售前 3 個月只有 30–102 款在榜，混有搶先體驗、其他平台先發售與誤配，所以發售前只能描述這些個案。
- 直播總時數等於平均開播頻道數乘上當月時數。遊戲與平台使用同一個月份，月時數在算占比時會約掉，所以直接使用 `Avg_channels_share`。觀看時數與平均觀看人數的換算同理。
- 頻道占比中位數從第 −3 月的 0.028% 到發售當月的 0.055%，第 2 月為 0.112%，第 12 月為 0.091%。第 0、2、12 月各只計 1,045、345、177 款當月在榜遊戲。各月留在榜上的遊戲組成不同。見 [頻道曲線](results/describe/twitch_channels_curve.png) 與 [逐月統計](results/describe/twitch_channels_curve.csv)。

### 目的 2：直播數據與後續人氣

訓練集 620 款，正例與負例的中位數（`results/classification/train_positive_rates.csv`）：

| 指標 | 持續上榜 | 沒有 |
|---|---|---|
| 第 1 月觀眾占比 | 0.42% | 0.06% |
| 第 1 月頻道數占比 | 0.46% | 0.06% |
| 第 0 月最高／平均觀看人數 | 9 | 34 |

占比只用當月在榜的遊戲。RandomForest 第 1 個月版本前四名依序是第 1 月頻道數占比 12.6%、第 0 月最高／平均觀看人數 11.6%、第 1 月觀眾占比 11.3%、第 1 月最高／平均觀看人數 10.9%（`rf_importance.csv`、`rf_importance.png`）。

模型結果的證據強度為中。組合起來的預測力清楚，但重要度由相關特徵彼此分攤。實況主數量和頻道數的相關是 0.94，模型以頻道數代表供給量。

在 1,138 款分類樣本中，另外比較兩個原始指標。為了跨年份比較，將每款遊戲的實況主數量、最高觀看人數轉為同一日曆月在榜研究遊戲中的百分位，同值取平均名次。各月只計有數值的遊戲。一個百分位代表在同月可比遊戲中的相對位置，參照群的組成會隨月份變動。

| 指標 | 月 | 正例款數及中位數［P25–P75］ | 負例款數及中位數［P25–P75］ | Spearman |
|---|---|---|---|---|
| 實況主數量 | 0 | 139 款，86［62–94］ | 868 款，38［17–64］ | 0.37 |
| 實況主數量 | 1 | 141 款，84［63–94］ | 541 款，43［25–64］ | 0.41 |
| 最高觀看人數 | 0 | 139 款，90［64–97］ | 868 款，67［48–83］ | 0.24 |
| 最高觀看人數 | 1 | 141 款，69［43–89］ | 541 款，44［27–64］ | 0.29 |

兩個月的正例中位數都較高，實況主數量的差距較大，仍可見組間重疊。見[實況主數量圖](results/evaluation/early_streamers.png)、[最高觀看人數圖](results/evaluation/early_peak_viewers.png)及各自的 [CSV](results/evaluation/early_streamers.csv)、[CSV](results/evaluation/early_peak_viewers.csv)。

和 Steam 的關係只有兩點。在榜月數和在線人數第 12 個月對第 1 個月的比值沒有單調關係（737 款，Spearman -0.01，`steam_retention.csv`），所以 Twitch 上持續上榜不等於 Steam 上留得住玩家。高峰先後回答不了：854 款 `steam_aligned` 的遊戲只有 33 款有 SteamCharts 第 0 個月，可比的 477 款有 54% 的 Twitch 高峰在第 0 個月，多半落在比較期間外（`steam_peak_timing_summary.csv`）。

### 目的 3：類型的熱門程度

發售當月觀眾占比中位數，射擊 0.16%、砍殺與清版 0.15% 最高，指向點擊 0.04% 最低（只比當月在榜至少 20 款的類型），但四分位範圍大幅重疊（`results/describe/igdb_genre.csv`、`igdb_genre_share.png`）。在榜月數中位數以運動 3 個月、寫實題材 4 個月最高，多數是 1–2 個月（`igdb_genre_months.png`、`igdb_theme_months.png`）。訓練集裡運動的正例率是 31%（其他 12%），寫實是 31%（其他 13%），方向相同，不過運動只有 65 款、寫實 39 款。

發售當月頻道占比的全體中位數為 0.055%。類型最高為射擊 0.101%（249 款），最低為指向點擊 0.018%（20 款）。題材最高為潛行 0.125%（67 款），最低為派對 0.024%（35 款）。頻道占比衡量開播供給量，各類別的四分位範圍多有重疊。一款遊戲可屬多類，榜單先按觀眾量篩選，結果限當月在榜的遊戲。見[類型圖](results/describe/igdb_genre_channels_share.png)、[題材圖](results/describe/igdb_theme_channels_share.png)。

「發售時受關注」和「之後留得住」是兩回事。`results/evaluation/category_compare.csv` 把描述分析裡有畫出、訓練集至少 30 款的 29 個類型與題材拿來比：發售當月占比高於全體中位數，和正例率高於其他遊戲，16 個方向相同，13 個不同。

| 例子 | 發售當月占比中位數（全體 0.10%） | 正例率：有／無 |
|---|---|---|
| 潛行 | 0.26% | 9%／14% |
| 開放世界 | 0.18% | 10%／14% |
| 運動 | 0.10%，略低 | 31%／12% |

兩邊量的東西和樣本不同，這不是互相矛盾，但不能只憑發售當月占比說某個類型比較熱門。

### 目的 4：初期表現與後期持續上榜的關聯

| 訓練集 620 款 | 在榜：款數、正例率 | 不在榜：款數、正例率 |
|---|---|---|
| 第 1 個月 | 389 款，22% | 231 款，0.4% |
| 第 3 個月 | 140 款，59% | 480 款，0.4% |

出處是 `results/classification/train_positive_rates.csv`。不在榜的兩組各只有 1、2 款正例，0.4% 不宜當成精確的風險值。

測試集 388 款、正例 42 款。全猜負的 PR 曲線下面積是 0.108；RandomForest 只用第 0–1 月是 0.771（95% 區間 0.65–0.87），「第 3 個月在榜就猜正例」是 0.568（`results/classification/metrics.csv`、`bootstrap.csv`、`pr_curves.png`）。正例門檻改成 4–8 個月，第 1 個月的 RandomForest 是 0.77–0.81（`threshold_sensitivity.png`）。

以每款遊戲第 0–1 月已觀測的最高觀眾占比為初期表現，逐月與第 4–12 月的觀眾占比做 Spearman 相關。占比控制 Twitch 平台大小的變化。分類樣本限初期曾上榜的 1,138 款。

| 後期占比處理 | 第 4 月 | 第 12 月 | 第 4–12 月範圍 | 解讀限制 |
|---|---|---|---|---|
| 只用各月在榜的實測值 | 0.50（215 款） | 0.52（158 款） | 0.45–0.58 | 各月的比較限於仍在榜者，樣本組成逐月改變 |
| 落榜月份代入該月第 200 名占比 | 0.28（1,138 款，923 款代入） | 0.25（1,138 款，980 款代入） | 0.25–0.31 | 代入值是每筆落榜占比的上限，可能高估實際值。不同月份的上限會改變排序，係數本身沒有上下界的意義 |

兩種做法方向一致，係數大小依落榜處理而變。完整數字見 [early_later_viewers.csv](results/evaluation/early_later_viewers.csv)。

### 目的 5：容易受關注的特徵

分群組別和分類標籤是否一致（`results/evaluation/group_label.csv`）：

![各群中持續上榜的比例](results/evaluation/group_label.png)

順序一致：在榜越久的群，持續上榜的比例越高。群別用第 0–9 月的曲線，標籤看第 4–12 月，有 6 個月重疊，所以這是兩種定義互相吻合的檢查，不是獨立的驗證。「只上榜 1 個月」的 0% 是定義必然：就算第 10–12 月都在榜，也湊不到 6 個月。

關聯規則和 RandomForest 兩邊都出現的特徵（`results/evaluation/factors.csv`）。代表規則指 `top_rules_*.csv`；「較久」是多月在榜與高占比常駐，「較短」是從未上榜與只上榜 1 個月。規則端不含短暫上榜，取兩種期待度處理的聯集。重要度名次只在 57 個可當規則前件的屬性之間排，不是全部特徵的名次；取第 1 個月或第 3 個月版本任一進前 10 名者。期待度只數預期方向的規則（高對較久、低對較短），這個計數看不到反向的證據。

| 特徵 | 代表規則：較久／較短 | 屬性中名次：第 1／第 3 個月 | 訓練集正例率：有／無 | 方向 |
|---|---|---|---|---|
| 期待度 | 高 3 條／低 2 條 | 1／1 | 期待度中位數：正例 9、負例 3 | 一致 |
| 多人模式 | 7／0 | 2／2 | 21%／4% | 一致 |
| 冒險 | 0／6 | 3／5 | 7%／22% | 一致 |
| 獨立 | 0／6 | 4／3 | 3%／20% | 一致 |
| 合作模式 | 1／0 | 10／9 | 19%／10% | 一致 |
| 奇幻 | 3／0 | 16／8 | 16%／13% | 一致，差距小 |
| 動作 | 2／2 | 6／6 | 12%／18% | 規則兩端都有 |
| 模擬 | 1／0 | 14／7 | 11%／15% | 不同 |

模擬的那條規則是模擬加單人加多人，描述的是組合，單看模擬的正例率較低。表中「低 2 條」都來自期待度空值當 0 的版本，代表的是沒有期待度資料，不能當成期待度低的獨立佐證。

名單會隨門檻改變（`results/evaluation/factor_sensitivity.csv`）。名次門檻取 5、10、15、20 時，有 4、8、11、14 個特徵；期待度、多人模式、冒險、獨立在前 5 名就出現。代表規則再限支持度 5% 時，前 10 名只剩期待度、冒險、獨立。

期待度在描述分析、規則、分類三處方向一致；描述分析沒有看遊玩模式，多人模式只有規則和分類樣本的正例率支持。期待度和發售當月占比的 Spearman 是 0.45（800 款，`results/describe/igdb_hypes.csv`）；單一條件「期待度高 → 多月在榜」的提升度，空值當 0 是 1.38（`results/rules/rules_hypes_zero.csv`），當缺值是 1.76（`rules_hypes_missing.csv`）。不過遊戲屬性整體的份量很小：第 1 個月版本的 RandomForest 裡期待度只有 2.8%、多人模式 1.6%。不純度重要度會低估 0/1 欄位，所以不能據此說屬性沒有用。

#### 初期 Steam 好評率與後期 Twitch 上榜

分類樣本中有 741 款符合 `steam_aligned = 1`，其中 63 款後期持續上榜。每款加總 Steam 發售當月與下個月已有數值的好評與負評，再用好評除以評論總數。主門檻為兩個月合計至少 20 則，因為 20 則裡一則評價翻轉會改變 5 個百分點。即使達到門檻，評論者仍可能與整體玩家不同。

| 最少評論數 | 正例款數 | 負例款數 | Spearman |
|---|---|---|---|
| 10 | 62 | 676 | −0.031 |
| 20 | 62 | 676 | −0.031 |
| 50 | 62 | 673 | −0.031 |
| 100 | 62 | 667 | −0.033 |

主門檻下，正例好評率為 82.4%［71.8–90.6%］，負例為 83.9%［73.5–91.8%］。括號內是四分位範圍。兩組分布重疊，四個門檻的相關都接近零。完整分布見 [early_steam_approval.csv](results/evaluation/early_steam_approval.csv)。

#### Steam 玩家指標與遊戲類型、題材、模式

只用發售月對齊的 854 款遊戲。好評率加總 Steam 相對月份 0–11 的可觀測評論，至少 20 則。月資料缺值可能縮短實際評論觀察窗。在線人數先取每款前 3 個完整日曆月的平均同時在線人數中位數，3 個月都須有值。人數採絕對值，未依發售年份或平台規模校正，類別的發售年份組成可能影響比較。

| 類別 | 好評率款數及中位數［P25–P75］ | 在線人數款數及中位數［P25–P75］ |
|---|---|---|
| 全體 | 844 款，84.4%［75.0–91.1%］ | 798 款，406 人［96–1,717］ |
| 平台跳躍 | 79 款，92.8%［88.6–95.7%］ | 76 款，134 人［56–347］ |
| 格鬥 | 45 款，80.8%［72.1–86.2%］ | 43 款，1,048 人［377–3,238］ |
| 寫實 | 25 款，75.7%［64.9–82.6%］ | 25 款，2,057 人［695–5,623］ |
| 大型多人線上 | 53 款，66.7%［60.3–79.8%］ | 47 款，1,670 人［484–4,105］ |

每項指標各用至少 20 款的類別做比較。好評率有 18 個類型、18 個題材、6 種模式達門檻。在線人數則有 18 個類型、18 個題材、5 種模式達門檻。平台跳躍的好評率高於全體，但在線人數低於全體。寫實題材與大型多人線上呈現相反的組合。兩項指標各反映評價和活躍規模，分布多有重疊，遊戲也可同時屬多個類別。完整款數與四分位見 [steam_player_preferences.csv](results/describe/steam_player_preferences.csv)。

### 目的 6：預測模型

| 版本 | 模型 | 精確率 | 召回率 | PR 下面積 | 95% 區間 |
|---|---|---|---|---|---|
| 第 1 個月 | RandomForest | 70% | 62% | 0.771 | 0.65–0.87 |
| 第 3 個月 | NaiveBayes | 60% | 98% | 0.907 | 0.83–0.96 |
| 第 3 個月 | RandomForest | 79% | 90% | 0.897 | 0.81–0.96 |

以上是不加權的版本。影響預測的主要是初期的直播數字，遊戲屬性其次。強度為中：明顯優於全猜負，但只有一種時間切分、測試正例 42 款，第 1 個月 RandomForest 和 NaiveBayes 的差距、第 3 個月兩者的高下都分不清楚，而且只適用發售初期就上榜的遊戲。

### 限制與效度威脅

| 限制 | 影響哪些結論 |
|---|---|
| 樣本只含上過每月前 200 名、且能對到 IGDB 的遊戲 | 全部；不能回答沒上過榜的遊戲會不會紅 |
| 名稱對應只人工核對觀看時數較高的遊戲 | 全部；觀看時數低的遊戲較可能漏掉或對錯 |
| 發售日與搶先體驗只查證一部分遊戲 | 目的 1、4；影響樣本與相對月份 |
| 榜單只到 2024-09，第 10–12 月可計算的款數較少 | 目的 1 |
| 分類只用發售當月或下個月就在榜的遊戲 | 目的 4、6；慢熱型遊戲不適用 |
| 掉出榜的月份沒有數字 | 目的 1–4；分布只反映在榜者，第 4 項以第 200 名占比做另一種假設 |
| 免費公開測試不算發售 | 目的 1、4；部分遊戲的第 0 個月可能已是成熟期 |
| IGDB 標記與期待度是抓取當下的版本，期待度有 31% 是空值 | 目的 3、5、6；期待度的處理方式會改變規則 |
| 價格、是否免費不能用 | 目的 5、6；可能很重要的因素看不到 |
| 分群是連續帶上的切法，換 EM 或正規化後分組差很多 | 目的 5 的規則與交叉表；只有由短到長的順序穩固 |
| 規則彼此巢狀、沒有多重比較校正 | 目的 5；單一規則只是線索 |
| 測試集正例 42 款、只有一種時間切分 | 目的 4、6 的指標大小與模型排名 |
| 95% 區間只重抽測試集，不含訓練資料的變動 | 目的 4、6；實際不確定性比區間大 |
| 重要度偏好取值多的數值欄位，且相關特徵互相分攤 | 目的 2、5、6 的因素排名 |
| Steam 驗證只用 `steam_aligned` = 1 的遊戲，部分缺 SteamCharts，多數沒有第 0 個月 | 目的 2、5；高峰先後無法判斷，在線人數比較另要求前 3 個完整月有值 |
| 好評率只計已評論的玩家，Steam 在線人數未依年份正規化 | 目的 5；類別的評論者與發售年份組成會影響結果 |
| 只有觀眾數與頻道數的合計與平均 | 目的 2、3；分不出少數大台和很多小台 |

### 後續方向

這些要有新的分析或資料才能回答：

- 每日或每週的 Twitch 與 Steam 資料，才能比較高峰先後。
- 發售當時的價格、免費狀態與玩家評價，才能檢查它們和熱度的關係。
- 多個時間切分，檢查模型表現是否隨年份改變。
- 比較類型的頻道數占比時，納入發售年份、同一遊戲的多重標籤與觀眾榜截斷。
- 用排列重要度比較 0/1 屬性和連續特徵。
