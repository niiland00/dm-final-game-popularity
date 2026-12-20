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
- `games.csv` 有些欄位不能當預測特徵，在 Weka 或 R 裡要先拿掉：

  | 欄位 | 原因 |
  |---|---|
  | `rating`、`aggregated_rating`、`total_rating` 與各自的 `_count`、`steam_metacritic_score` | 發售後才有的評價 |
  | `steam_price`、`steam_dlc_count`、`steam_achievements`、`steam_supported_languages`、`is_series` | 抓取當下的值 |
  | `twitch_peak_month`、`twitch_months_in_top200`、`twitch_months_observed`、`twitch_share_month3_to_month1` | 由發售後 12 個月的熱度算出，是標籤 |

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
- Weka 的 SimpleKMeans 為主、EM 對照，比較不同群數與亂數種子的穩定性。
- 第 0–12 月完整的遊戲另跑 13 個月版本對照。

#### 關聯規則

- Weka 的 Apriori，一款一列，群別放最後一欄，用類別關聯規則模式（`-A`）。
- 前件只放遊戲特徵。連續欄位等頻三分，類型、題材、模式維持有／無。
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
| 模型 | J48、RandomForest、NaiveBayes 用同一切分。觀眾量與實況台數相關 0.79，NaiveBayes 的特徵要精簡 |
| 指標 | 測試集正例率、混淆矩陣、正例精確率與召回率、PR 曲線下面積 |
| 敏感度 | 標籤門檻 4–8 個月，主結果用 6 |

## 資料夾

| 路徑 | 放什麼 |
|---|---|
| `scripts/01_collection/` | 資料蒐集：抓取原始資料 |
| `scripts/02_preprocessing/` | 前處理：清理缺值與重複、統一格式 |
| `scripts/03_transformation/` | 轉換：合併資料、產生分析用的欄位 |
| `scripts/04_mining/` | 探勘：描述分析、分類與預測模型，包含 R 腳本與 Weka 設定 |
| `scripts/05_evaluation/` | 評估與呈現：比較模型、畫圖 |
| `results/` | 產出的圖表與分析結果 |
| `data/raw/` | 原始資料，由程式抓到本機，不進 git |
| `data/processed/` | 清理、合併後給 Weka／R 用的資料，不進 git |
| `data/tools/` | 由腳本下載的 Weka，不進 git |

## 開始使用

