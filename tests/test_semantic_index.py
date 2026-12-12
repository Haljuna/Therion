import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from therion.context import semantic_index
from therion.context.second_brain import SecondBrainReader
from therion.context.semantic_index import SemanticIndex, unload_all

WORDS = ['circuito', 'flip', 'loja', 'ouro', 'motor', 'pistao']


def fake_embed(texts):
    """Vetor = contagem de palavras-chave: suficiente para testar a ordem."""
    calls.append(len(texts))
    return [[t.lower().count(w) + 0.01 for w in WORDS] for t in texts]


calls = []


@pytest.fixture(autouse=True)
def _reset():
    semantic_index.resume()
    calls.clear()
    yield
    semantic_index.resume()


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / 'cofre'
    (root / '90 - Sistema da IA').mkdir(parents=True)
    (root / '10 - Projetos' / 'Therion' / 'tmp').mkdir(parents=True)
    (root / '01 - Pessoal').mkdir()
    (root / '90 - Sistema da IA' / 'Loja.md').write_text('# Loja\nGaste ouro na loja, ouro ouro.', encoding='utf-8')
    (root / '90 - Sistema da IA' / 'Motor.md').write_text('# Motor\nPistao e motor de quatro tempos.', encoding='utf-8')
    (root / '01 - Pessoal' / 'Segredo.md').write_text('# Segredo\nouro ouro ouro loja', encoding='utf-8')
    (root / '10 - Projetos' / 'Therion' / 'tmp' / 'fixture.md').write_text('ouro ouro', encoding='utf-8')
    return root


def make(vault, tmp_path):
    return SemanticIndex(str(vault), str(tmp_path / 'idx.sqlite'), embed=fake_embed)


def test_refresh_is_incremental_and_skips_tool_folders(vault, tmp_path):
    index = make(vault, tmp_path)
    assert index.refresh() == 3            # tmp/ fica de fora, como na busca por palavra
    assert index.refresh() == 0            # nada mudou: nenhuma chamada nova ao modelo
    (vault / '90 - Sistema da IA' / 'Motor.md').write_text('# Motor\nmotor motor flip', encoding='utf-8')
    assert index.refresh() == 1
    (vault / '90 - Sistema da IA' / 'Loja.md').unlink()
    index.refresh()
    # Motor não tem nada de ouro/loja: abaixo da nota mínima e sem as palavras, fica de fora.
    assert [p for p, _, _ in index.query('ouro loja')] == ['01 - Pessoal/Segredo.md']


def test_query_ranks_by_meaning(vault, tmp_path):
    index = make(vault, tmp_path)
    index.refresh()
    assert index.query('quanto ouro custa na loja?')[0][0].endswith('Loja.md') or \
        index.query('quanto ouro custa na loja?')[0][0].endswith('Segredo.md')
    assert index.query('pistao do motor')[0][0] == '90 - Sistema da IA/Motor.md'


def test_paused_index_never_calls_the_model(vault, tmp_path):
    index = make(vault, tmp_path)
    semantic_index.pause()
    assert index.refresh() == 0
    assert index.query('ouro') == []
    assert calls == []


def test_reader_mixes_meaning_but_respects_allowed_roots(vault, tmp_path):
    index = make(vault, tmp_path)
    index.refresh()
    reader = SecondBrainReader(str(vault))   # raízes padrão: 90 - Sistema da IA e Therion
    reader.semantic = index
    paths = [r.path for r in reader.search_notes('quanto ouro custa na loja')]
    assert '90 - Sistema da IA/Loja.md' in paths
    assert '01 - Pessoal/Segredo.md' not in paths          # fora das raízes liberadas
    assert all('/tmp/' not in p for p in paths)


def test_reader_keeps_exact_title_first_and_survives_broken_index(vault, tmp_path):
    reader = SecondBrainReader(str(vault))
    class Broken:
        def query(self, *a, **k):
            raise ConnectionError('Ollama fora do ar')
    reader.semantic = Broken()
    assert [r.path for r in reader.search_notes('Motor')] == ['90 - Sistema da IA/Motor.md']
    index = make(vault, tmp_path); index.refresh(); reader.semantic = index
    assert reader.search_notes('Motor')[0].path == '90 - Sistema da IA/Motor.md'


def test_unload_all_frees_every_loaded_model():
    unloaded = []

    class Fake(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = json.dumps({'models': [{'name': 'qwen3:4b'}, {'name': 'qwen3-embedding:0.6b'}]}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(body)

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert data['keep_alive'] == 0
            unloaded.append(data['model'])
            self.send_response(200); self.end_headers(); self.wfile.write(b'{}')

    server = HTTPServer(('127.0.0.1', 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = unload_all((f'http://127.0.0.1:{server.server_port}', 'http://127.0.0.1:9'), timeout=2)
    finally:
        server.shutdown()
    assert done == unloaded == ['qwen3:4b', 'qwen3-embedding:0.6b']


def test_chunks_follow_sections_and_carry_heading():
    text = '---\ntipo: x\n---\n# Nota\nintro\n\n## Prova\ndia 10\n\n## Trabalho\nentrega'
    assert semantic_index.chunks(text, 'Nota') == [
        'Nota\n# Nota\nintro', 'Nota > Prova\n## Prova\ndia 10', 'Nota > Trabalho\n## Trabalho\nentrega']


def test_query_drops_weak_meaning_but_keeps_rare_word_match(tmp_path):
    root = tmp_path / 'v'
    root.mkdir()
    (root / 'Ouro.md').write_text('# Ouro\nouro ouro loja', encoding='utf-8')
    (root / 'Placa.md').write_text('# Placa\nA placa XJ-42 queimou no circuito.', encoding='utf-8')
    (root / 'Nada.md').write_text('# Nada\ntexto qualquer', encoding='utf-8')
    # Pergunta oposta a todas as notas no vetor: o que aparecer veio só do BM25.
    embed = lambda texts: [[-1.0, -1.0] if t.startswith('Instruct:') else [1.0, 0.5] for t in texts]
    index = SemanticIndex(str(root), str(tmp_path / 'i.sqlite'), embed=embed)
    index.refresh()
    assert [p for p, _, _ in index.query('xj 42')] == ['Placa.md']
    assert index.query('flip') == []   # nenhuma nota fala disso: nada inventado


def test_new_chunk_version_reindexes_everything(vault, tmp_path, monkeypatch):
    assert make(vault, tmp_path).refresh() == 3
    monkeypatch.setattr(semantic_index, 'CHUNK_VERSION', 'teste')
    assert make(vault, tmp_path).refresh() == 3
    assert make(vault, tmp_path).refresh() == 0


def test_bm25_prefers_rare_word():
    docs = [['loja', 'ouro'], ['loja', 'motor'], ['loja', 'loja', 'loja']]
    scores = semantic_index.bm25(['loja', 'ouro'], docs)
    assert scores.index(max(scores)) == 0


def test_warm_keeps_model_loaded_but_not_during_game(vault, tmp_path):
    """12/12: sem o modelo de vetor carregado, a 1a busca levava 25-32 s e passava do prazo de 30 s do search_notes."""
    index = make(vault, tmp_path)
    index.warm()
    assert calls == [1]
    semantic_index.pause()
    index.warm()
    assert calls == [1]
