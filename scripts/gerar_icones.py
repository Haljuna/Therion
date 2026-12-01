"""Gera os ícones do Therion (tema HUD) a partir do símbolo: hexágono, esfera e órbitas.

16 a 48 px usam a versão simplificada (esfera lisa, hexágono grosso; em 16 px, uma órbita só);
64 px para cima e o PNG grande usam o símbolo completo, parado.
Uso: .venv/Scripts/python.exe scripts/gerar_icones.py
"""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

from therion.interface.hud_logo import paint_logo

SMALL, LARGE = (16, 24, 32, 48), (64, 128, 256)
ASSETS = ROOT / 'therion' / 'assets'


def render(size, simple):
    image = QImage(size, size, QImage.Format_ARGB32); image.fill(Qt.transparent)
    painter = QPainter(image); paint_logo(painter, QRectF(0, 0, size, size), 0., simple=simple); painter.end()
    buffer = QBuffer(); buffer.open(QIODevice.WriteOnly); image.save(buffer, 'PNG')
    return Image.open(io.BytesIO(bytes(buffer.data()))).convert('RGBA')


def main():
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    frames = [render(n, True) for n in SMALL] + [render(n, False) for n in LARGE]
    frames[-1].save(ASSETS / 'therion-orb.ico', format='ICO', sizes=[f.size for f in frames], append_images=frames[:-1])
    render(1024, False).save(ASSETS / 'therion-icon.png')
    for n in SMALL:   # prévias para conferir em fundo claro e escuro
        render(n, True).save(ROOT / 'tmp' / f'icone-{n}.png')
    print('ok', ASSETS / 'therion-orb.ico')
    del app


if __name__ == '__main__':
    main()
