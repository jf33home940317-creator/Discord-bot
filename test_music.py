"""Tests for MusicCog playback-advance logic.

These cover the pure state decisions in the playback engine (no Discord
gateway, no ffmpeg, no network), which is where the skip/loop interaction
lives.
"""
import asyncio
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


class _FakeGuild:
    """Stands in for discord.Guild; MusicControls only stores it."""

    def __init__(self, guild_id: int = GUILD):
        self.id = guild_id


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


class TestGuildOnly:
    """Slash commands must be guild-only.

    In a DM interaction.guild is None, so every handler that reaches for
    interaction.guild.voice_client or interaction.user.voice raised
    AttributeError and Discord showed "the application did not respond".
    """

    def test_every_cog_command_is_guild_only(self, cog):
        commands_ = cog.get_app_commands()
        assert commands_, 'cog registered no app commands'
        not_guild_only = [c.name for c in commands_ if not c.guild_only]
        assert not_guild_only == []


class TestMusicControlsMessage:
    def test_message_defaults_to_none(self, cog):
        """View.message is not provided by discord.py, so __init__ must set it."""
        view = music.MusicControls(cog, _FakeGuild())
        assert view.message is None

    def test_on_timeout_without_message_does_not_raise(self, cog):
        """on_timeout reads self.message; it must not blow up when a send failed."""
        view = music.MusicControls(cog, _FakeGuild())
        asyncio.run(view.on_timeout())
        assert all(item.disabled for item in view.children)
