"""Tests for the bot entry point: command scope and the error handler."""
import asyncio
import os

import pytest

os.environ.setdefault('SPOTIFY_CLIENT_ID', 'test-id')
os.environ.setdefault('SPOTIFY_CLIENT_SECRET', 'test-secret')
os.environ.setdefault('DISCORD_TOKEN', 'test-token')

import discord
from discord import app_commands

import main


class _FakeResponse:
    def __init__(self, done: bool):
        self._done = done
        self.sent = None

    def is_done(self) -> bool:
        return self._done

    async def send_message(self, content, ephemeral=False):
        self.sent = (content, ephemeral)
        self._done = True


class _FakeFollowup:
    def __init__(self):
        self.sent = None

    async def send(self, content, ephemeral=False):
        self.sent = (content, ephemeral)


class _FakeInteraction:
    """Enough of discord.Interaction for the error handler."""

    def __init__(self, *, already_responded: bool = False):
        self.response = _FakeResponse(already_responded)
        self.followup = _FakeFollowup()
        self.command = None


def _handle(error, *, already_responded=False) -> _FakeInteraction:
    it = _FakeInteraction(already_responded=already_responded)
    asyncio.run(main.on_app_command_error(it, error))
    return it


class TestHelpCommandScope:
    def test_help_is_guild_only(self):
        assert main.help_command.guild_only


class TestAppCommandErrorHandler:
    def test_dm_usage_gets_a_clear_message(self):
        """guild_only raises NoPrivateMessage; the user should be told why."""
        it = _handle(app_commands.NoPrivateMessage())
        content, ephemeral = it.response.sent
        assert ephemeral
        assert '伺服器' in content

    def test_unexpected_error_still_answers_the_user(self):
        it = _handle(app_commands.AppCommandError('boom'))
        content, ephemeral = it.response.sent
        assert ephemeral
        assert content

    def test_uses_followup_when_already_responded(self):
        """A deferred command cannot use response.send_message again."""
        it = _handle(app_commands.AppCommandError('boom'), already_responded=True)
        assert it.response.sent is None
        assert it.followup.sent is not None

    def test_unexpected_error_is_logged(self, caplog):
        with caplog.at_level('ERROR'):
            _handle(app_commands.AppCommandError('boom'))
        assert caplog.records

    def test_expected_error_is_not_logged_as_error(self, caplog):
        """A DM is user error, not a bug; it should not spam the log."""
        with caplog.at_level('ERROR'):
            _handle(app_commands.NoPrivateMessage())
        assert not caplog.records