1. 安裝 [uv](https://docs.astral.sh/uv/)。
2. 到 [Twitch 開發者後台](https://dev.twitch.tv/console/apps)註冊一個應用程式，取得 Client ID 與 Client Secret，抓 IGDB 資料與 Twitch 分類編號要用。
3. 把 `.env.example` 複製成 `.env`，填入這兩個值。`.env` 不會進 git。
4. 抓資料：

```
uv run scripts/01_collection/init_data.py
```

已經有的檔案會跳過，中斷後重跑就會接著抓。SteamCharts 與 Steam 評論數要逐款抓取，每秒最多一個請求，第一次分別約需 30 分鐘與 20 分鐘。

分群與關聯規則用 [Weka](https://ml.cms.waikato.ac.nz/weka/)，要另外安裝 JDK 17 以上，放在 `PATH` 或設定 `JAVA_HOME`。Weka 本身不用安裝：第一次執行時腳本會從 Maven Central 下載固定版本的 `weka-stable` 3.8.6 與它需要的 `bounce` 0.18 到 `data/tools/`，並驗證 SHA-256。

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
- SteamCharts 約有 70 款的頁面回傳伺服器錯誤，檔案裡沒有，每次抓到的款式可能略有不同；另有遊戲在發售後某些月份沒有紀錄，欄位是空的。`Month1` 是發售後第一個完整日曆月。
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

一張圖實際用來計算的款數少於 20 的類別不畫進那張圖，CSV 仍保留。占比圖不畫 MOBA、音樂、問答、視覺小說、4X、教育、戀愛；在榜月數圖的類別相同，款數以榜單完整涵蓋的遊戲計。一款遊戲可屬於多個類別。發售當月占比只用當月在榜的遊戲，在榜月數只用榜單完整涵蓋的遊戲。

| 圖 | 看什麼 | 主要發現 |
|---|---|---|
| `igdb_genre_share` | 各類型發售當月觀眾占比，括號附發售當月在榜比例 | 全體中位數 0.10%。射擊 0.16%、砍殺與清版 0.15% 最高，指向點擊 0.04% 最低。各類型的四分位範圍大幅重疊。在榜比例在畫出的類型之間是 61%（卡牌與桌遊）到 87%（砍殺與清版）；視覺小說只有 25%（20 款中 5 款） |
| `igdb_genre_months` | 各類型在榜月數中位數 | 運動 3 個月最高，卡牌與桌遊 2.5 個月，其餘 1–2 個月 |
| `igdb_theme_share` | 各題材發售當月觀眾占比，括號附發售當月在榜比例 | 潛行 0.26%、開放世界 0.18% 最高，懸疑 0.08%、喜劇 0.08% 最低。在榜比例在畫出的題材之間是 55%（派對）到 94%（寫實） |
| `igdb_theme_months` | 各題材在榜月數中位數 | 寫實 4 個月，其餘 1–2 個月 |
| `igdb_hypes` | 期待度對發售當月觀眾占比 | 1,381 款有 946 款（69%）有期待度；其中當月在榜的 800 款，Spearman 0.45。IGDB 的期待度最小值是 1，空值可能代表 0；空值當 0 重算是 0.44（1,045 款）。只用當月在榜的遊戲，占比範圍被截斷，相關通常會偏低 |

### Steam 驗證

只用 `steam_aligned` = 1 的遊戲。

| 圖 | 看什麼 | 主要發現 |
|---|---|---|
| `steam_curves` | 三個指標除以自己第 1 個月的值，逐月取中位數；只算當月仍在 Twitch 前 200 名、且三者都有值的遊戲月，各月組成不同 | 第 12 個月（68 款）Twitch 28%、評論數 29%、在線人數 49%。這是仍在榜遊戲的數字；不加在榜條件時，第 12 個月在線人數是 31%（762 款）、評論數是 22%（845 款），見 `steam_curves_unconditional.csv` |
| `steam_curves_balanced` | 同上，但只用第 1–12 個月全部有值的 25 款 | 第 4–11 個月在線人數 26–37%，Twitch 19–30%。款數少，只能當對照 |
| `steam_retention` | 在榜月數和在線人數第 12 個月對第 1 個月的比值 | 735 款的 Spearman 是 -0.01，沒有單調關係。分組中位數是：0 個月 65%，1–6 個月 24–31%，7 個月以上 42% |

基準用第 1 個月，因為 SteamCharts 只有 1 日發售的遊戲有第 0 個月。

#### 高峰先後

這份資料回答不了 Twitch 與 Steam 高峰的先後，所以沒有圖，數字在 `steam_peak_timing_summary.csv`。

- 854 款 `steam_aligned` 的遊戲裡，只有 33 款的 SteamCharts 有第 0 個月，比較期間幾乎都從發售後第一個完整月開始。
- 在兩邊可比的 476 款中，54% 的 Twitch 高峰（相對月份 0–12）在第 0 個月，多半落在比較期間外。
- 期間內同月高峰占 78%。只看 Twitch 在期間內至少上榜 2 個月（219 款）或 3 個月（153 款）的遊戲，同月仍有 72% 與 73%；這兩組各有 61% 的遊戲，兩邊高峰都在期間第一個月。

同月反映的是兩邊都從第一個完整月開始衰退，不是誰先誰後。

## 熱度曲線分群與關聯規則

跑完前處理後，一個指令做完分群與規則，結果寫到 `results/clustering/` 與 `results/rules/`：

```
uv run scripts/04_mining/patterns.py
```

亂數種子固定，同樣的資料重跑得到相同的檔案。

### 熱度曲線分群

全部 1,381 款。110 款第 0–9 月從未上榜、620 款只上榜 1 個月，其餘 651 款進演算法。歐氏距離關掉 Weka 預設的自動正規化，否則每個月的強度會各自除以該月最大值，不同月份的大小不能相比。

群數取 3：它是 10 個種子兩兩 adjusted Rand index（兩種分組的一致程度，1 為相同）平均仍在 0.9 以上的最大群數。2、3、4、5 群依序是 0.98、0.92、0.82、0.59。3 群的最低值是 0.80，代表少數種子會分得不一樣；採用的是群內平方和最小的那個種子。圖是 `stability.png`，數字在 `stability.csv`。

| 群別 | 款數 | 第 0–9 月在榜月數中位數 | 第 9 月在榜比例 | 在榜者觀眾占比中位數，第 0 月 → 第 9 月 |
|---|---|---|---|---|
| 從未上榜 | 110 | 0 | 0% | — |
| 只上榜 1 個月 | 620 | 1 | 1% | 0.06% → 0.04% |
| 短暫上榜 | 444 | 2 | 9% | 0.13% → 0.05% |
| 多月在榜 | 165 | 9 | 66% | 0.62% → 0.07% |
| 高占比常駐 | 42 | 10 | 100% | 2.08% → 0.52% |

![各群的熱度曲線](results/clustering/curves.png)

三個演算法群的分界主要是上榜月數與占比高低，沒有分出「慢熱」的群。群內仍有差異，名稱描述的是整群的中位數與比例。

`groups.csv` 是每款的群別，`inputs.csv` 是分群用的向量，`curves.csv` 是圖上各月的款數與數值。

分組對做法的敏感程度：

| 和主結果比較 | 款數 | 分到同一群的比例 | adjusted Rand index |
|---|---|---|---|
| 改用第 0–12 月（13 個月版本） | 634 | 94% | 0.81 |
| EM | 651 | 66% | 0.43 |
| 打開距離自動正規化 | 651 | 63% | 0.43 |

13 個月版本逐群的重合程度（Jaccard：兩邊都在該群的款數除以任一邊在該群的款數）是短暫上榜 0.93、多月在榜 0.78、高占比常駐 0.88。EM 與正規化版本裡，42 款高占比常駐仍在同一群，但和多數多月在榜的遊戲併在一起，短暫上榜與多月在榜的界線也不同。三群是這個距離定義下的切法，不是資料裡自然分開的類型。

### 關聯規則

前件是發售時就知道的欄位：類型、題材、遊玩模式、視角、期待度；類別是上面的五個群別。評分、Metacritic、系列作標記、價格、是否免費是發售後或抓取當下的值，都不放。

類型等 0/1 欄位的「無」編成缺值，所以規則只有「具備某特徵」。Apriori 沒有前件長度上限，幾十個多數為「無」的欄位若當成項目，項目集組合會爆炸。

期待度等頻三分。同一個值不能拆到兩段，所以三段款數不完全相等：

| 缺值處理 | 低 | 中 | 高 | 2% 規則數 | 5% 規則數 |
|---|---|---|---|---|---|
| 當 0 | 0，也就是沒有期待度資料的 435 款 | 1–4 | 5 以上 | 2,509 | 405 |
| 當缺值 | 1–2 | 3–9 | 10 以上 | 2,165 | 350 |

下表的缺值欄是規則出自哪種期待度處理。所列規則的提升度 95% 區間都不含 1。

| 前件 | 群別 | 缺值 | 共同筆數 | 信賴度 | 基準率 | 提升度 | 支持度 5% |
|---|---|---|---|---|---|---|---|
| 期待度低 | 從未上榜 | 當 0 | 78 | 17.9% | 8.0% | 2.25 | 是 |
| 冒險、獨立、期待度低 | 只上榜 1 個月 | 當 0 | 75 | 68.8% | 44.9% | 1.53 | 是 |
| 解謎、單人、期待度中 | 只上榜 1 個月 | 當缺值 | 32 | 69.6% | 44.9% | 1.55 | 否 |
| 模擬、期待度高 | 短暫上榜 | 當缺值 | 30 | 57.7% | 32.2% | 1.79 | 否 |
| 期待度高 | 多月在榜 | 當缺值 | 72 | 22.6% | 11.9% | 1.90 | 是 |
| 期待度高 | 多月在榜 | 當 0 | 84 | 17.4% | 11.9% | 1.46 | 是 |
| 角色扮演、期待度高 | 多月在榜 | 當缺值 | 33 | 25.4% | 11.9% | 2.12 | 否 |
| 開放世界、期待度高 | 多月在榜 | 當 0 | 30 | 25.9% | 11.9% | 2.16 | 否 |
| 合作、多人 | 高占比常駐 | 兩者相同 | 31 | 5.8% | 3.0% | 1.89 | 否 |

讀這些規則要注意：

- 期待度的處理會改變結果。當 0 時「低」就是沒有期待度資料，它和從未上榜的關聯來自缺資料的遊戲；當缺值時沒有這條規則。「期待度高 → 多月在榜」兩種處理都在，提升度是 1.90 與 1.46。
- 高占比常駐只有 42 款，信賴度最高的規則也遠低於一半，這些特徵不能用來認出哪款會常駐。
- 表中共同筆數 30–40 的規則只略高於門檻。CSV 的 `few` 標共同筆數低於 30，`unstable_lift` 標提升度 95% 區間（信賴度的 Wilson 區間除以基準率）跨過 1；2% 的規則裡，當 0 版本有 1,787 條、當缺值版本有 1,583 條提升度不穩。
- 區間沒有做多重比較校正。兩千多條規則裡一定有一部分只是碰巧，這些結果是探索用的線索。
- 價格和是否免費沒有放進前件，有些遊戲發售後才轉免費，抓取當下的值不代表發售時。免費與否可能是很重要的因素，這裡看不到。

全部規則在 `rules_hypes_zero.csv`、`rules_hypes_missing.csv`，`meets_5pct` 標出支持度 5% 也成立的規則。`top_rules_*.csv` 是每群提升度最高、筆數足夠且穩定的前幾條，`summary.csv` 是各版本的規則數與期待度切點。
