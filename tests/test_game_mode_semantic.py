"""Modo de jogo também desliga a busca por sentido e tira da placa os modelos do Ollama."""
import threading
from types import SimpleNamespace

import pytest

from therion.context import semantic_index
from tests.test_reminders import app, close, make_window  # noqa: F401  (fixture app)


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    win = make_window(app, tmp_path, monkeypatch, True)
    freed, warmed = [], []
    monkeypatch.setattr(semantic_index, 'unload_all', lambda *a, **k: freed.append(True) or [])
    provider = SimpleNamespace(unload=lambda: None, warm=lambda: warmed.append(True))
    win._orchestrator.ai_core = SimpleNamespace(_provider=provider)
    win._orchestrator.second_brain.semantic = None
    win.freed, win.warmed = freed, warmed
    yield win
    semantic_index.resume()
    win._game_forced = False
    close(app, win)


def join_threads():
    for t in threading.enumerate():
        if t.name.startswith('therion-game'):
            t.join(5)


def test_test_windows_never_touch_the_real_ollama(window):
    assert window._game_free is False            # sem semantic_search.enabled na configuração
    window._set_game_mode(True)
    join_threads()
    assert semantic_index.paused() and window.freed == []


def test_game_mode_pauses_frees_and_comes_back(window):
    window._game_free = True
    window._set_game_mode(True)
    join_threads()
    assert semantic_index.paused()
    assert window.freed                            # tirou todos os modelos da placa
    window.freed.clear()
    window._poll_reminders()                       # a cada volta do relógio confere de novo
    join_threads()
    assert window.freed
    window._set_game_mode(False)
    join_threads()
    assert not semantic_index.paused()
    assert window.warmed == [True]                 # modelo de conversa já carregado de volta
