"""12/12 ao vivo: um "tocar" do Spotify incerto em 04/12 bloqueava todo "toca música" para sempre."""
import pytest

from therion.agent.contracts import ToolCall
from therion.agent.store import SessionStore


@pytest.fixture
def store(tmp_path):
    now = [1000.0]
    return SessionStore(tmp_path / 's.sqlite3', clock=lambda: now[0]), now


def uncertain(store, call, effect):
    store.begin(call, 's', 't', effect)
    store.finish(call.id, 'uncertain')


def test_mcp_free_action_can_repeat_after_two_minutes(store):
    db, now = store
    uncertain(db, ToolCall('mcp_spotify_control_playback', {'action': 'play'}), 'write')
    with pytest.raises(ValueError, match='incerta'):
        db.begin(ToolCall('mcp_spotify_control_playback', {'action': 'play'}), 's', 't2', 'write')
    now[0] += 121
    db.begin(ToolCall('mcp_spotify_control_playback', {'action': 'play'}), 's', 't3', 'write')


def test_other_effects_stay_blocked(store):
    db, now = store
    uncertain(db, ToolCall('apps_open', {'name': 'x'}), 'write')
    uncertain(db, ToolCall('mcp_spotify_create_playlist', {'name': 'x'}), 'external')
    now[0] += 10_000
    with pytest.raises(ValueError, match='incerta'):
        db.begin(ToolCall('apps_open', {'name': 'x'}), 's', 't2', 'write')
    with pytest.raises(ValueError, match='incerta'):
        db.begin(ToolCall('mcp_spotify_create_playlist', {'name': 'x'}), 's', 't2', 'external')
