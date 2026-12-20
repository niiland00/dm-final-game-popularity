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

## 分析與結果

分析流程、結果與研究限制集中在分析文件，可直接跳到下列段落。

- [前處理與轉換](docs/analysis.md#前處理與轉換)
- [分析設計](docs/analysis.md#分析設計)
- [描述分析](docs/analysis.md#描述分析)
- [熱度曲線分群](docs/analysis.md#熱度曲線分群)
- [關聯規則](docs/analysis.md#關聯規則)
- [分類模型](docs/analysis.md#分類模型)
- [評估與結論](docs/analysis.md#評估與結論)
- [方法對照表](docs/analysis.md#方法對照表)
- [提案對照表](docs/analysis.md#提案對照表)
