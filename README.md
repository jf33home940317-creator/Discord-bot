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

`main` 分支有新的 commit 時，GitHub Actions 會在自架 runner 上拉取程式碼、重建 image 並重啟容器。

## 專案結構

```
main.py                   # Bot 進入點、/help 指令
music.py                  # 音樂播放核心（MusicCog + MusicControls）
requirements.txt          # Python 依賴
Dockerfile                # 容器映像
docker-compose.yml        # 部署設定（env_file、重啟策略、日誌上限）
.github/workflows/        # 自動部署
.env                      # 環境變數（不上傳）
run.bat                   # Windows 本機啟動
docs/                     # 初期的設計與實作規劃文件
```

## License

MIT
