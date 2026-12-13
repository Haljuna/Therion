"""12/12 (E): frase repetida pelo transcritor e "transfere a música para <aparelho>" sem o modelo."""
import pytest
from therion.agent.contracts import ToolResult
from therion.context.language import collapse_repeat
from tests.test_agent_mcp_topics import host, _text, DEVICES


@pytest.mark.parametrize('phrase,expected', [
    ('Retoma o Spotify Retoma o Spotify', 'Retoma o Spotify'),
    ('Retoma o Spotify. Retoma o Spotify.', 'Retoma o Spotify.'),
    ('Que horas são? Que horas são?', 'Que horas são?'),
    ('Não não', 'Não não'),                       # curto demais: fica como veio
    ('Anota que o pão acabou', 'Anota que o pão acabou'),
])
def test_repeated_phrase_is_collapsed(phrase, expected):
    assert collapse_repeat(phrase) == expected


def _with_transfer(instance):
    instance._agent_config['mcp_servers'][1]['tools'].append({'name': 'transfer_playback'})
    instance._fixture_replies.update(mcp_spotify_list_devices=lambda args: ToolResult('success', data=DEVICES))


@pytest.mark.parametrize('phrase,device,name', [
    ('Transfere a música pro computador', 'pc', 'MARCUS'),
    ('Transfere a música para o Echo Show', 'eco', 'Echo Show'),
    ('Passa o Spotify pro PC', 'pc', 'MARCUS'),
])
def test_transfer_goes_straight_to_the_device(host, phrase, device, name):
    instance, seen = host
    _with_transfer(instance)
    result = instance.process_command(phrase)
    assert seen == []
    assert instance._fixture_called[-1] == ('mcp_spotify_transfer_playback', {'device_id': device, 'play': True})
    assert result.status == 'success' and result.message.split('\n\nFontes consultadas:', 1)[0] == f'Passei a música para {name}.'


def test_transfer_to_unknown_device_lists_the_ones_found(host):
    instance, seen = host
    _with_transfer(instance)
    result = instance.process_command('Transfere a música para a TV da sala')
    assert seen == []
    assert all(row[0] != 'mcp_spotify_transfer_playback' for row in instance._fixture_called)
    assert result.message.split('\n\nFontes consultadas:', 1)[0] == 'Não achei tv da sala no Spotify. Aparelhos abertos: Echo Show, MARCUS.'


def test_repeated_music_order_still_goes_direct(host):
    instance, seen = host
    result = instance.process_command('Retoma o Spotify Retoma o Spotify')
    assert seen == []
    assert instance._fixture_called[-1][0] == 'mcp_spotify_control_playback'
