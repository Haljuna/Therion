"""Busca por sentido no Segundo Cérebro (vetores do Ollama + SQLite).

O índice só guarda fatias das notas e os vetores delas. Quem decide o que pode
ser mostrado continua sendo o SecondBrainReader (raízes e escopo da tarefa).
No modo de jogo o índice fica pausado: não carrega modelo nenhum na placa.
"""

import json
import math
import os
import re
import sqlite3
import threading
import unicodedata
import urllib.request
from array import array

MODEL = 'qwen3-embedding:0.6b'
QUERY_PREFIX = 'Instruct: Dada uma pergunta, encontre a nota que responde\nQuery: '
# Mesmas pastas que a busca por palavra ignora (second_brain.search_notes).
SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache',
             '.ruff_cache', 'tmp', '.obsidian', '.trash', '.stversions', '.opencode', '.agents', '.claude'}
MAX_NOTE_BYTES = 2_000_000
# Mudou o jeito de fatiar? Suba o número: o índice inteiro é refeito no próximo refresh.
CHUNK_VERSION = '2'
# Medido no cofre real (03/12/2026, qwen3-embedding:0.6b): nota que responde fica em 0,6+,
# pergunta sem nota nenhuma (receita, bitcoin) fica abaixo de 0,49.
MIN_SCORE = 0.5
STOPWORDS = {'a', 'o', 'as', 'os', 'de', 'do', 'da', 'dos', 'das', 'e', 'em', 'no', 'na', 'nos', 'nas', 'um', 'uma',
             'que', 'para', 'por', 'com', 'como', 'qual', 'quais', 'quando', 'onde', 'se', 'eu', 'meu', 'minha',
             'sobre', 'mais', 'ao', 'aos', 'ou', 'the', 'and', 'of', 'to'}

_paused = threading.Event()


def pause():
    """Modo de jogo: nenhuma chamada ao Ollama até resume()."""
    _paused.set()


def resume():
    _paused.clear()


def paused():
    return _paused.is_set()


def chunks(text, title, size=1200):
    """Fatias que não atravessam títulos ##: cada uma leva "Nota > Seção" no começo."""
    text = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S)
    out = []
    for section in re.split(r'\n(?=#{1,3} )', '\n' + text):
        heading = re.match(r'#{1,3} (.+)', section)
        label = f'{title} > {heading[1].strip()}' if heading and heading[1].strip() != title else title
        current = ''
        for part in section.split('\n\n'):
            if len(current) + len(part) > size and current.strip():
                out.append((label, current))
                current = ''
            current += part + '\n\n'
        if current.strip():
            out.append((label, current))
    return [f'{label}\n{c.strip()[:size * 2]}' for label, c in out] or [title]


def _tokens(text):
    folded = ''.join(c for c in unicodedata.normalize('NFD', text.casefold()) if not unicodedata.combining(c))
    return [w for w in re.findall(r'[^\W_]{2,}', folded) if w not in STOPWORDS]


def bm25(query_tokens, docs_tokens, k1=1.5, b=0.75):
    """Nota BM25 de cada fatia: palavra rara pesa mais, repetir a palavra tem teto."""
    n = len(docs_tokens) or 1
    avg = sum(map(len, docs_tokens)) / n or 1
    terms = set(query_tokens)
    df = dict.fromkeys(terms, 0)
    for doc in docs_tokens:
        for t in terms & set(doc):
            df[t] += 1
    idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in terms}
    out = []
    for doc in docs_tokens:
        tf = {}
        for w in doc:
            if w in terms:
                tf[w] = tf.get(w, 0) + 1
        out.append(sum(idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * len(doc) / avg)) for t, f in tf.items()))
    return out


def ollama_embed(base_url, texts, timeout=120):
    body = json.dumps({'model': MODEL, 'input': texts, 'keep_alive': '15m'}).encode()
    req = urllib.request.Request(base_url.rstrip('/') + '/api/embed', body, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)['embeddings']


def _norm(vec):
    total = sum(v * v for v in vec) ** 0.5 or 1.0
    return array('f', (v / total for v in vec))


