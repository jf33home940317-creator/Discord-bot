"""Playback smoke test, run against a freshly built image before it replaces
the running bot:

    docker run --rm -i --entrypoint python discord-bot-dcbot - < smoke_test.py

It resolves a stream through the bot's own code path and then has ffmpeg
actually read audio from it. Resolving a URL is not enough: in December 2026
yt-dlp kept resolving URLs that YouTube then refused with 403, and the bot
skipped every track.
"""
import os
import subprocess
import sys

os.environ.setdefault('SPOTIFY_CLIENT_ID', 'smoke-test')
os.environ.setdefault('SPOTIFY_CLIENT_SECRET', 'smoke-test')

import discord
from discord.ext import commands

import music

VIDEO = 'https://www.youtube.com/watch?v=jNQXAC9IVRw'  # "Me at the zoo", 19s, stable

cog = music.MusicCog(commands.Bot(command_prefix='!', intents=discord.Intents.default()))
track = cog.fetch_audio(VIDEO)
print(f'resolved: {track.title}')

result = subprocess.run(
    [music.FFMPEG_EXECUTABLE, '-v', 'error', '-t', '5', '-i', track.url, '-f', 'null', '-'],
    capture_output=True, text=True, timeout=90,
)
if result.returncode != 0:
    print(f'ffmpeg could not read the stream (rc={result.returncode}):')
    print(result.stderr.strip()[-500:])
    sys.exit(1)
print('ffmpeg read 5s of audio: OK')
