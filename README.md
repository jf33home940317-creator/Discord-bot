# Discord Music Bot

Discord 語音頻道音樂機器人，支援 YouTube / Spotify 搜尋與播放。

## 功能

### 播放

- `/play <歌名或URL>` — 播放音樂（YouTube 單曲 / YouTube 播放清單 / Spotify 單曲）
- `/playnext <歌名或URL>` — 插播，插入佇列最前面，下一首優先播放
- `/skip` — 跳過目前這首
- `/stop` — 停止播放並離開語音頻道
- `/pause` / `/resume` — 暫停 / 繼續播放

### 佇列管理

- `/queue [頁碼]` — 顯示播放佇列（每頁 10 首）
- `/remove <編號>` — 移除佇列中指定位置的歌曲
- `/remove-playlist [編號]` — 移除整個 YouTube 播放清單；不填編號會先列出佇列中的所有清單供選擇
- `/shuffle` — 隨機洗牌佇列

### 播放模式

- `/loop` — 切換單曲循環
- `/autoplay` — 切換自動推薦播放（**預設開啟**）。佇列播完時，會依最後一首歌去抓 YouTube 推薦接著播，並避開最近播過的 50 首

### 其他

- `/nowplaying` — 顯示目前播放的歌曲（含控制按鈕）
- `/help` — 顯示指令說明

### 互動按鈕

播放時會附上控制面板，可直接點擊：暫停/繼續、跳過、循環、洗牌、停止。

### 自動離開

語音頻道只剩 Bot 一人時，會等 30 秒；期間有人回來就取消，否則清空佇列並離開。

## 環境需求

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html)

yt-dlp 是透過 Python API 呼叫的，隨 `requirements.txt` 一起安裝，不需要另外準備執行檔。

## 設定

建立 `.env` 檔案：

```env
DISCORD_TOKEN=你的_Discord_Bot_Token
SPOTIFY_CLIENT_ID=你的_Spotify_Client_ID
SPOTIFY_CLIENT_SECRET=你的_Spotify_Client_Secret
```

可選環境變數：

| 變數 | 說明 | 預設值 |
|------|------|--------|
| `FFMPEG_PATH` | FFmpeg 執行檔路徑 | Windows: `C:\ffmpeg\bin\ffmpeg.exe` / 其他: `ffmpeg` |

## 本機執行

```bash
pip install -r requirements.txt
python main.py
```

Windows 也可以雙擊 `run.bat`。

## 以 Docker 部署

`.env` 由 compose 在執行期注入，不會進到 image 裡：

```bash
docker compose up -d --build
```

查看狀態與日誌：

```bash
docker compose ps
docker compose logs -f
```

容器設定為 `restart: unless-stopped`，開機與崩潰後都會自動拉起；日誌有大小上限（10MB × 3），不會無限成長。

### 自動部署

GitHub Actions 在自架 runner 上執行，流程是：拉取程式碼 → 建置 image → **試播檢查** → 重啟容器 → **健康檢查**。

- **觸發時機**：`main` 有新 commit 時；每週一 02:00（台北）定期重建一次以更新 yt-dlp；也可以在 Actions 頁面手動執行。
- **試播檢查**（`smoke_test.py`）：用新 image 實際讀 5 秒音訊。失敗就停在這一步，舊容器繼續服務，壞掉的版本不會上線。
- **健康檢查**：等新容器在日誌印出「已上線」，150 秒內沒看到就讓這次部署失敗。

這兩道檢查抓不到「Bot 在送聲音、但頻道裡聽不到」這種狀況，所以升級語音相關套件後，請實際進語音頻道聽一次。

## 升級相依套件

- **yt-dlp**：不鎖版本，每週自動更新，不需要手動處理。
- **其他所有 Python 套件**（含間接相依）：版本固定在 `constraints.txt`，重建 image 也不會變。

要升級時（例如 discord.py 出了新版）：

1. 修改 `requirements.txt` 裡的版本。**discord.py 和 davey 要一起升**：davey 負責語音加密，版本跟 discord.py 對不上時 Bot 會顯示在播、但頻道裡沒有聲音，而且日誌不會有任何錯誤。
2. 在伺服器的專案目錄裡，用乾淨的容器重新產生版本清單：

   ```bash
   docker run --rm -v "$PWD":/src -w /src python:3.12-slim sh -c \
     'pip install -q --root-user-action=ignore -r requirements.txt && pip freeze | grep -viE "^(yt-dlp|pip)=="'
   ```

   用輸出取代 `constraints.txt` 裡的版本行，保留最上面的說明。
3. 開 PR 合併。部署完成後，**進語音頻道實際聽一次**。

## 專案結構

```
main.py                   # Bot 進入點、/help 指令
music.py                  # 音樂播放核心（MusicCog + MusicControls）
requirements.txt          # Python 依賴
constraints.txt           # 所有套件的確切版本（yt-dlp 除外）
smoke_test.py             # 部署前的試播檢查
Dockerfile                # 容器映像
docker-compose.yml        # 部署設定（env_file、重啟策略、日誌上限）
.github/workflows/        # 自動部署
.env                      # 環境變數（不上傳）
run.bat                   # Windows 本機啟動
docs/                     # 初期的設計與實作規劃文件
```

## License

MIT