class SemanticIndex:
    def __init__(self, vault_root, db_path, base_url='http://127.0.0.1:11435', embed=None):
        self.vault_root = os.path.abspath(vault_root)
        self.db_path = db_path
        self._embed = embed or (lambda texts: ollama_embed(base_url, texts))
        self._lock = threading.Lock()
        self._matrix = None   # cache em memória: (paths, textos, numpy matrix, palavras de cada fatia)
        os.makedirs(os.path.dirname(db_path) or '.', exist_ok=True)
        with self._db() as db:
            db.execute('create table if not exists notes(path text primary key, stamp text)')
            db.execute('create table if not exists chunks(path text, text text, vec blob)')
            db.execute('create index if not exists chunks_path on chunks(path)')
            db.execute('create table if not exists meta(key text primary key, value text)')
            row = db.execute("select value from meta where key='chunk_version'").fetchone()
            if not row or row[0] != CHUNK_VERSION:
                db.execute('delete from notes')   # sem carimbo, refresh() refaz cada nota
                db.execute("insert or replace into meta values('chunk_version', ?)", (CHUNK_VERSION,))

    def _db(self):
        return sqlite3.connect(self.db_path, timeout=30)

    def _files(self):
        for dirpath, dirnames, filenames in os.walk(self.vault_root, followlinks=False):
            dirnames[:] = [d for d in dirnames if d.casefold() not in SKIP_DIRS
                           and not d.startswith('pytest-temp')
                           and not os.path.islink(os.path.join(dirpath, d))
                           and not getattr(os.path, 'isjunction', lambda _: False)(os.path.join(dirpath, d))]
            for name in filenames:
                if name.lower().endswith('.md'):
                    full = os.path.join(dirpath, name)
                    yield os.path.relpath(full, self.vault_root).replace('\\', '/'), full

    def warm(self):
        """Mantém o modelo de vetor carregado (a 1a carga do HD passava do prazo de 30 s da busca). Nada no modo de jogo."""
        if not paused():
            self._embed(['.'])

    def refresh(self, cancel_check=None):
        """Indexa só o que mudou. Devolve quantas notas foram (re)lidas."""
        if paused():
            return 0
        with self._lock, self._db() as db:
            known = dict(db.execute('select path, stamp from notes'))
            seen, changed = set(), 0
            for rel, full in self._files():
                if paused():
                    break   # entrou no modo de jogo no meio: para e retoma depois
                if cancel_check:
                    cancel_check()
                try:
                    info = os.stat(full)
                except OSError:
                    continue
                if info.st_size > MAX_NOTE_BYTES:
                    continue
                seen.add(rel)
                stamp = f'{info.st_mtime_ns}:{info.st_size}'
                if known.get(rel) == stamp:
                    continue
                with open(full, encoding='utf-8', errors='ignore') as f:
                    parts = chunks(f.read(), os.path.splitext(os.path.basename(rel))[0])
                vectors = []
                for i in range(0, len(parts), 32):
                    vectors += self._embed(parts[i:i + 32])
                db.execute('delete from chunks where path=?', (rel,))
                db.executemany('insert into chunks values(?,?,?)',
                               [(rel, t, _norm(v).tobytes()) for t, v in zip(parts, vectors)])
                db.execute('insert or replace into notes values(?,?)', (rel, stamp))
                db.commit()
                changed += 1
            if not paused():
                for gone in set(known) - seen:
                    db.execute('delete from chunks where path=?', (gone,))
                    db.execute('delete from notes where path=?', (gone,))
                db.commit()
            if changed or set(known) - seen:
                self._matrix = None
            return changed

    def _load(self):
        if self._matrix is None:
            import numpy as np
            with self._db() as db:
                rows = db.execute('select path, text, vec from chunks').fetchall()
            mat = np.frombuffer(b''.join(r[2] for r in rows), dtype=np.float32).reshape(len(rows), -1) if rows else None
            self._matrix = ([r[0] for r in rows], [r[1] for r in rows], mat, [_tokens(r[1]) for r in rows])
        return self._matrix

    def query(self, text, limit=10):
        """[(caminho relativo, nota de sentido 0-1, trecho)] por nota, melhor primeiro. Pausado ou sem índice: [].

        Busca híbrida: ordem por sentido (vetor) e por palavra (BM25) juntas por RRF.
        Fatia com sentido abaixo de MIN_SCORE só entra se tiver todas as palavras da pergunta
        (códigos e nomes raros, ex. DEC-012): com só metade, "preço" e "hoje" puxavam lixo.
        """
        if paused() or not text.strip():
            return []
        import numpy as np
        paths, texts, mat, words = self._load()
        if mat is None:
            return []
        q = np.asarray(_norm(self._embed([QUERY_PREFIX + text])[0]), dtype=np.float32)
        scores = mat @ q
        by_vector = [int(i) for i in np.argsort(-scores)[:50] if scores[i] >= MIN_SCORE]
        terms = set(_tokens(text))
        lexical = bm25(list(terms), words) if terms else [0.0] * len(words)
        by_word = [i for i in sorted(range(len(words)), key=lambda i: -lexical[i])[:50]
                   if lexical[i] > 0 and terms <= set(words[i])]
        fused = {}
        for ranking in (by_vector, by_word):
            for pos, i in enumerate(ranking):
                fused[i] = fused.get(i, 0.0) + 1 / (60 + pos)
        best = {}
        for i in sorted(fused, key=lambda i: -fused[i]):
            if paths[i] not in best:
                best[paths[i]] = (float(scores[i]), texts[i])
                if len(best) >= limit:
                    break
        return [(p, s, t) for p, (s, t) in best.items()]


def unload_all(base_urls=('http://127.0.0.1:11435', 'http://127.0.0.1:11434'), timeout=5):
    """Tira da placa todos os modelos carregados nos Ollama do PC (Therion e o do Obsidian).

    Devolve os nomes descarregados. Servidor fora do ar é ignorado.
    """
    done = []
    for base in base_urls:
        try:
            with urllib.request.urlopen(base + '/api/ps', timeout=timeout) as resp:
                loaded = [m['name'] for m in json.load(resp).get('models', [])]
        except Exception:
            continue
        for name in loaded:
            body = json.dumps({'model': name, 'keep_alive': 0}).encode()
            req = urllib.request.Request(base + '/api/generate', body, {'Content-Type': 'application/json'})
            try:
                urllib.request.urlopen(req, timeout=timeout).read()
                done.append(name)
            except Exception:
                pass
    return done
