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
- 研究對象是進過 Twitch 每月前 200 名的遊戲，結論只適用於這個範圍。
- 結論是相關，不能說成直播造成銷量或人氣。
- 遊戲掉出前 200 名的月份沒有數字，記成「低於當月第 200 名」，不要當成 0。
- 發售前就進前 200 名的遊戲不多，而且混有搶先體驗、其他平台先發售與同名誤配，「發售前」的分析要先清理。
- Twitch 前 200 名混有 Just Chatting、Music、Art、Slots 這類非遊戲分類，前處理第一步要拿掉。

### 還沒決定

- 「後續人氣」用哪個衡量：Twitch 是否仍在前 200 名、SteamCharts 在線人數、Steam 每月評論數，或多個並用。
- 是否把每款遊戲的熱度曲線分群，例如爆紅後下滑、慢熱、長青。
- 是否用 Twitch 官方 API 把遊戲名稱換成分類編號，和 IGDB 的 `twitch_game_id` 精確對應，取代名稱比對。

## 資料夾

| 路徑 | 放什麼 |
|---|---|
| `scripts/01_collection/` | 資料蒐集：抓取原始資料 |
| `scripts/02_preprocessing/` | 前處理：清理缺值與重複、統一格式 |
| `scripts/03_transformation/` | 轉換：合併資料、產生分析用的欄位 |
| `scripts/04_mining/` | 探勘：分類與預測模型，包含 R 腳本與 Weka 設定 |
| `scripts/05_evaluation/` | 評估與呈現：比較模型、畫圖 |
| `results/` | 產出的圖表與分析結果 |
| `data/raw/` | 原始資料，由程式抓到本機，不進 git |
| `data/processed/` | 清理、合併後給 Weka／R 用的資料，不進 git |

## 開始使用

1. 安裝 [uv](https://docs.astral.sh/uv/)。
2. 到 [Twitch 開發者後台](https://dev.twitch.tv/console/apps)註冊一個應用程式，取得 Client ID 與 Client Secret，抓 IGDB 資料要用。
3. 把 `.env.example` 複製成 `.env`，填入這兩個值。`.env` 不會進 git。
4. 抓資料：

```
uv run scripts/01_collection/init_data.py
```

已經有的檔案會跳過，中斷後重跑就會接著抓。SteamCharts 與 Steam 評論數要逐款抓取，每秒最多一個請求，第一次分別約需 30 分鐘與 20 分鐘。

IGDB 每次都抓最新內容，筆數可能與表中不同。要讓全組的結果一致，就由一個人抓好，把 `igdb_games_2016_2023.csv` 放進其他人的 `data/raw/`。

## 資料

| 資料 | 來源 | 檔案 |
|---|---|---|
| Twitch 每月前 200 名遊戲（2016-01 至 2024-09） | [Kaggle](https://www.kaggle.com/datasets/rankirsh/evolution-of-top-games-on-twitch/data)，CC0 | `data/raw/twitch_top_games_monthly.csv` |
| Twitch 平台每月總量（2016-01 至 2024-09） | 同上 | `data/raw/twitch_global_monthly.csv` |
| IGDB 遊戲資訊（125,778 款） | [IGDB API](https://api-docs.igdb.com/) | `data/raw/igdb_games_2016_2023.csv` |
| Steam 遊戲資訊（124,146 款） | [Steam Games Dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset)，MIT | `data/raw/steam_games.csv` |
| SteamCharts 發售後 12 個月在線人數 | [SteamCharts](https://steamcharts.com/) | `data/raw/steamcharts_first_12_months.csv` |
| Steam 每月評論數 | [Steam 商店](https://store.steampowered.com/)的評論圖表 | `data/raw/steam_reviews_monthly.csv` |

使用時要注意：

- Twitch 的檔案編碼是 cp1252，其他是 UTF-8。
- Twitch 沒有遊戲編號，只能用名稱對應 IGDB，會混入同名的其他遊戲，例如 Steam 上有一款遊戲就叫 Just Chatting，合併後要檢查；IGDB 再用 `steam_appid` 對應 Steam，一款遊戲有多個時以 `|` 分隔。
- Steam 的 `tags`、`user_score`、`score_rank` 在來源版本裡幾乎沒有值。
- Steam 的評論數、擁有者數、`peak_ccu` 與遊玩時間是抓取當下的數字，不是發售初期的。
- SteamCharts 與 Steam 評論數只抓 2016–2023 年在 Steam 發售、且能對應到 Twitch 前 200 名的遊戲，共 1,072 款。
- SteamCharts 約有 90 款的頁面回傳伺服器錯誤，檔案裡沒有，每次抓到的款式可能略有不同；另有遊戲在發售後某些月份沒有紀錄，欄位是空的。`Month1` 是發售後第一個完整日曆月。
- Steam 評論數是一款遊戲一個月一列（`Month` 為 UTC 的 `YYYY-MM`），包含所有語言，含發售當月與更早的搶先體驗期間。最後一個月是抓取當月，未滿一個月。沒有評論的月份不會有列，月份並不連續，分析時要補 0。
- Steam 評論數的加總和 `steam_games.csv` 的 `positive`、`negative` 不相等：抓取時間不同，部分遊戲的差距超過三成，兩者不要混用。
- 少數遊戲（剛發售或已下架）的評論圖表只有週彙整或沒有內容，Steam 評論數檔案裡沒有。
