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
  | `steam_price`、`steam_is_free`、`steam_dlc_count`、`steam_achievements`、`steam_supported_languages`、`is_series` | 抓取當下的值；有些遊戲後來才轉免費 |
  | `twitch_peak_month`、`twitch_months_in_top200`、`twitch_months_observed`、`twitch_share_month3_to_month1` | 由發售後 12 個月的熱度算出，是標籤 |

  `is_series` 會偷看到未來：Among Us 在 2018 年發售時不是系列作，後來才出衍生作，欄位卻是 1。
- 做 Steam 驗證，也就是比較 Twitch 和 SteamCharts 或評論時，只用 `games.csv` 的 `steam_aligned` 為 1 的遊戲。`panel_monthly.csv` 同一列的 Twitch 是首發後第 N 個月，Steam 是 Steam 上架後第 N 個月，兩個發售日差距大的遊戲，這兩者不是同一段時間。只做 Twitch 分析時全部遊戲照用。
- 結論是相關，不能說成直播造成銷量或人氣。
- 遊戲掉出前 200 名的月份沒有數字，記成「低於當月第 200 名」，不要當成 0。
- 發售前就進前 200 名的遊戲不多，而且混有搶先體驗、其他平台先發售與同名誤配，「發售前」的分析要先清理。
- Twitch 前 200 名混有 Just Chatting、Music、Art、Slots 這類非遊戲分類，前處理第一步要拿掉。

### 還沒決定

- 「後續人氣」用哪個衡量：Twitch 是否仍在前 200 名、SteamCharts 在線人數、Steam 每月評論數，或多個並用。
- 是否把每款遊戲的熱度曲線分群，例如爆紅後下滑、慢熱、長青。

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
