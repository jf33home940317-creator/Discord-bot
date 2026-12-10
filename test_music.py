"""Tests for MusicCog playback-advance logic.

These cover the pure state decisions in the playback engine (no Discord
gateway, no ffmpeg, no network), which is where the skip/loop interaction
lives.
"""
import os

import pytest

os.environ.setdefault('SPOTIFY_CLIENT_ID', 'test-id')
os.environ.setdefault('SPOTIFY_CLIENT_SECRET', 'test-secret')

import discord
from discord.ext import commands

import music

GUILD = 12345

TRACK = music.TrackInfo(
    title='Test Song',
    url='https://stream.example/audio',
    duration='3:21',
    thumbnail='https://i.ytimg.com/vi/abc123/hqdefault.jpg',
    webpage_url='https://www.youtube.com/watch?v=abc123',
)


@pytest.fixture
def cog():
    bot = commands.Bot(command_prefix='!', intents=discord.Intents.default())
    return music.MusicCog(bot)


class TestShouldReplayCurrent:
    def test_no_replay_when_loop_off(self, cog):
        cog.now_playing[GUILD] = TRACK
        assert cog._should_replay_current(GUILD) is False

    def test_replays_when_loop_on(self, cog):
        cog.loop_mode[GUILD] = True
        cog.now_playing[GUILD] = TRACK
        assert cog._should_replay_current(GUILD) is True

    def test_no_replay_when_loop_on_but_nothing_playing(self, cog):
        cog.loop_mode[GUILD] = True
        assert cog._should_replay_current(GUILD) is False

    def test_skip_overrides_loop(self, cog):
        """The bug: /skip was a no-op while /loop was on."""
        cog.loop_mode[GUILD] = True
        cog.now_playing[GUILD] = TRACK
        cog._request_skip(GUILD)
        assert cog._should_replay_current(GUILD) is False

    def test_skip_yields_loop_only_once(self, cog):
        """After the skipped advance, loop mode must be active again."""
        cog.loop_mode[GUILD] = True
        cog.now_playing[GUILD] = TRACK
        cog._request_skip(GUILD)
        assert cog._should_replay_current(GUILD) is False
        assert cog._should_replay_current(GUILD) is True

    def test_skip_request_is_per_guild(self, cog):
        other = 999
        cog.loop_mode[GUILD] = True
        cog.now_playing[GUILD] = TRACK
        cog.loop_mode[other] = True
        cog.now_playing[other] = TRACK
        cog._request_skip(GUILD)
        assert cog._should_replay_current(other) is True
        assert cog._should_replay_current(GUILD) is False

    def test_cleanup_clears_pending_skip(self, cog):
        cog.loop_mode[GUILD] = True
        cog.now_playing[GUILD] = TRACK
        cog._request_skip(GUILD)
        cog._cleanup_guild(GUILD)
        cog.loop_mode[GUILD] = True
        cog.now_playing[GUILD] = TRACK
        assert cog._should_replay_current(GUILD) is True
