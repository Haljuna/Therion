"""Pontuação para a cópia falada; palavras, números e horários permanecem iguais."""
import re


_LITERAL = re.compile(
    r'```[\s\S]*?```|`[^`\n]*`|'
    r'"[A-Za-z]:\\[^"\n]*"|“[A-Za-z]:\\[^”\n]*”|'
    r'(?:[A-Za-z]:\\|\\\\)[^\s]+|(?:https?://|www\.)[^\s]+')


def _phrase(text):
    text = text.replace('…', '...')
    text = re.sub(r'(?m)^[ \t]*(?:[-*•][ \t]+|#{1,6}[ \t]+)', '', text)
    text = re.sub(r'(?<!\w)\*\*(\S(?:[^\n]*?\S)?)\*\*(?!\w)', r'\1', text)
    text = re.sub(r'(?<![\w*])\*(\S(?:[^*\n]*?\S)?)\*(?![\w*])', r'\1', text)   # *itálico*
    text = re.sub(r'[ \t]+[—–][ \t]+', ', ', text)
    # Quebras de linha sem pontuação precisam de uma pausa, não de palavras coladas.
    text = re.sub(r'([^\s.!?;:])[ \t]*\r?\n+[ \t]*(?=\S)', r'\1. ', text)
    text = re.sub(r'(?<=[.!?;:])[ \t]*\r?\n+[ \t]*', ' ', text)
    return text


def phrase_for_speech(text):
    """Protege literais técnicos; nunca interpreta nem executa seu conteúdo."""
    # 12/12 ao vivo: a voz lia "Fonte: … (versão: <hash>)" e o ID da playlist. Ficam só na tela.
    text = re.sub(r'(?im)^[ \t>]*\*{0,2}fontes?\*{0,2}:.*$', '', text)
    text = re.sub(r'\s*\((?:nota|note):\d+\)|\s*\[note:\d+\]', '', text)
    # 13/12 17h25: lia "note:16" solto (ou em negrito), o caminho das notas e "offset=3000".
    text = re.sub(r'(?:[ \t]+(?:de|da|do|em|na))?[ \t]*\*{0,2}\bnote:\d+\b\*{0,2}:?', '', text)
    text = re.sub(r'\s*\(?\boffset=\d+\)?', '', text)
    text = re.sub(r'[ \t]*[^.!?\n]*\boffset\b[^.!?\n]*[.!?]?', '', text)   # 13/12 18h48: frase inteira sobre o offset
    # Sem vírgula nem ponto e vírgula: numa lista "a/b.md, c/d.md" cada nota vira o seu nome.
    text = re.sub(r'(?<![\w\\:])\d{2} - [^\n/\\,;]+/(?:[^\n/\\,;]+/)*([^\n/\\,;]+?)\.md\b', r'\1', text)
    text = re.sub(r'\s*\bID:\s*[A-Za-z0-9]{16,}\.?|\b[0-9a-f]{32,}\b', '', text)
    parts=[];start=0
    for match in _LITERAL.finditer(text):
        parts.append(_phrase(text[start:match.start()]))
        parts.append(match.group());start=match.end()
    parts.append(_phrase(text[start:]))
    return ''.join(parts)
