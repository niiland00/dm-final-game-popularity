# dm-final-game-popularity

用 Twitch 直播數據與 IGDB、Steam 的遊戲資料，分析 2016–2023 年遊戲發售前後的人氣變化，並嘗試用發售初期的表現預測後續人氣。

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
