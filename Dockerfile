FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libopus0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt constraints.txt ./
# -c 讓間接相依也固定在 constraints.txt 的版本（yt-dlp 除外）
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt

COPY . .

CMD ["python", "main.py"]
