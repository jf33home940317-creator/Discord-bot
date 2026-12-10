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


class TestPickBestMatch:
    """Choosing among YouTube Music fallback results.

    YouTube hides plain search results behind "Confirm your age" for some
    queries (e.g. 偷偷愛) when signed out, so the bot falls back to YouTube
    Music search and has to pick one of its song/video candidates.
    """

    def test_prefers_title_containing_the_query(self):
        entries = [
            {'id': 'a', 'title': '輕熟女27&我只在乎你'},
            {'id': 'b', 'title': '無法度按捺'},
            {'id': 'c', 'title': '無法度安捺 x 輕熟女27'},
        ]
        assert music.MusicCog._pick_best_match('無法度安捺 x 輕熟女27', entries) == 'c'

    def test_match_ignores_spacing_punctuation_and_case(self):
        entries = [{'id': 'a', 'title': 'Other'}, {'id': 'b', 'title': 'Never Gonna Give You Up!'}]
        assert music.MusicCog._pick_best_match('never gonna  give you up', entries) == 'b'

    def test_falls_back_to_first_candidate(self):
        entries = [{'id': 'a', 'title': '偷偷爱'}, {'id': 'b', 'title': 'something else'}]
        assert music.MusicCog._pick_best_match('偷偷愛', entries) == 'a'

    def test_skips_empty_and_idless_entries(self):
        entries = [None, {'title': '偷偷愛'}, {'id': 'x', 'title': '偷偷愛'}]
        assert music.MusicCog._pick_best_match('偷偷愛', entries) == 'x'

    def test_none_when_no_candidates(self):
        assert music.MusicCog._pick_best_match('偷偷愛', []) is None


# ── Silent-track retry ────────────────────────────────────────────────
#
# YouTube occasionally answers a single stream URL with 403. ffmpeg then
# exits before producing any audio, discord.py reports a clean finish, and
# the bot moved straight on to the next track. A track that ends having
# produced (almost) no audio is now re-resolved and retried once.

NEXT = TRACK._replace(title='Next Song', webpage_url='https://www.youtube.com/watch?v=next1')


class _FakeAudio:
    """Stands in for FFmpegPCMAudio: yields `frames` frames then b''."""

    def __init__(self, url='', frames=0):
        self.url = url
        self._left = frames
        self.cleaned = False

    def read(self):
        if self._left > 0:
            self._left -= 1
            return b'\x00' * 3840
        return b''

    def is_opus(self):
        return False

    def cleanup(self):
        self.cleaned = True


class _FakeVoiceClient:
    def __init__(self):
        self.played = []

    def is_playing(self):
        return False

    def is_paused(self):
        return False

    def play(self, source, after=None):
        self.played.append(source)


class _FakeVoiceGuild(_FakeGuild):
    def __init__(self):
        super().__init__()
        self.voice_client = _FakeVoiceClient()


def _ended(cog, frames):
    """Pretend the current track just finished after producing `frames`."""
    src = music._TrackedSource(_FakeAudio(frames=frames))
    while src.read():
        pass
    cog._sources[GUILD] = src


class TestTrackedSource:
    def test_counts_only_frames_with_audio(self):
        src = music._TrackedSource(_FakeAudio(frames=3))
        while src.read():
            pass
        src.read()
        assert src.frames == 3

    def test_delegates_to_inner_source(self):
        inner = _FakeAudio()
        src = music._TrackedSource(inner)
        assert src.is_opus() is False
        src.cleanup()
        assert inner.cleaned


class TestShouldRetrySilent:
    def test_retries_a_track_that_produced_no_audio(self, cog):
        cog.now_playing[GUILD] = TRACK
        _ended(cog, frames=0)
        assert cog._should_retry_silent(GUILD) is True

    def test_only_once_per_track(self, cog):
        cog.now_playing[GUILD] = TRACK
        _ended(cog, frames=0)
        assert cog._should_retry_silent(GUILD) is True
        _ended(cog, frames=0)
        assert cog._should_retry_silent(GUILD) is False

    def test_no_retry_after_real_playback(self, cog):
        cog.now_playing[GUILD] = TRACK
        _ended(cog, frames=music.MIN_AUDIBLE_FRAMES)
        assert cog._should_retry_silent(GUILD) is False

    def test_no_retry_when_user_skipped(self, cog):
        """A skip right after starting is the user's choice, not a failure."""
        cog.now_playing[GUILD] = TRACK
        _ended(cog, frames=0)
        cog._request_skip(GUILD)
        assert cog._should_retry_silent(GUILD) is False
        assert GUILD in cog._skip_requests, 'skip must still be honoured afterwards'

    def test_no_retry_when_nothing_played(self, cog):
        assert cog._should_retry_silent(GUILD) is False

    def test_cleanup_forgets_playback_state(self, cog):
        cog.now_playing[GUILD] = TRACK
        _ended(cog, frames=0)
        cog._cleanup_guild(GUILD)
        assert GUILD not in cog._sources
        assert GUILD not in cog._silent_retried


class TestPlayNextAfterSilentTrack:
    """The playback engine wiring, with Discord, ffmpeg and YouTube faked."""

    @pytest.fixture
    def engine(self, cog, monkeypatch):
        monkeypatch.setattr(cog, 'fetch_stream_url', lambda url: 'fresh:' + url)
        monkeypatch.setattr(cog, '_make_source', lambda url: _FakeAudio(url))
        monkeypatch.setattr(cog, '_schedule_prefetch', lambda gid: None)
        cog.autoplay[GUILD] = False
        cog.now_playing[GUILD] = TRACK
        cog.queues[GUILD] = music.deque([NEXT])
        return cog, _FakeVoiceGuild()

    def test_silent_track_is_retried_with_a_fresh_url(self, engine):
        cog, guild = engine
        _ended(cog, frames=0)
        asyncio.run(cog._play_next_async(guild))
        played = guild.voice_client.played
        assert [s.inner.url for s in played] == ['fresh:' + TRACK.webpage_url]
        assert cog.now_playing[GUILD] == TRACK
        assert list(cog.queues[GUILD]) == [NEXT], 'queue must be untouched by a retry'

    def test_moves_on_when_the_retry_is_silent_too(self, engine):
        cog, guild = engine
        _ended(cog, frames=0)
        asyncio.run(cog._play_next_async(guild))   # retry
        _ended(cog, frames=0)
        asyncio.run(cog._play_next_async(guild))   # give up, play next
        assert [s.inner.url for s in guild.voice_client.played] == [
            'fresh:' + TRACK.webpage_url, 'fresh:' + NEXT.webpage_url]
        assert cog.now_playing[GUILD] == NEXT

    def test_normal_end_advances_without_retry(self, engine):
        cog, guild = engine
        _ended(cog, frames=music.MIN_AUDIBLE_FRAMES + 1)
        asyncio.run(cog._play_next_async(guild))
        assert [s.inner.url for s in guild.voice_client.played] == ['fresh:' + NEXT.webpage_url]
