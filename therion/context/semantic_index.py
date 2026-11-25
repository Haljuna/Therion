"""Busca por sentido no Segundo Cérebro (vetores do Ollama + SQLite).

O índice só guarda fatias das notas e os vetores delas. Quem decide o que pode
ser mostrado continua sendo o SecondBrainReader (raízes e escopo da tarefa).
No modo de jogo o índice fica pausado: não carrega modelo nenhum na placa.
"""

import json
import os
import re
import sqlite3
import threading
import urllib.request
from array import array

MODEL = 'qwen3-embedding:0.6b'
QUERY_PREFIX = 'Instruct: Dada uma pergunta, encontre a nota que responde\nQuery: '
# Mesmas pastas que a busca por palavra ignora (second_brain.search_notes).
SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache',
             '.ruff_cache', 'tmp', '.obsidian', '.trash', '.opencode', '.agents', '.claude'}
MAX_NOTE_BYTES = 2_000_000

_paused = threading.Event()


def pause():
    """Modo de jogo: nenhuma chamada ao Ollama até resume()."""
    _paused.set()


def resume():
    _paused.clear()


def paused():
    return _paused.is_set()


def chunks(text, title, size=1200):
    text = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S)
    out, current = [], ''
    for part in re.split(r'\n(?=#{1,3} )|\n\n', text):
        if len(current) + len(part) > size and current:
            out.append(current)
            current = ''
        current += part + '\n'
    if current.strip():
        out.append(current)
    return [f'{title}\n{c[:size * 2]}' for c in out] or [title]


def ollama_embed(base_url, texts, timeout=120):
    body = json.dumps({'model': MODEL, 'input': texts, 'keep_alive': '2m'}).encode()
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
        self._matrix = None   # cache em memória: (paths, textos, numpy matrix)
        os.makedirs(os.path.dirname(db_path) or '.', exist_ok=True)
        with self._db() as db:
            db.execute('create table if not exists notes(path text primary key, stamp text)')
            db.execute('create table if not exists chunks(path text, text text, vec blob)')
            db.execute('create index if not exists chunks_path on chunks(path)')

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
            self._matrix = ([r[0] for r in rows], [r[1] for r in rows], mat)
        return self._matrix

    def query(self, text, limit=10):
        """[(caminho relativo, nota 0-1, trecho)] por nota, melhor primeiro. Pausado ou sem índice: []."""
        if paused() or not text.strip():
            return []
        import numpy as np
        paths, texts, mat = self._load()
        if mat is None:
            return []
        q = np.asarray(_norm(self._embed([QUERY_PREFIX + text])[0]), dtype=np.float32)
        scores = mat @ q
        best = {}
        for i in np.argsort(-scores):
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
