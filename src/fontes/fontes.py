#!/usr/bin/env python3
"""Fontes: o Catálogo de Fontes do macOS (Ventura a Tahoe), com o visual do Pomar.

- Barra lateral: Todas as Fontes, Minhas Fontes (instaladas por você), Fontes do Sistema, Idiomas (Português,
  Inglês, Japonês...) e as suas Coleções (criar, renomear, arrastar famílias para dentro).
- Grade de amostras grandes ("Aa" na própria fonte) com o tamanho no controle deslizante, ou Lista (⌘1/⌘2).
  As amostras são desenhadas só quando aparecem (leve na HD 3000).
- Clique duplo: a família, com os estilos e as vistas Amostra, Repertório (todos os caracteres; Copiar),
  Personalizado (o seu texto) e Informações (designer, versão, arquivo, licença, idiomas, glifos).
- Instalar: arrastar .ttf/.otf/.ttc/.woff/.woff2 para a janela, Arquivo ▸ Adicionar Fontes… (⌘O) ou clique duplo
  no arquivo (abre a prévia com "Instalar"). Vai para ~/.local/share/fonts, com validação e aviso de duplicadas.
- Remover (só as suas, para a Lixeira) e Desativar/Ativar uma família (fontconfig), como no Mac.
- Claro/escuro como o sistema; ⌘F busca, ⌘+/⌘− tamanho, ⌘I informações.
"""
import json
import os
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/fontes', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.append(_p)
import catalogo as C   # noqa: E402
try:
    import macmenu
except ImportError:
    macmenu = None
try:
    import marca
except ImportError:
    marca = None
try:
    import som                        # comum/som.py: sons do sistema (Ajustes ▸ Som)
except ImportError:
    som = None

from PyQt5.QtCore import (QAbstractListModel, QFileSystemWatcher, QMimeData, QModelIndex, QPointF, QRectF,  # noqa
                          QSize, QTimer, QUrl, Qt, pyqtSignal)
from PyQt5.QtGui import (QColor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QIcon, QKeySequence,  # noqa
                         QPainter, QPainterPath, QPalette, QPen, QPixmap, QPolygonF)
from PyQt5.QtNetwork import QLocalServer, QLocalSocket   # noqa: E402
from PyQt5.QtWidgets import (QAbstractItemView, QAction, QApplication, QFileDialog, QFrame, QGridLayout,  # noqa
                             QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem,
                             QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider,
                             QSplitter, QStackedWidget, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget)

__version__ = '1.0.0'
APP_ID = 'macbook-fontes'
AZUL = QColor('#0A84FF')
MIME_FAM = 'application/x-pomar-familias'
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
PANGRAMA = 'À noite, vovô Kowalsky vê o ímã cair no pé do pinguim queixoso e vovó põe açúcar no chá de tâmaras ' \
           'do jabuti feliz.'
ALFABETO = ['ABCDEFGHIJKLM', 'NOPQRSTUVWXYZ', 'abcdefghijklm', 'nopqrstuvwxyz', '1234567890', 'áàâãçéêíóôõú !?&@']
# Amostra curta para fontes sem latim, pelo primeiro idioma que a fonte cobre
AMOSTRA_IDIOMA = {'el': 'Αα', 'ru': 'Бб', 'he': 'אב', 'ar': 'اب', 'hi': 'अआ', 'th': 'กข', 'zh': '永字', 'ja': 'あア',
                  'ko': '가나'}
TEXTO_IDIOMA = {'el': 'Ξεσκεπάζω την ψυχοφθόρα βδελυγμία', 'ru': 'Съешь же ещё этих мягких французских булок',
                'he': 'דג סקרן שט בים מאוכזב', 'ar': 'نص حكيم له سر قاطع وذو شأن عظيم', 'hi': 'ऋषियों को सताने वाले',
                'th': 'เป็นมนุษย์สุดประเสริฐเลิศคุณค่า', 'zh': '天地玄黄 宇宙洪荒 日月盈昃', 'ja': 'いろはにほへと ちりぬるを',
                'ko': '다람쥐 헌 쳇바퀴에 타고파'}
# Famílias que a interface usa: não deixamos desativar (o Mac também protege as fontes do sistema)
ESSENCIAIS = {'DejaVu Sans', 'DejaVu Sans Mono', 'DejaVu Serif', 'Noto Sans', 'Noto Sans Mono', 'Noto Color Emoji',
              'Liberation Sans', 'Inter', 'Cantarell', 'Ubuntu', 'Ubuntu Mono', 'Hack'}
VISTAS = ['Amostra', 'Repertório', 'Personalizado', 'Informações']


def nome_app():
    return marca.nome('fontes', 'Fontes') if marca else 'Fontes'


def nome_finder():
    return marca.nome('finder', 'Arquivos') if marca else 'Arquivos'


def texto_mostrar_no_finder():
    """'Mostrar nos Arquivos' (Pomar) / 'Mostrar no Finder' (Apple), com a contração da marca."""
    if marca:
        try:
            return marca.texto('Mostrar {no:finder}')
        except Exception:
            pass
    return 'Mostrar nos Arquivos'


# ---------------------------------------------------------------- aparência

def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


def cores():
    if tema_escuro():
        c = dict(fundo='#1e1e1e', lateral='#2a292c', barra='#2c2c2e', texto='#f2f2f4', sub='#98989d',
                 fraco='#636366', linha='#3a3a3c', cartao='#2c2c2e', cartao_borda='#3a3a3c', campo='#3a393c',
                 sel_lat='#48484b', amostra='#f2f2f4', celula='#262628', celula_sel='#0a5fc2')
    else:
        c = dict(fundo='#ffffff', lateral='#ebe9ec', barra='#f6f5f7', texto='#1d1d1f', sub='#86868b',
                 fraco='#c7c7cc', linha='#e3e3e6', cartao='#f5f5f7', cartao_borda='#e8e8ec', campo='#e3e2e5',
                 sel_lat='#d8d6da', amostra='#1d1d1f', celula='#ffffff', celula_sel='#d6e8ff')
    return {k: QColor(v) for k, v in c.items()}


def css(c):
    return f'rgba({c.red()},{c.green()},{c.blue()},{c.alphaF():.3f})'


def paleta():
    c = cores()
    p = QPalette()
    for papel, k in ((QPalette.Window, 'fundo'), (QPalette.Base, 'fundo'), (QPalette.AlternateBase, 'cartao'),
                     (QPalette.Button, 'campo'), (QPalette.ToolTipBase, 'barra')):
        p.setColor(papel, c[k])
    for papel in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText, QPalette.ToolTipText):
        p.setColor(papel, c['texto'])
    p.setColor(QPalette.PlaceholderText, c['sub'])
    p.setColor(QPalette.Highlight, AZUL)
    p.setColor(QPalette.HighlightedText, QColor('white'))
    p.setColor(QPalette.Link, AZUL)
    return p


def fonte_ui(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(px)
    f.setWeight(peso)
    return f


def glifo(p, nome, r, cor, larg=1.5):
    """Símbolos próprios, no traço dos SF Symbols."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    cor = QColor(cor)
    k = r.width() / 18
    p.setPen(QPen(cor, larg * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    P = lambda a, b: QPointF(x + a * w, y + b * h)       # noqa: E731
    R = lambda a, b, c, d: QRectF(x + a * w, y + b * h, c * w, d * h)   # noqa: E731
    if nome == 'lateral':
        p.drawRoundedRect(R(0.08, 0.2, 0.84, 0.62), 0.12 * w, 0.12 * w)
        p.drawLine(P(0.38, 0.2), P(0.38, 0.82))
    elif nome == 'grade':
        for a in (0.14, 0.54):
            for b in (0.14, 0.54):
                p.drawRoundedRect(R(a, b, 0.32, 0.32), 0.07 * w, 0.07 * w)
    elif nome == 'lista':
        for yy in (0.28, 0.5, 0.72):
            p.drawLine(P(0.34, yy), P(0.88, yy))
            p.drawPoint(P(0.15, yy))
    elif nome == 'info':
        p.drawEllipse(R(0.1, 0.1, 0.8, 0.8))
        p.drawLine(P(0.5, 0.45), P(0.5, 0.7))
        p.setPen(QPen(cor, larg * k * 1.6, Qt.SolidLine, Qt.RoundCap))
        p.drawPoint(P(0.5, 0.31))
    elif nome == 'voltar':
        p.drawPolyline(QPolygonF([P(0.62, 0.18), P(0.34, 0.5), P(0.62, 0.82)]))
    elif nome == 'mais':
        p.drawLine(P(0.5, 0.18), P(0.5, 0.82))
        p.drawLine(P(0.18, 0.5), P(0.82, 0.5))
    elif nome == 'lupa':
        p.drawEllipse(R(0.14, 0.14, 0.52, 0.52))
        p.drawLine(P(0.58, 0.58), P(0.86, 0.86))
    elif nome == 'todas':        # "textformat": A com traço
        f = QFont()
        f.setPixelSize(int(h * 0.78))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(cor)
        p.drawText(r, Qt.AlignCenter, 'A')
    elif nome == 'usuario':
        p.drawEllipse(R(0.33, 0.1, 0.34, 0.34))
        c = QPainterPath(P(0.14, 0.88))
        c.cubicTo(P(0.16, 0.56), P(0.84, 0.56), P(0.86, 0.88))
        p.drawPath(c)
    elif nome == 'sistema':      # computador
        p.drawRoundedRect(R(0.1, 0.16, 0.8, 0.52), 0.08 * w, 0.08 * w)
        p.drawLine(P(0.5, 0.68), P(0.5, 0.82))
        p.drawLine(P(0.3, 0.84), P(0.7, 0.84))
    elif nome == 'globo':
        p.drawEllipse(R(0.1, 0.1, 0.8, 0.8))
        p.drawEllipse(R(0.32, 0.1, 0.36, 0.8))
        p.drawLine(P(0.1, 0.5), P(0.9, 0.5))
        p.drawLine(P(0.18, 0.3), P(0.82, 0.3))
        p.drawLine(P(0.18, 0.7), P(0.82, 0.7))
    elif nome == 'colecao':      # rectangle.stack
        p.drawRoundedRect(R(0.12, 0.34, 0.76, 0.52), 0.08 * w, 0.08 * w)
        p.drawLine(P(0.2, 0.22), P(0.8, 0.22))
        p.drawLine(P(0.28, 0.1), P(0.72, 0.1))
    elif nome == 'seta':         # chevron para baixo
        p.drawPolyline(QPolygonF([P(0.25, 0.38), P(0.5, 0.64), P(0.75, 0.38)]))
    elif nome == 'seta_dir':
        p.drawPolyline(QPolygonF([P(0.38, 0.25), P(0.64, 0.5), P(0.38, 0.75)]))
    elif nome == 'copiar':
        p.drawRoundedRect(R(0.3, 0.3, 0.56, 0.58), 0.08 * w, 0.08 * w)
        p.drawPolyline(QPolygonF([P(0.18, 0.66), P(0.14, 0.66), P(0.14, 0.12), P(0.66, 0.12), P(0.66, 0.2)]))
    elif nome == 'Aa':
        f = QFont()
        f.setPixelSize(int(h * 0.62))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(cor)
        p.drawText(r, Qt.AlignCenter, 'Aa')
    p.restore()


def simbolo(nome, cor, tam=18):
    dpr = 2
    px = QPixmap(tam * dpr, tam * dpr)
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    glifo(p, nome, QRectF(0, 0, tam, tam), cor)
    p.end()
    return QIcon(px)


# ---------------------------------------------------------------- fontes no Qt (registro preguiçoso)

_REG = {}


def familia_qt(r):
    """Família que o Qt conhece para o rosto r; registra o arquivo na primeira vez (só quando vai desenhar)."""
    arq = r['arquivo']
    if arq not in _REG:
        dados = C.sfnt_de(arq) if arq.lower().endswith(('.woff', '.woff2')) else None
        i = QFontDatabase.addApplicationFontFromData(dados) if dados else QFontDatabase.addApplicationFont(arq)
        _REG[arq] = QFontDatabase.applicationFontFamilies(i) if i >= 0 else []
    fams = _REG[arq]
    for n in (r.get('familia'), r.get('familia1'), r.get('familia16')):
        if n and n in fams:
            return n
    if fams:
        return fams[min(r.get('indice', 0), len(fams) - 1)] if len(set(fams)) > 1 else fams[0]
    return r.get('familia1') or r.get('familia')


def peso_qt(w):
    """Peso OpenType (100–900) → peso do Qt 5 (0–99)."""
    tabela = [(100, QFont.Thin), (200, QFont.ExtraLight), (300, QFont.Light), (400, QFont.Normal),
              (500, QFont.Medium), (600, QFont.DemiBold), (700, QFont.Bold), (800, QFont.ExtraBold),
              (900, QFont.Black)]
    return min(tabela, key=lambda t: abs(t[0] - (w or 400)))[1]


_FONTES = {}


def fonte_rosto(r, px):
    chave = (r['arquivo'], r.get('indice', 0), px)
    f = _FONTES.get(chave)
    if f is None:
        fam = familia_qt(r)
        db = QFontDatabase()
        estilo = r.get('estilo1') or r.get('estilo')
        if fam in db.families() and estilo in db.styles(fam):
            f = db.font(fam, estilo, 12)
        elif fam in db.families() and r.get('estilo') in db.styles(fam):
            f = db.font(fam, r['estilo'], 12)
        else:
            f = QFont(fam)
            f.setWeight(peso_qt(r.get('peso', 400)))
            f.setItalic(bool(r.get('italico')))
        f.setPixelSize(px)
        f.setHintingPreference(QFont.PreferNoHinting)
        if len(_FONTES) > 3000:
            _FONTES.clear()
        _FONTES[chave] = f
    return f


def amostra_curta(fam):
    r = fam['regular']
    if r.get('amostra') and len(r['amostra']) <= 4:
        return r['amostra']
    ids = fam.get('idiomas') or []
    if 'en' in ids or 'pt' in ids or not ids:
        return 'Aa'
    return AMOSTRA_IDIOMA.get(ids[0], 'Aa')


def texto_longo(fam):
    ids = fam.get('idiomas') or []
    if ids and 'pt' not in ids and 'en' not in ids:
        return TEXTO_IDIOMA.get(ids[0], PANGRAMA)
    return fam['regular'].get('amostra') or PANGRAMA


def plural(n, um, varios):
    return f'{n} {um if n == 1 else varios}'


# ---------------------------------------------------------------- perguntas (os testes trocam `perguntar`)

def perguntar(pai, titulo, texto, info='', botoes=(('ok', 'OK'),), padrao=None, aviso=False):
    """Alerta no estilo do Mac. botoes: [(chave, rótulo)]; o último é o principal. Devolve a chave escolhida."""
    m = QMessageBox(pai)
    m.setWindowTitle(titulo)
    m.setText(texto)
    if info:
        m.setInformativeText(info)
    m.setIcon(QMessageBox.Warning if aviso else QMessageBox.NoIcon)
    if not aviso:
        m.setIconPixmap(simbolo('Aa', cores()['texto'], 48).pixmap(48, 48))
    mapa = {}
    for chave, rot in botoes:
        papel = QMessageBox.RejectRole if chave in ('cancelar', 'pular') else QMessageBox.AcceptRole
        b = m.addButton(rot, papel)
        mapa[b] = chave
        if chave == padrao:
            m.setDefaultButton(b)
    m.exec_()
    return mapa.get(m.clickedButton(), 'cancelar')


def validar(caminho):
    """Valida pelo fontTools (no catalogo) e, sem ele, também pelo Qt (QFontDatabase.addApplicationFont)."""
    rostos, erro = C.validar(caminho)
    if erro:
        return rostos, erro
    try:
        import fontTools  # noqa: F401
    except ImportError:
        dados = C.sfnt_de(caminho) if caminho.lower().endswith(('.woff', '.woff2')) else None
        if caminho.lower().endswith('.woff2') and not dados:
            return rostos, None   # sem fontTools: o fc-scan já leu o arquivo
        i = QFontDatabase.addApplicationFontFromData(dados) if dados else QFontDatabase.addApplicationFont(caminho)
        if i < 0:
            return [], 'o sistema não conseguiu carregar a fonte'
        if caminho not in _REG:
            _REG[caminho] = QFontDatabase.applicationFontFamilies(i)
    return rostos, None


def instalar_arquivos(pai, caminhos, cat=None):
    """Validação, aviso de duplicadas, cópia e fc-cache. Devolve a lista de arquivos instalados."""
    cat = cat or C.Catalogo().carregar()
    ruins, prontos = [], []
    for c in caminhos:
        rostos, erro = validar(c)
        if erro:
            ruins.append((c, erro))
        else:
            prontos.append((c, rostos))
    if ruins:
        perguntar(pai, nome_app(), plural(len(ruins), 'arquivo não pôde ser instalado',
                                          'arquivos não puderam ser instalados') + '.',
                  '\n'.join(f'{os.path.basename(c)}: {e}' for c, e in ruins), aviso=True)
    feitos = []
    for c, rostos in prontos:
        substituir = []
        dups = cat.duplicadas(rostos)
        if dups:
            novo, velho = dups[0]
            onde = 'em Minhas Fontes' if velho.get('usuario') else 'nas Fontes do Sistema'
            botoes = [('pular', 'Pular')]
            if velho.get('usuario'):
                botoes.append(('substituir', 'Substituir'))
            botoes.append(('instalar', 'Instalar Mesmo Assim'))
            nome = novo.get('nome_completo') or f"{novo['familia']} {novo['estilo']}"
            r = perguntar(pai, nome_app(), f'“{nome}” já está instalada.',
                          f'Há uma cópia {onde}. Duas cópias da mesma fonte podem fazer os apps usarem a errada.',
                          botoes, padrao='pular', aviso=True)
            if r in ('pular', 'cancelar'):
                continue
            if r == 'substituir':
                substituir = sorted({v['arquivo'] for _, v in dups if v.get('usuario')})
        try:
            feitos.append(C.instalar_arquivo(c, substituir))
        except OSError as e:
            perguntar(pai, nome_app(), f'Não foi possível instalar “{os.path.basename(c)}”.', str(e), aviso=True)
    if feitos:
        C.atualizar_cache_fontes()
        if som is not None:
            som.tocar('complete')
    return feitos


# ---------------------------------------------------------------- widgets

class Segmentos(QWidget):
    """Controle segmentado do macOS, com texto ou símbolos."""
    mudou = pyqtSignal(int)

    def __init__(self, opcoes, icones=False, dicas=()):
        super().__init__()
        self.opcoes, self.icones, self.atual = opcoes, icones, 0
        self.setFont(fonte_ui(12))
        fm = QFontMetrics(self.font())
        self.larg = [34 if icones else fm.horizontalAdvance(o) + 24 for o in opcoes]
        self.setFixedSize(sum(self.larg) + 4, 28)
        if dicas:
            self.setToolTip(' · '.join(dicas))

    def definir(self, i):
        self.atual = i
        self.update()

    def _rects(self):
        x = 2
        for w in self.larg:
            yield QRectF(x, 2, w, self.height() - 4)
            x += w

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = cores()
        escuro = tema_escuro()
        cam = QPainterPath()
        cam.addRoundedRect(QRectF(self.rect()), 8, 8)
        p.fillPath(cam, c['campo'])
        for i, (r, o) in enumerate(zip(self._rects(), self.opcoes)):
            if i == self.atual:
                cam = QPainterPath()
                cam.addRoundedRect(r, 6, 6)
                p.fillPath(cam, QColor(99, 99, 104) if escuro else QColor(255, 255, 255))
                if not escuro:
                    p.setPen(QColor(0, 0, 0, 28))
                    p.drawPath(cam)
            if self.icones:
                glifo(p, o, QRectF(r.center().x() - 8, r.center().y() - 8, 16, 16), c['texto'])
            else:
                p.setPen(c['texto'])
                p.setFont(fonte_ui(12, QFont.DemiBold if i == self.atual else QFont.Normal))
                p.drawText(r, Qt.AlignCenter, o)

    def mousePressEvent(self, e):
        for i, r in enumerate(self._rects()):
            if r.contains(QPointF(e.pos())) and i != self.atual:
                self.atual = i
                self.update()
                self.mudou.emit(i)
                return


class Botao(QToolButton):
    def __init__(self, nome, dica, f=None, tam=18):
        super().__init__()
        self.nome, self.tam = nome, tam
        self.setToolTip(dica)
        self.setAutoRaise(True)
        self.setIconSize(QSize(tam, tam))
        self.setFixedSize(32, 28)
        if f:
            self.clicked.connect(f)
        self.pintar()

    def pintar(self):
        self.setIcon(simbolo(self.nome, cores()['sub'], self.tam))


class Deslizante(QWidget):
    """Controle de tamanho: A pequeno ─●─ A grande."""
    mudou = pyqtSignal(int)

    def __init__(self, minimo, maximo, valor, dica):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        self.a1, self.a2 = QLabel('A'), QLabel('A')
        self.a1.setFont(fonte_ui(10))
        self.a2.setFont(fonte_ui(16))
        self.s = QSlider(Qt.Horizontal)
        self.s.setRange(minimo, maximo)
        self.s.setValue(valor)
        self.s.setFixedWidth(96)
        self.s.setToolTip(dica)
        self.s.valueChanged.connect(self.mudou.emit)
        h.addWidget(self.a1)
        h.addWidget(self.s)
        h.addWidget(self.a2)

    def valor(self):
        return self.s.value()

    def definir(self, v):
        self.s.setValue(v)

    def passo(self, d):
        self.s.setValue(self.s.value() + d * max(1, (self.s.maximum() - self.s.minimum()) // 10))

    def pintar(self, c):
        self.a1.setStyleSheet(f'color: {css(c["sub"])};')
        self.a2.setStyleSheet(f'color: {css(c["sub"])};')
        self.s.setStyleSheet(f"""
            QSlider::groove:horizontal {{ height: 4px; background: {css(c['campo'])}; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: {css(AZUL)}; border-radius: 2px; }}
            QSlider::handle:horizontal {{ background: white; border: 1px solid rgba(0,0,0,0.18);
                width: 14px; height: 14px; margin: -6px 0; border-radius: 7px; }}""")


# ---------------------------------------------------------------- barra lateral

class Lateral(QListWidget):
    """Itens: dict com tipo (todas/usuario/sistema/idioma/colecao/titulo), chave e nome."""
    soltou_familias = pyqtSignal(str, list)     # coleção ('' = nova), famílias
    soltou_arquivos = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setItemDelegate(DelegadoLateral(self))
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)

    def _alvo(self, pos):
        it = self.itemAt(pos)
        d = it.data(Qt.UserRole) if it else None
        if d and d['tipo'] == 'colecao':
            return d['chave']
        if d and d['tipo'] == 'titulo' and d['chave'] == 'colecoes':
            return ''
        return None

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(MIME_FAM) or e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls() or self._alvo(e.pos()) is not None:
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        m = e.mimeData()
        if m.hasFormat(MIME_FAM):
            alvo = self._alvo(e.pos())
            if alvo is not None:
                self.soltou_familias.emit(alvo, json.loads(bytes(m.data(MIME_FAM)).decode()))
                e.acceptProposedAction()
                return
        if m.hasUrls():
            self.soltou_arquivos.emit([u.toLocalFile() for u in m.urls() if u.isLocalFile()])
            e.acceptProposedAction()


class DelegadoLateral(QStyledItemDelegate):
    def sizeHint(self, op, idx):
        d = idx.data(Qt.UserRole) or {}
        return QSize(160, 30 if d.get('tipo') == 'titulo' else 28)

    def paint(self, p, op, idx):
        d = idx.data(Qt.UserRole) or {}
        c = cores()
        r = QRectF(op.rect)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if d.get('tipo') == 'titulo':
            p.setPen(c['sub'])
            p.setFont(fonte_ui(11, QFont.DemiBold))
            p.drawText(r.adjusted(18, 8, -10, 0), Qt.AlignLeft | Qt.AlignVCenter, d['nome'])
            if d.get('chave') == 'idiomas':
                glifo(p, 'seta' if d.get('aberto') else 'seta_dir', QRectF(r.right() - 26, r.center().y() - 2, 11, 11),
                      c['sub'])
            p.restore()
            return
        sel = bool(op.state & 0x8000)   # QStyle.State_Selected
        if sel:
            cam = QPainterPath()
            cam.addRoundedRect(r.adjusted(10, 1, -10, -1), 6, 6)
            p.fillPath(cam, c['sel_lat'])
        icone = {'todas': 'todas', 'usuario': 'usuario', 'sistema': 'sistema', 'idioma': 'globo',
                 'colecao': 'colecao'}.get(d.get('tipo'), 'colecao')
        glifo(p, icone, QRectF(r.x() + 20, r.center().y() - 8, 16, 16), AZUL)
        p.setPen(c['texto'])
        p.setFont(fonte_ui(13))
        p.drawText(r.adjusted(44, 0, -12, 0), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(fonte_ui(13)).elidedText(d.get('nome', ''), Qt.ElideRight, int(r.width() - 56)))
        p.restore()


# ---------------------------------------------------------------- grade e lista de famílias

class ModeloFamilias(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.nomes = []
        self.cat = None

    def definir(self, cat, nomes):
        self.beginResetModel()
        self.cat, self.nomes = cat, list(nomes)
        self.endResetModel()

    def rowCount(self, pai=QModelIndex()):
        return 0 if pai.isValid() else len(self.nomes)

    def data(self, idx, papel=Qt.DisplayRole):
        if not idx.isValid():
            return None
        n = self.nomes[idx.row()]
        if papel in (Qt.DisplayRole, Qt.ToolTipRole):
            return n
        if papel == Qt.UserRole:
            return self.cat.familias.get(n)
        return None

    def flags(self, idx):
        return super().flags(idx) | Qt.ItemIsDragEnabled

    def mimeTypes(self):
        return [MIME_FAM]

    def mimeData(self, idxs):
        m = QMimeData()
        m.setData(MIME_FAM, json.dumps([self.nomes[i.row()] for i in idxs]).encode())
        m.setText('\n'.join(self.nomes[i.row()] for i in idxs))
        return m

    def supportedDragActions(self):
        return Qt.CopyAction


class DelegadoFamilias(QStyledItemDelegate):
    """Cartão da grade (amostra "Aa" grande na própria fonte, nome e estilos embaixo) ou linha da lista."""

    def __init__(self, janela):
        super().__init__()
        self.j = janela

    def sizeHint(self, op, idx):
        if self.j.vista_lista:
            return QSize(400, 52)
        return self.j.vista.tamanho_celula(self.j.tam_grade)

    def paint(self, p, op, idx):
        fam = idx.data(Qt.UserRole)
        if not fam:
            return
        c = cores()
        sel = bool(op.state & 0x8000)
        r = QRectF(op.rect)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        n = len(fam['rostos'])
        sub = 'Desativada' if fam['desativada'] else plural(n, 'estilo', 'estilos')
        cor_amostra = QColor(c['amostra'])
        if fam['desativada']:
            cor_amostra.setAlphaF(0.3)
        if self.j.vista_lista:
            if sel:
                cam = QPainterPath()
                cam.addRoundedRect(r.adjusted(8, 1, -8, -1), 6, 6)
                p.fillPath(cam, AZUL)
            elif idx.row() % 2:
                cam = QPainterPath()
                cam.addRoundedRect(r.adjusted(8, 1, -8, -1), 6, 6)
                p.fillPath(cam, c['cartao'])
            texto = QColor('white') if sel else c['texto']
            larg_nome = min(260, int(r.width() * 0.32))
            p.setPen(texto)
            p.setFont(fonte_ui(13, QFont.Medium))
            fm = QFontMetrics(fonte_ui(13, QFont.Medium))
            p.drawText(QRectF(r.x() + 22, r.y() + 8, larg_nome, 20), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(fam['nome'], Qt.ElideRight, larg_nome))
            p.setPen(QColor(255, 255, 255, 200) if sel else c['sub'])
            p.setFont(fonte_ui(11))
            info = sub + ('' if fam['desativada'] else ' · ' + fam['regular'].get('tipo', ''))
            p.drawText(QRectF(r.x() + 22, r.y() + 27, larg_nome, 16), Qt.AlignLeft | Qt.AlignVCenter, info)
            f = fonte_rosto(fam['regular'], 22)
            p.setFont(f)
            p.setPen(QColor('white') if sel else cor_amostra)
            area = QRectF(r.x() + 40 + larg_nome, r.y(), r.width() - larg_nome - 60, r.height())
            txt = fam['nome'] if amostra_curta(fam) == 'Aa' else texto_longo(fam)
            p.drawText(area, Qt.AlignLeft | Qt.AlignVCenter,
                       QFontMetrics(f).elidedText(txt, Qt.ElideRight, int(area.width())))
            p.restore()
            return
        t = self.j.tam_grade
        card = QRectF(r.x() + (r.width() - t) / 2, r.y() + 6, t, int(t * 0.78))
        cam = QPainterPath()
        cam.addRoundedRect(card, 12, 12)
        p.fillPath(cam, c['cartao'])
        p.setPen(QPen(AZUL, 3) if sel else QPen(c['cartao_borda'], 1))
        p.drawPath(cam if not sel else self._borda(card))
        amostra = amostra_curta(fam)
        f = fonte_rosto(fam['regular'], max(18, int(t * 0.36)))
        p.setFont(f)
        p.setPen(cor_amostra)
        p.drawText(card, Qt.AlignCenter, amostra)
        nr = QRectF(r.x() + 4, card.bottom() + 6, r.width() - 8, 18)
        p.setFont(fonte_ui(12, QFont.Medium))
        fm = QFontMetrics(fonte_ui(12, QFont.Medium))
        nome = fm.elidedText(fam['nome'], Qt.ElideMiddle, int(nr.width() - 12))
        if sel:
            w = fm.horizontalAdvance(nome) + 14
            pill = QPainterPath()
            pill.addRoundedRect(QRectF(nr.center().x() - w / 2, nr.y(), w, nr.height()), 5, 5)
            p.fillPath(pill, AZUL)
        p.setPen(QColor('white') if sel else c['texto'])
        p.drawText(nr, Qt.AlignCenter, nome)
        p.setPen(c['sub'])
        p.setFont(fonte_ui(11))
        p.drawText(QRectF(r.x(), nr.bottom() + 1, r.width(), 16), Qt.AlignHCenter | Qt.AlignTop, sub)
        p.restore()

    @staticmethod
    def _borda(card):
        cam = QPainterPath()
        cam.addRoundedRect(card.adjusted(-1.5, -1.5, 1.5, 1.5), 13, 13)
        return cam


class VistaFamilias(QListView):
    abrir = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.NoFrame)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setUniformItemSizes(True)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(False)
        self.doubleClicked.connect(lambda i: self.abrir.emit(i.data()))

    def modo_grade(self, grade):
        self.setViewMode(QListView.IconMode if grade else QListView.ListMode)
        self.setFlow(QListView.LeftToRight if grade else QListView.TopToBottom)
        self.setWrapping(grade)
        self.setSpacing(0)
        self.setMovement(QListView.Static)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setViewportMargins(12 if grade else 0, 8, 12 if grade else 0, 8)
        self.verticalScrollBar().setSingleStep(24)

    def tamanho_celula(self, t):
        """Células que enchem a largura (como a grade do Mac): o que sobra é dividido entre as colunas."""
        vw = self.viewport().width() - 1
        cols = max(1, vw // (t + 18))
        return QSize(max(t + 18, vw // cols), int(t * 0.78) + 54)

    def ajustar_grade(self, t):
        self.tam = t
        if self.viewMode() == QListView.IconMode:
            self.setGridSize(self.tamanho_celula(t))
        else:
            self.setGridSize(QSize())
        self.doItemsLayout()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.viewMode() == QListView.IconMode and e.size().width() != e.oldSize().width():
            self.setGridSize(self.tamanho_celula(getattr(self, 'tam', 150)))
            QTimer.singleShot(0, self.doItemsLayout)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.currentIndex().isValid():
            self.abrir.emit(self.currentIndex().data())
            return
        super().keyPressEvent(e)


# ---------------------------------------------------------------- detalhe: Amostra, Repertório, Personalizado, Info

class Amostra(QWidget):
    """O alfabeto no estilo escolhido, ou uma linha por estilo (Todos os Estilos)."""

    def __init__(self):
        super().__init__()
        self.fam, self.rosto, self.tam = None, None, 36
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())

    def definir(self, fam, rosto, tam):
        self.fam, self.rosto, self.tam = fam, rosto, tam
        self._ajustar()
        self.update()

    def _linhas(self):
        if not self.fam:
            return []
        if self.rosto is None:      # todos os estilos
            t = max(14, int(self.tam * 0.6))
            texto = texto_longo(self.fam)
            out = []
            for r in self.fam['rostos']:
                out.append(('rotulo', r['estilo'], None))
                out.append(('texto', texto, fonte_rosto(r, t)))
            return out
        f = fonte_rosto(self.rosto, self.tam)
        ids = self.fam.get('idiomas') or []
        if ids and 'pt' not in ids and 'en' not in ids:
            return [('texto', TEXTO_IDIOMA.get(ids[0], PANGRAMA), f)]
        return [('texto', l, f) for l in ALFABETO]

    def _ajustar(self):
        h = 40
        for tipo, txt, f in self._linhas():
            h += 26 if tipo == 'rotulo' else QFontMetrics(f).height() * (1 + txt.count('\n')) + 6
        self.setMinimumHeight(int(h))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        c = cores()
        y = 24
        m = 48
        for tipo, txt, f in self._linhas():
            if tipo == 'rotulo':
                p.setPen(c['sub'])
                p.setFont(fonte_ui(11, QFont.DemiBold))
                p.drawText(QRectF(m, y + 8, self.width() - 2 * m, 18), Qt.AlignLeft | Qt.AlignVCenter, txt.upper())
                y += 26
                continue
            fm = QFontMetrics(f)
            p.setFont(f)
            p.setPen(c['amostra'])
            p.drawText(QRectF(m, y, self.width() - 2 * m, fm.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(txt, Qt.ElideRight, self.width() - 2 * m))
            y += fm.height() + 6


class ModeloRepertorio(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.cps = []

    def definir(self, cps):
        self.beginResetModel()
        self.cps = cps
        self.endResetModel()

    def rowCount(self, pai=QModelIndex()):
        return 0 if pai.isValid() else len(self.cps)

    def data(self, idx, papel=Qt.DisplayRole):
        if not idx.isValid():
            return None
        cp = self.cps[idx.row()]
        if papel == Qt.DisplayRole:
            return chr(cp)
        if papel == Qt.UserRole:
            return cp
        if papel == Qt.ToolTipRole:
            return f'U+{cp:04X}  {C.nome_caractere(cp)}'
        return None


class DelegadoRepertorio(QStyledItemDelegate):
    def __init__(self, rep):
        super().__init__()
        self.rep = rep

    def sizeHint(self, op, idx):
        return self.rep.celula()

    def paint(self, p, op, idx):
        c = cores()
        r = QRectF(op.rect).adjusted(0.5, 0.5, -0.5, -0.5)
        sel = bool(op.state & 0x8000)
        p.save()
        p.fillRect(r, c['celula_sel'] if sel else c['celula'])
        p.setPen(QPen(c['linha'], 1))
        p.drawRect(r)
        if self.rep.rosto:
            p.setFont(fonte_rosto(self.rep.rosto, max(12, int(self.rep.tam_celula() * 0.5))))
            p.setPen(c['amostra'])
            p.drawText(r.adjusted(0, 2, 0, -14), Qt.AlignCenter, idx.data())
        p.setFont(fonte_ui(9))
        p.setPen(c['sub'])
        p.drawText(r.adjusted(0, 0, 0, -2), Qt.AlignHCenter | Qt.AlignBottom, f'{idx.data(Qt.UserRole):04X}')
        p.restore()


class Repertorio(QWidget):
    """Todos os caracteres do estilo, numa grade; Copiar (⌘C, menu, botão ou clique duplo)."""

    def __init__(self):
        super().__init__()
        self.rosto, self.tam = None, 36
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.modelo = ModeloRepertorio()
        self.grade = QListView()
        self.grade.setObjectName('repertorio')
        self.grade.setViewMode(QListView.IconMode)
        self.grade.setResizeMode(QListView.Adjust)
        self.grade.setMovement(QListView.Static)
        self.grade.setUniformItemSizes(True)
        self.grade.setSpacing(0)
        self.grade.setFrameShape(QFrame.NoFrame)
        self.grade.setModel(self.modelo)
        self.grade.setItemDelegate(DelegadoRepertorio(self))
        self.grade.setViewportMargins(24, 12, 24, 12)
        self.grade.resizeEvent = self._redimensionou
        self.grade.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grade.customContextMenuRequested.connect(self._menu)
        self.grade.doubleClicked.connect(lambda *_: self.copiar())
        self.grade.selectionModel().currentChanged.connect(lambda *_: self._info())
        v.addWidget(self.grade, 1)
        self.rodape = QWidget()
        self.rodape.setObjectName('rodape')
        self.rodape.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(self.rodape)
        h.setContentsMargins(16, 6, 12, 6)
        self.info = QLabel('')
        self.info.setFont(fonte_ui(12))
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        h.addWidget(self.info, 1)
        self.b_copiar = QPushButton('Copiar')
        self.b_copiar.setObjectName('copiar')
        self.b_copiar.clicked.connect(self.copiar)
        h.addWidget(self.b_copiar)
        v.addWidget(self.rodape)

    def celula(self):
        t = self.tam_celula()
        vw = self.grade.viewport().width() - 1
        cols = max(1, vw // t)
        return QSize(max(t, vw // cols), t + 14)

    def _redimensionou(self, e):
        QListView.resizeEvent(self.grade, e)
        if e.size().width() != e.oldSize().width():
            self.grade.setGridSize(self.celula())
            QTimer.singleShot(0, self.grade.doItemsLayout)

    def tam_celula(self):
        return max(40, min(120, int(self.tam * 1.5)))

    def definir(self, rosto, tam):
        mudou = rosto is not self.rosto
        self.rosto, self.tam = rosto, tam
        if mudou:
            self.modelo.definir(C.repertorio(rosto) if rosto else [])
            if self.modelo.cps:
                self.grade.setCurrentIndex(self.modelo.index(1 if self.modelo.cps[0] == 0x20 and
                                                             len(self.modelo.cps) > 1 else 0))
        self.grade.setGridSize(self.celula())
        self.grade.viewport().update()
        self._info()

    def atual(self):
        i = self.grade.currentIndex()
        return i.data(Qt.UserRole) if i.isValid() else None

    def _info(self):
        cp = self.atual()
        n = len(self.modelo.cps)
        if cp is None:
            self.info.setText(plural(n, 'caractere', 'caracteres'))
        else:
            self.info.setText(f'{chr(cp)}   U+{cp:04X}   {C.nome_caractere(cp).title()}   ·   '
                              f'{plural(n, "caractere", "caracteres")}')
        self.b_copiar.setEnabled(cp is not None)

    def copiar(self):
        idxs = sorted(self.grade.selectionModel().selectedIndexes(), key=lambda i: i.row())
        txt = ''.join(i.data() for i in idxs) or (chr(self.atual()) if self.atual() is not None else '')
        if txt:
            QApplication.clipboard().setText(txt)
        return txt

    def _menu(self, pos):
        m = QMenu(self)
        m.addAction('Copiar', self.copiar)
        cp = self.atual()
        if cp is not None:
            m.addAction(f'Copiar Código (U+{cp:04X})', lambda: QApplication.clipboard().setText(f'U+{cp:04X}'))
        m.exec_(self.grade.viewport().mapToGlobal(pos))


class Informacoes(QScrollArea):
    def __init__(self, janela):
        super().__init__()
        self.j = janela
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.corpo = QWidget()
        self.corpo.setObjectName('info')
        self.setWidget(self.corpo)
        self.v = QVBoxLayout(self.corpo)
        self.v.setContentsMargins(48, 24, 48, 24)
        self.v.setSpacing(14)
        self.titulo = QLabel('')
        self.v.addWidget(self.titulo)
        self.grade = QGridLayout()
        self.grade.setHorizontalSpacing(18)
        self.grade.setVerticalSpacing(9)
        self.grade.setColumnStretch(1, 1)
        self.v.addLayout(self.grade)
        self.v.addStretch(1)
        self.campos = []

    def linhas(self, fam, r):
        ids = ', '.join(C.NOME_IDIOMA[i] for i in r.get('idiomas', [])) or '—'
        lic = r.get('licenca', '')
        if r.get('url_licenca') and r['url_licenca'] not in lic:
            lic = (lic + '\n' if lic else '') + r['url_licenca']
        local = r['arquivo'] + (f'  (rosto {r["indice"] + 1})' if r.get('indice') else '')
        origem = 'Minhas Fontes (instalada por você)' if r.get('usuario') else 'Fontes do Sistema'
        out = [('Nome PostScript', r.get('postscript', '—')), ('Nome Completo', r.get('nome_completo', '—')),
               ('Família', fam['nome']), ('Estilo', r['estilo']),
               ('Tipo', r.get('tipo', '') + (' (variável)' if r.get('variavel') else '')),
               ('Idiomas', ids), ('Versão', r.get('versao', '—')), ('Local', local), ('Origem', origem),
               ('Estado', 'Desativada' if r.get('desativada') else 'Ativada'),
               ('Glifos', f"{r.get('glifos', 0):n}".replace(',', '.')),
               ('Caracteres', f"{r.get('caracteres', 0):n}".replace(',', '.')),
               ('Tamanho', tamanho_legivel(r.get('tamanho', 0)))]
        for k, rot in (('fabricante', 'Fabricante'), ('designer', 'Designer'), ('url_designer', 'Site do Designer'),
                       ('marca', 'Marca Registrada'), ('copyright', 'Direitos Autorais'),
                       ('descricao', 'Descrição')):
            if r.get(k):
                out.append((rot, r[k]))
        if lic:
            out.append(('Licença', lic))
        inc = r.get('incorporacao')
        if inc is not None:
            out.append(('Incorporação', 'Instalável' if inc == 0 else 'Restrita' if inc & 2 else
                        'Visualizar e imprimir' if inc & 4 else 'Editável' if inc & 8 else 'Com restrições'))
        return out

    def definir(self, fam, r):
        c = cores()
        while self.grade.count():
            w = self.grade.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.titulo.setText(r.get('nome_completo') or f"{fam['nome']} {r['estilo']}")
        self.titulo.setFont(fonte_rosto(r, 34))
        self.titulo.setStyleSheet(f'color: {css(c["amostra"])}; padding-bottom: 8px;')
        for i, (rot, val) in enumerate(self.linhas(fam, r)):
            a = QLabel(rot)
            a.setFont(fonte_ui(12))
            a.setStyleSheet(f'color: {css(c["sub"])};')
            a.setAlignment(Qt.AlignRight | Qt.AlignTop)
            b = QLabel(str(val))
            b.setFont(fonte_ui(12))
            b.setWordWrap(True)
            b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            b.setStyleSheet(f'color: {css(c["texto"])};')
            self.grade.addWidget(a, i, 0)
            if rot == 'Local':
                cx = QWidget()
                h = QHBoxLayout(cx)
                h.setContentsMargins(0, 0, 0, 0)
                h.addWidget(b, 1)
                lk = QPushButton(texto_mostrar_no_finder())
                lk.setObjectName('link')
                lk.setFlat(True)
                lk.setCursor(Qt.PointingHandCursor)
                lk.setStyleSheet(f'color: {css(AZUL)}; border: none; font-size: 12px;')
                lk.clicked.connect(lambda _, p=r['arquivo']: mostrar_no_finder(p))
                h.addWidget(lk, 0, Qt.AlignTop)
                self.grade.addWidget(cx, i, 1)
            else:
                self.grade.addWidget(b, i, 1)
        self.campos = self.linhas(fam, r)


def tamanho_legivel(n):
    for u in ('bytes', 'KB', 'MB', 'GB'):
        if n < 1000 or u == 'GB':
            return f'{n:.0f} {u}' if u == 'bytes' else f'{n:.1f} {u}'.replace('.', ',')
        n /= 1000.0


def mostrar_no_finder(caminho):
    pasta = os.path.dirname(caminho)
    for prog in ('arquivos', 'xdg-open'):
        if shutil.which(prog):
            subprocess.Popen([prog, pasta], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return


class Detalhe(QWidget):
    """A família aberta: seletor de estilo e tamanho em cima; Amostra/Repertório/Personalizado/Informações."""

    def __init__(self, janela):
        super().__init__()
        self.j = janela
        self.fam, self.rosto, self.vista, self.tam = None, None, 0, janela.cfg.get('tam_amostra', 40)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.faixa = QWidget()
        self.faixa.setObjectName('faixa')
        self.faixa.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(self.faixa)
        h.setContentsMargins(40, 8, 16, 8)
        self.b_estilo = QToolButton()
        self.b_estilo.setObjectName('estilo')
        self.b_estilo.setPopupMode(QToolButton.InstantPopup)
        self.b_estilo.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.menu_estilo = QMenu(self)
        self.b_estilo.setMenu(self.menu_estilo)
        h.addWidget(self.b_estilo)
        h.addStretch(1)
        self.tamanho = Deslizante(10, 144, self.tam, 'Tamanho da Amostra (⌘+ ⌘−)')
        self.tamanho.mudou.connect(self.mudar_tamanho)
        self.rot_tam = QLabel('')
        self.rot_tam.setFont(fonte_ui(11))
        self.rot_tam.setFixedWidth(44)
        h.addWidget(self.rot_tam)
        h.addWidget(self.tamanho)
        v.addWidget(self.faixa)
        self.pilha = QStackedWidget()
        self.amostra = Amostra()
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(self.amostra)
        self.rolagem_amostra = sa
        self.repertorio = Repertorio()
        self.personalizado = QPlainTextEdit()
        self.personalizado.setObjectName('personalizado')
        self.personalizado.setFrameShape(QFrame.NoFrame)
        self.personalizado.setPlainText(janela.cfg.get('texto', 'Escreva aqui o seu texto.\n' + PANGRAMA))
        self.personalizado.textChanged.connect(self._texto_mudou)
        self.personalizado.document().setDocumentMargin(40)
        self.info = Informacoes(janela)
        for w in (sa, self.repertorio, self.personalizado, self.info):
            self.pilha.addWidget(w)
        v.addWidget(self.pilha, 1)

    def _texto_mudou(self):
        self.j.cfg['texto'] = self.personalizado.toPlainText()
        self.j.gravar_cfg_depois()

    def abrir(self, fam):
        self.fam = fam
        self.rosto = fam['regular'] if self.vista != 0 else None
        self._menu_estilos()
        self.atualizar()

    def _menu_estilos(self):
        self.menu_estilo.clear()
        if self.vista == 0:
            a = self.menu_estilo.addAction('Todos os Estilos', lambda: self.escolher(None))
            a.setCheckable(True)
            a.setChecked(self.rosto is None)
            self.menu_estilo.addSeparator()
        for r in self.fam['rostos']:
            a = self.menu_estilo.addAction(r['estilo'], lambda r=r: self.escolher(r))
            a.setCheckable(True)
            a.setChecked(r is self.rosto)

    def escolher(self, r):
        self.rosto = r
        self._menu_estilos()
        self.atualizar()

    def mudar_vista(self, i):
        self.vista = i
        if i != 0 and self.rosto is None and self.fam:
            self.rosto = self.fam['regular']
        if self.fam:
            self._menu_estilos()
            self.atualizar()

    def mudar_tamanho(self, v):
        self.tam = v
        self.j.cfg['tam_amostra'] = v
        self.j.gravar_cfg_depois()
        self.atualizar()

    def atualizar(self):
        if not self.fam:
            return
        r = self.rosto
        self.b_estilo.setText(('Todos os Estilos' if r is None else r['estilo']) + '  ▾')
        self.pilha.setCurrentIndex(self.vista)
        self.tamanho.setVisible(self.vista != 3)
        self.rot_tam.setVisible(self.vista != 3)
        self.rot_tam.setText(f'{self.tam} pt')
        if self.vista == 0:
            self.amostra.definir(self.fam, r, self.tam)
        elif self.vista == 1:
            self.repertorio.definir(r, self.tam)
        elif self.vista == 2:
            self.personalizado.setFont(fonte_rosto(r, self.tam))
        else:
            self.info.definir(self.fam, r)


# ---------------------------------------------------------------- janela principal

class Janela(QMainWindow):
    def __init__(self, cat=None):
        super().__init__()
        self.cfg = C.ler_ajustes()
        self.cat = cat
        self.colecoes = C.Colecoes()
        self.filtro = self.cfg.get('filtro', 'todas')
        self.vista_lista = self.cfg.get('vista') == 'lista'
        self.tam_grade = int(self.cfg.get('tam_grade', 150))
        self.idiomas_abertos = self.cfg.get('idiomas_abertos', True)
        self.no_detalhe = False
        self.setWindowTitle(nome_app())
        self.setAcceptDrops(True)
        self.resize(*self.cfg.get('tamanho', [1080, 700]))
        self.t_cfg = QTimer(self, singleShot=True, interval=500)
        self.t_cfg.timeout.connect(self.gravar_cfg)
        self._montar()
        self._menus()
        self._aparencia()
        self.vigia = QFileSystemWatcher(self)
        if os.path.exists(APARENCIA):
            self.vigia.addPath(APARENCIA)
        self.vigia.fileChanged.connect(lambda *_: (QTimer.singleShot(150, self._aparencia),
                                                    os.path.exists(APARENCIA) and self.vigia.addPath(APARENCIA)))
        if self.cat is not None:
            self.recarregar(ler=False)
        else:
            self.titulo.setText('Carregando fontes…')
            QTimer.singleShot(40, self.recarregar)

    # ---------- montagem
    def _montar(self):
        raiz = QWidget()
        v = QVBoxLayout(raiz)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.sp = QSplitter(Qt.Horizontal)
        self.sp.setHandleWidth(1)
        self.sp.setChildrenCollapsible(False)
        # barra lateral (com o seu pedaço da barra de ferramentas, como no Mac)
        lat = QWidget()
        lat.setObjectName('lateral')
        lat.setAttribute(Qt.WA_StyledBackground, True)
        vl = QVBoxLayout(lat)
        vl.setContentsMargins(0, 0, 0, 8)
        vl.setSpacing(0)
        topo = QWidget()
        topo.setFixedHeight(52)
        ht = QHBoxLayout(topo)
        ht.setContentsMargins(0, 0, 8, 0)
        ht.addStretch(1)
        self.b_lateral = Botao('lateral', 'Mostrar/Ocultar Barra Lateral (⌃⌘S)', self.alternar_lateral)
        ht.addWidget(self.b_lateral)
        vl.addWidget(topo)
        self.lat = Lateral()
        self.lat.setObjectName('listalateral')
        self.lat.currentItemChanged.connect(self._lateral_mudou)
        self.lat.itemClicked.connect(self._lateral_clicado)
        self.lat.soltou_familias.connect(self._soltou_em_colecao)
        self.lat.soltou_arquivos.connect(self.instalar)
        self.lat.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lat.customContextMenuRequested.connect(self._menu_lateral)
        vl.addWidget(self.lat, 1)
        bn = QPushButton('  Nova Coleção')
        bn.setObjectName('novacolecao')
        bn.setFlat(True)
        bn.clicked.connect(lambda: self.nova_colecao())
        self.b_nova = bn
        vl.addWidget(bn, 0, Qt.AlignLeft)
        self.lateral = lat
        self.sp.addWidget(lat)
        # conteúdo
        dir_ = QWidget()
        dir_.setObjectName('conteudo')
        dir_.setAttribute(Qt.WA_StyledBackground, True)
        vd = QVBoxLayout(dir_)
        vd.setContentsMargins(0, 0, 0, 0)
        vd.setSpacing(0)
        self.barra = QWidget()
        self.barra.setObjectName('barra')
        self.barra.setAttribute(Qt.WA_StyledBackground, True)
        self.barra.setFixedHeight(52)
        hb = QHBoxLayout(self.barra)
        hb.setContentsMargins(10, 0, 12, 0)
        hb.setSpacing(6)
        self.b_lateral2 = Botao('lateral', 'Mostrar Barra Lateral (⌃⌘S)', self.alternar_lateral)
        hb.addWidget(self.b_lateral2)
        self.b_voltar = Botao('voltar', 'Voltar (⌘[)', self.voltar, 15)
        hb.addWidget(self.b_voltar)
        tt = QVBoxLayout()
        tt.setSpacing(0)
        tt.setContentsMargins(4, 0, 0, 0)
        self.titulo = QLabel(nome_app())
        self.titulo.setFont(fonte_ui(15, QFont.Bold))
        self.subtitulo = QLabel('')
        self.subtitulo.setFont(fonte_ui(11))
        tt.addStretch(1)
        tt.addWidget(self.titulo)
        tt.addWidget(self.subtitulo)
        tt.addStretch(1)
        hb.addLayout(tt)
        hb.addStretch(1)
        self.seg_vistas = Segmentos(VISTAS)
        self.seg_vistas.mudou.connect(self.mudar_vista)
        hb.addWidget(self.seg_vistas)
        hb.addStretch(1)
        self.tam_grade_ctl = Deslizante(96, 280, self.tam_grade, 'Tamanho das Amostras (⌘+ ⌘−)')
        self.tam_grade_ctl.mudou.connect(self.mudar_tam_grade)
        hb.addWidget(self.tam_grade_ctl)
        hb.addSpacing(6)
        self.seg_modo = Segmentos(['grade', 'lista'], icones=True, dicas=('Grade (⌘1)', 'Lista (⌘2)'))
        self.seg_modo.definir(1 if self.vista_lista else 0)
        self.seg_modo.mudou.connect(lambda i: self.ver_lista(i == 1))
        hb.addWidget(self.seg_modo)
        self.b_info = Botao('info', 'Informações da Fonte (⌘I)', self.mostrar_info)
        hb.addWidget(self.b_info)
        self.b_mais = Botao('mais', 'Adicionar Fontes… (⌘O)', self.escolher_arquivos)
        hb.addWidget(self.b_mais)
        self.busca = QLineEdit()
        self.busca.setObjectName('busca')
        self.busca.setPlaceholderText('Buscar')
        self.busca.setClearButtonEnabled(True)
        self.busca.setFixedWidth(180)
        self.a_lupa = self.busca.addAction(simbolo('lupa', cores()['sub'], 14), QLineEdit.LeadingPosition)
        self.busca.textChanged.connect(lambda *_: self.encher())
        hb.addWidget(self.busca)
        vd.addWidget(self.barra)
        self.pilha = QStackedWidget()
        self.vista = VistaFamilias()
        self.vista.setObjectName('familias')
        self.modelo = ModeloFamilias()
        self.vista.setModel(self.modelo)
        self.delegado = DelegadoFamilias(self)
        self.vista.setItemDelegate(self.delegado)
        self.vista.abrir.connect(self.abrir_familia)
        self.vista.setContextMenuPolicy(Qt.CustomContextMenu)
        self.vista.customContextMenuRequested.connect(self._menu_familia)
        self.vista.selectionModel().selectionChanged.connect(lambda *_: self._marcar_acoes())
        self.vista.modo_grade(not self.vista_lista)
        self.vista.ajustar_grade(self.tam_grade)
        self.vazio = QLabel('Nenhuma Fonte')
        self.vazio.setAlignment(Qt.AlignCenter)
        self.vazio.setFont(fonte_ui(18, QFont.DemiBold))
        pg = QWidget()
        vg = QVBoxLayout(pg)
        vg.setContentsMargins(0, 0, 0, 0)
        vg.addWidget(self.vista, 1)
        vg.addWidget(self.vazio, 1)
        self.vazio.hide()
        self.pilha.addWidget(pg)
        self.detalhe = Detalhe(self)
        self.pilha.addWidget(self.detalhe)
        vd.addWidget(self.pilha, 1)
        self.sp.addWidget(dir_)
        self.conteudo = dir_
        lat.setMinimumWidth(180)
        self.sp.setSizes(self.cfg.get('divisoes', [220, 860]))
        self.sp.setStretchFactor(1, 1)
        v.addWidget(self.sp, 1)
        self.setCentralWidget(raiz)
        self.lateral.setVisible(self.cfg.get('lateral', True))
        self._barra_modo()

    def _barra_modo(self):
        d = self.no_detalhe
        self.b_voltar.setVisible(d)
        self.seg_vistas.setVisible(d)
        self.tam_grade_ctl.setVisible(not d)
        self.seg_modo.setVisible(not d)
        self.b_lateral2.setVisible(not self.lateral.isVisible())

    def _menus(self):
        b = self.menuBar()
        self.acoes = {}

        def acao(m, nome, tecla, f, chave=None, marcavel=False):
            a = QAction(nome, self)
            if tecla:
                a.setShortcuts([QKeySequence(x) for x in (tecla if isinstance(tecla, (list, tuple)) else [tecla])])
            a.setCheckable(marcavel)
            a.triggered.connect(lambda *_: f())
            m.addAction(a)
            if chave:
                self.acoes[chave] = a
            return a
        m = b.addMenu('Arquivo')
        acao(m, 'Nova Coleção', 'Ctrl+N', lambda: self.nova_colecao())
        acao(m, 'Nova Coleção com a Seleção', 'Ctrl+Alt+N', lambda: self.nova_colecao(familias=self.selecionadas()))
        m.addSeparator()
        acao(m, 'Adicionar Fontes…', 'Ctrl+O', self.escolher_arquivos)
        m.addSeparator()
        acao(m, texto_mostrar_no_finder(), 'Ctrl+Shift+R', self.mostrar_no_finder, 'finder')
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        m = b.addMenu('Editar')
        acao(m, 'Copiar', ['Ctrl+C', 'Ctrl+Insert'], self.copiar, 'copiar')
        acao(m, 'Selecionar Tudo', 'Ctrl+A', lambda: self.vista.selectAll())
        m.addSeparator()
        acao(m, 'Desativar Família', 'Ctrl+Shift+E', self.alternar_ativa, 'ativar')
        a = acao(m, 'Remover Família…', 'Ctrl+Backspace', self.remover, 'remover')
        a.setShortcuts([QKeySequence('Ctrl+Backspace'), QKeySequence('Delete')])
        a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.vista.addAction(a)
        m.addSeparator()
        acao(m, 'Buscar', 'Ctrl+F', lambda: (self.busca.setFocus(), self.busca.selectAll()))
        m = b.addMenu('Visualizar')
        self.a_grade = acao(m, 'como Grade', 'Ctrl+1', lambda: self.ver_lista(False), marcavel=True)
        self.a_lista = acao(m, 'como Lista', 'Ctrl+2', lambda: self.ver_lista(True), marcavel=True)
        m.addSeparator()
        for i, n in enumerate(VISTAS):
            acao(m, n, f'Ctrl+Alt+{i + 1}', lambda i=i: self.mudar_vista(i, abrir=True))
        m.addSeparator()
        acao(m, 'Aumentar', 'Ctrl++', lambda: self.tamanho(1))
        acao(m, 'Diminuir', 'Ctrl+-', lambda: self.tamanho(-1))
        self.acoes['aumentar2'] = QAction(self, shortcut=QKeySequence('Ctrl+='), triggered=lambda: self.tamanho(1))
        self.addAction(self.acoes['aumentar2'])
        m.addSeparator()
        acao(m, 'Mostrar Informações da Fonte', 'Ctrl+I', self.mostrar_info)
        acao(m, 'Voltar', 'Ctrl+[', self.voltar)
        acao(m, 'Mostrar/Ocultar Barra Lateral', 'Ctrl+Meta+S', self.alternar_lateral)
        self._marcar_acoes()

    def _aparencia(self):
        QApplication.instance().setPalette(paleta())
        c = cores()
        escuro = tema_escuro()
        self.setStyleSheet(f"""
            QMainWindow {{ background: {css(c['fundo'])}; }}
            QWidget#lateral, QListWidget#listalateral {{ background: {css(c['lateral'])}; border: none;
                outline: none; }}
            QWidget#conteudo, QListView#familias, QWidget#info, QScrollArea {{ background: {css(c['fundo'])};
                border: none; outline: none; }}
            QWidget#barra {{ background: {css(c['fundo'])}; border-bottom: 1px solid {css(c['linha'])}; }}
            QWidget#faixa {{ background: {css(c['fundo'])}; border-bottom: 1px solid {css(c['linha'])}; }}
            QWidget#rodape {{ background: {css(c['barra'])}; border-top: 1px solid {css(c['linha'])}; }}
            QListView#repertorio {{ background: {css(c['fundo'])}; border: none; outline: none; }}
            QPlainTextEdit#personalizado {{ background: {css(c['fundo'])}; color: {css(c['amostra'])};
                border: none; }}
            QLineEdit#busca {{ background: {css(c['campo'])}; border: none; border-radius: 7px; padding: 4px 6px;
                color: {css(c['texto'])}; font-size: 13px; }}
            QPushButton#novacolecao {{ color: {css(c['sub'])}; border: none; padding: 6px 16px; font-size: 13px;
                text-align: left; }}
            QPushButton#novacolecao:hover {{ color: {css(c['texto'])}; }}
            QPushButton#copiar {{ background: {css(c['campo'])}; color: {css(c['texto'])}; border: none;
                border-radius: 6px; padding: 4px 14px; font-size: 12px; }}
            QToolButton {{ border: none; border-radius: 6px; color: {css(c['texto'])}; }}
            QToolButton:hover {{ background: {css(c['campo'])}; }}
            QToolButton#estilo {{ background: {css(c['campo'])}; padding: 4px 10px; font-size: 13px; }}
            QToolButton::menu-indicator {{ image: none; width: 0; }}
            QSplitter::handle {{ background: {css(c['linha'])}; }}
            QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: {css(QColor(255, 255, 255, 70) if escuro else
                                                          QColor(0, 0, 0, 60))}; border-radius: 3px;
                min-height: 30px; }}
            QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
            QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
        """)
        self.titulo.setStyleSheet(f'color: {css(c["texto"])};')
        self.subtitulo.setStyleSheet(f'color: {css(c["sub"])};')
        self.vazio.setStyleSheet(f'color: {css(c["sub"])};')
        self.detalhe.rot_tam.setStyleSheet(f'color: {css(c["sub"])};')
        self.detalhe.repertorio.info.setStyleSheet(f'color: {css(c["texto"])};')
        for d in (self.tam_grade_ctl, self.detalhe.tamanho):
            d.pintar(c)
        for b in self.findChildren(Botao):
            b.pintar()
        self.a_lupa.setIcon(simbolo('lupa', c['sub'], 14))
        self.b_nova.setIcon(simbolo('mais', c['sub'], 14))
        self.vista.viewport().update()
        self.lat.viewport().update()
        if self.no_detalhe:
            self.detalhe.atualizar()

    # ---------- dados
    def recarregar(self, ler=True):
        atual = self.familia_atual()
        if ler or self.cat is None:
            self.cat = C.Catalogo().carregar()
            _FONTES.clear()
        self.encher_lateral()
        self.encher()
        if self.no_detalhe and atual:
            fam = self.cat.familias.get(atual)
            if fam:
                self.detalhe.abrir(fam)
                self._titulo_detalhe(fam)
            else:
                self.voltar()

    def encher_lateral(self):
        self.lat.blockSignals(True)
        self.lat.clear()

        def item(tipo, chave, nome, **k):
            it = QListWidgetItem(nome)
            d = dict(tipo=tipo, chave=chave, nome=nome, **k)
            it.setData(Qt.UserRole, d)
            if tipo == 'titulo':
                it.setFlags(Qt.ItemIsEnabled)
            self.lat.addItem(it)
            return it
        item('titulo', 'biblioteca', 'Biblioteca')
        item('todas', 'todas', 'Todas as Fontes')
        item('usuario', 'usuario', 'Minhas Fontes')
        item('sistema', 'sistema', 'Fontes do Sistema')
        item('titulo', 'idiomas', 'Idiomas', aberto=self.idiomas_abertos)
        if self.idiomas_abertos and self.cat:
            usados = {i for f in self.cat.familias.values() for i in f['idiomas']}
            for cod, nome, _ in C.IDIOMAS:
                if cod in usados:
                    item('idioma', 'idioma:' + cod, nome)
        item('titulo', 'colecoes', 'Coleções')
        for n in self.colecoes.nomes():
            it = item('colecao', 'colecao:' + n, n)
            it.setFlags(it.flags() | Qt.ItemIsEditable)
        self.lat.blockSignals(False)
        self._selecionar_filtro(self.filtro)

    def _selecionar_filtro(self, filtro):
        for i in range(self.lat.count()):
            d = self.lat.item(i).data(Qt.UserRole)
            if d['tipo'] != 'titulo' and d['chave'] == filtro:
                self.lat.blockSignals(True)
                self.lat.setCurrentRow(i)
                self.lat.blockSignals(False)
                return
        if filtro != 'todas':
            self.filtro = 'todas'
            self._selecionar_filtro('todas')

    def _lateral_mudou(self, it, _ant=None):
        d = it.data(Qt.UserRole) if it else None
        if not d or d['tipo'] == 'titulo':
            return
        self.filtro = d['chave']
        self.cfg['filtro'] = self.filtro
        self.gravar_cfg_depois()
        if self.no_detalhe:
            self.voltar()
        self.encher()

    def _lateral_clicado(self, it):
        d = it.data(Qt.UserRole)
        if d['tipo'] == 'titulo' and d['chave'] == 'idiomas':
            self.idiomas_abertos = not self.idiomas_abertos
            self.cfg['idiomas_abertos'] = self.idiomas_abertos
            self.gravar_cfg_depois()
            if not self.idiomas_abertos and self.filtro.startswith('idioma:'):
                self.filtro = 'todas'
            self.encher_lateral()

    def nome_filtro(self):
        f = self.filtro
        if f == 'usuario':
            return 'Minhas Fontes'
        if f == 'sistema':
            return 'Fontes do Sistema'
        if f.startswith('idioma:'):
            return C.NOME_IDIOMA.get(f[7:], f[7:])
        if f.startswith('colecao:'):
            return f[8:]
        return 'Todas as Fontes'

    def familias_visiveis(self):
        if not self.cat:
            return []
        col = None
        filtro = self.filtro
        if filtro.startswith('colecao:'):
            c = self.colecoes.get(filtro[8:])
            col = set(c['familias']) if c else set()
            filtro = 'todas'
        return self.cat.nomes(filtro, col, self.busca.text())

    def encher(self):
        sel = set(self.selecionadas())
        nomes = self.familias_visiveis()
        self.modelo.definir(self.cat, nomes)
        sm = self.vista.selectionModel()
        for i, n in enumerate(nomes):
            if n in sel:
                sm.select(self.modelo.index(i), sm.Select)
        vazio = not nomes and self.cat is not None
        self.vista.setVisible(not vazio)
        self.vazio.setVisible(vazio)
        if vazio:
            self.vazio.setText('Nenhum Resultado' if self.busca.text().strip() else
                               'Nenhuma Fonte\n\nArraste arquivos de fonte para cá.' if self.filtro == 'usuario' else
                               'Nenhuma Fonte\n\nArraste famílias para esta coleção.' if
                               self.filtro.startswith('colecao:') else 'Nenhuma Fonte')
        if not self.no_detalhe:
            self.titulo.setText(self.nome_filtro())
            self.subtitulo.setText(plural(len(nomes), 'família', 'famílias'))
        self._marcar_acoes()

    def selecionadas(self):
        if not hasattr(self, 'vista'):
            return []
        return [i.data() for i in sorted(self.vista.selectionModel().selectedIndexes(), key=lambda i: i.row())]

    def familia_atual(self):
        if getattr(self, 'no_detalhe', False) and self.detalhe.fam:
            return self.detalhe.fam['nome']
        s = self.selecionadas()
        if s:
            return s[0]
        i = self.vista.currentIndex() if hasattr(self, 'vista') else None
        return i.data() if i is not None and i.isValid() else None

    def _marcar_acoes(self):
        if not hasattr(self, 'acoes'):
            return
        self.a_grade.setChecked(not self.vista_lista)
        self.a_lista.setChecked(self.vista_lista)
        n = self.familia_atual()
        fam = self.cat.familias.get(n) if (self.cat and n) else None
        self.acoes['ativar'].setEnabled(bool(fam))
        self.acoes['ativar'].setText(f'{"Ativar" if fam and fam["desativada"] else "Desativar"} Família'
                                     + (f' “{n}”' if fam else ''))
        self.acoes['remover'].setEnabled(bool(fam and fam['usuario'] and not fam['sistema']))
        self.acoes['remover'].setText('Remover Família' + (f' “{n}”…' if fam else '…'))
        self.acoes['finder'].setEnabled(bool(fam))

    # ---------- vistas
    def ver_lista(self, lista):
        self.vista_lista = lista
        self.cfg['vista'] = 'lista' if lista else 'grade'
        self.gravar_cfg_depois()
        self.seg_modo.definir(1 if lista else 0)
        self.vista.modo_grade(not lista)
        self.vista.ajustar_grade(self.tam_grade)
        if self.no_detalhe:
            self.voltar()
        self._marcar_acoes()

    def mudar_tam_grade(self, v):
        self.tam_grade = v
        self.cfg['tam_grade'] = v
        self.gravar_cfg_depois()
        self.vista.ajustar_grade(v)

    def tamanho(self, d):
        if self.no_detalhe:
            self.detalhe.tamanho.passo(d)
        elif not self.vista_lista:
            self.tam_grade_ctl.passo(d)

    def abrir_familia(self, nome, vista=None):
        fam = self.cat.familias.get(nome) if self.cat else None
        if not fam:
            return
        self.no_detalhe = True
        if vista is not None:
            self.detalhe.vista = vista
        self.seg_vistas.definir(self.detalhe.vista)
        self.detalhe.abrir(fam)
        self.pilha.setCurrentIndex(1)
        self._titulo_detalhe(fam)
        self._barra_modo()
        self._marcar_acoes()

    def _titulo_detalhe(self, fam):
        self.titulo.setText(fam['nome'])
        sub = plural(len(fam['rostos']), 'estilo', 'estilos')
        if fam['desativada']:
            sub += ' · Desativada'
        elif fam['usuario']:
            sub += ' · Minhas Fontes'
        self.subtitulo.setText(sub)

    def voltar(self):
        if not self.no_detalhe:
            return
        self.no_detalhe = False
        self.pilha.setCurrentIndex(0)
        self._barra_modo()
        self.encher()
        self.vista.setFocus()

    def mudar_vista(self, i, abrir=False):
        if not self.no_detalhe:
            if not abrir or not self.familia_atual():
                self.detalhe.vista = i
                return
            self.abrir_familia(self.familia_atual(), i)
            return
        self.seg_vistas.definir(i)
        self.detalhe.mudar_vista(i)

    def mostrar_info(self):
        n = self.familia_atual()
        if not n:
            return
        if self.no_detalhe and self.detalhe.vista == 3:
            self.mudar_vista(0)
        elif self.no_detalhe:
            self.mudar_vista(3)
        else:
            self.abrir_familia(n, 3)

    def alternar_lateral(self):
        self.lateral.setVisible(not self.lateral.isVisible())
        self.cfg['lateral'] = self.lateral.isVisible()
        self.gravar_cfg_depois()
        self._barra_modo()

    def copiar(self):
        if self.no_detalhe and self.detalhe.vista == 1:
            return self.detalhe.repertorio.copiar()
        if self.no_detalhe and self.detalhe.vista == 2:
            self.detalhe.personalizado.copy()
            return None
        s = self.selecionadas()
        if s:
            QApplication.clipboard().setText('\n'.join(s))
        return '\n'.join(s)

    # ---------- menus de contexto
    def _menu_familia(self, pos):
        idx = self.vista.indexAt(pos)
        if idx.isValid() and not self.vista.selectionModel().isSelected(idx):
            self.vista.setCurrentIndex(idx)
        sel = self.selecionadas()
        m = macmenu.Menu(self) if macmenu and hasattr(macmenu, 'Menu') else QMenu(self)
        if not sel:
            m.addAction('Adicionar Fontes…', self.escolher_arquivos)
            m.addAction('Nova Coleção', lambda: self.nova_colecao())
            m.exec_(self.vista.viewport().mapToGlobal(pos))
            return
        fam = self.cat.familias[sel[0]]
        rot = f'“{sel[0]}”' if len(sel) == 1 else plural(len(sel), 'família', 'famílias')
        m.addAction('Abrir', lambda: self.abrir_familia(sel[0]))
        m.addAction('Mostrar Informações', lambda: self.abrir_familia(sel[0], 3))
        m.addSeparator()
        col = m.addMenu('Adicionar à Coleção')
        for n in self.colecoes.nomes():
            col.addAction(n, lambda n=n: self._soltou_em_colecao(n, sel))
        if self.colecoes.nomes():
            col.addSeparator()
        col.addAction('Nova Coleção…', lambda: self.nova_colecao(familias=sel))
        if self.filtro.startswith('colecao:'):
            m.addAction(f'Tirar da Coleção “{self.filtro[8:]}”', lambda: self.tirar_da_colecao(sel))
        m.addSeparator()
        m.addAction(f'{"Ativar" if fam["desativada"] else "Desativar"} {rot}', self.alternar_ativa)
        a = m.addAction(f'Remover {rot}…', self.remover)
        a.setEnabled(all(self.cat.familias[n]['usuario'] and not self.cat.familias[n]['sistema'] for n in sel))
        m.addSeparator()
        m.addAction(texto_mostrar_no_finder(), self.mostrar_no_finder)
        m.addAction('Copiar Nome', lambda: QApplication.clipboard().setText('\n'.join(sel)))
        m.exec_(self.vista.viewport().mapToGlobal(pos))

    def _menu_lateral(self, pos):
        it = self.lat.itemAt(pos)
        d = it.data(Qt.UserRole) if it else None
        m = QMenu(self)
        if d and d['tipo'] == 'colecao':
            n = d['chave'][8:]
            m.addAction('Renomear Coleção', lambda: self.renomear_colecao(n))
            m.addAction(f'Apagar Coleção “{n}”', lambda: self.apagar_colecao(n))
            m.addSeparator()
        m.addAction('Nova Coleção', lambda: self.nova_colecao())
        m.exec_(self.lat.viewport().mapToGlobal(pos))

    # ---------- coleções
    def nova_colecao(self, nome=None, familias=()):
        n = self.colecoes.criar(nome, familias)
        self.filtro = 'colecao:' + n
        if self.no_detalhe:
            self.voltar()
        self.encher_lateral()
        self.encher()
        if nome is None and not os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
            it = self.lat.currentItem()
            if it:
                QTimer.singleShot(0, lambda: self.renomear_colecao(n))
        return n

    def renomear_colecao(self, velho, novo=None):
        if novo is None:
            novo, ok = QInputDialog.getText(self, 'Renomear Coleção', 'Nome da coleção:', text=velho)
            if not ok:
                return False
        if not self.colecoes.renomear(velho, novo):
            return False
        if self.filtro == 'colecao:' + velho:
            self.filtro = 'colecao:' + novo.strip()
        self.encher_lateral()
        self.encher()
        return True

    def apagar_colecao(self, nome, confirmar=True):
        if confirmar and perguntar(self, nome_app(), f'Apagar a coleção “{nome}”?',
                                   'As fontes continuam instaladas; só a coleção é apagada.',
                                   (('cancelar', 'Cancelar'), ('apagar', 'Apagar')), 'apagar') != 'apagar':
            return
        self.colecoes.apagar(nome)
        if self.filtro == 'colecao:' + nome:
            self.filtro = 'todas'
        self.encher_lateral()
        self.encher()

    def _soltou_em_colecao(self, nome, familias):
        if nome == '':
            self.nova_colecao(familias=familias)
            return
        self.colecoes.adicionar(nome, familias)
        if self.filtro == 'colecao:' + nome:
            self.encher()

    def tirar_da_colecao(self, familias):
        if self.filtro.startswith('colecao:'):
            self.colecoes.tirar(self.filtro[8:], familias)
            self.encher()

    # ---------- instalar, remover, desativar
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(C.EXTENSOES) for u in e.mimeData().urls()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        self.instalar([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
        e.acceptProposedAction()

    def escolher_arquivos(self):
        arqs, _ = QFileDialog.getOpenFileNames(self, 'Adicionar Fontes', os.path.expanduser('~'),
                                               'Fontes (*.ttf *.otf *.ttc *.otc *.woff *.woff2 *.TTF *.OTF)')
        if arqs:
            self.instalar(arqs)

    def instalar(self, caminhos):
        lista = []
        for c in caminhos:
            if os.path.isdir(c):
                lista += list(C._arquivos([c]))
            elif os.path.isfile(c):
                lista.append(c)
        caminhos = lista
        if not caminhos:
            return []
        feitos = instalar_arquivos(self, caminhos, self.cat)
        if feitos:
            self.recarregar()
            novos = {r['familia'] for f in feitos for r in self.cat.rostos if r['arquivo'] == f}
            if self.filtro not in ('todas', 'usuario'):
                self.filtro = 'usuario'
                self._selecionar_filtro('usuario')
                self.encher()
            self._selecionar_familias(novos)
        return feitos

    def _selecionar_familias(self, nomes):
        sm = self.vista.selectionModel()
        sm.clearSelection()
        primeiro = None
        for i, n in enumerate(self.modelo.nomes):
            if n in nomes:
                sm.select(self.modelo.index(i), sm.Select)
                primeiro = primeiro or self.modelo.index(i)
        if primeiro:
            self.vista.scrollTo(primeiro)

    def _alvos(self):
        if self.no_detalhe and self.detalhe.fam:
            return [self.detalhe.fam]
        return [self.cat.familias[n] for n in self.selecionadas() if n in self.cat.familias]

    def remover(self, confirmar=True):
        fams = self._alvos()
        if not fams:
            return False
        do_sistema = [f['nome'] for f in fams if f['sistema']]
        if do_sistema:
            perguntar(self, nome_app(), 'As fontes do sistema não podem ser removidas.',
                      f'“{do_sistema[0]}” faz parte do sistema. Você pode desativá-la (⇧⌘E).', aviso=True)
            return False
        rot = f'“{fams[0]["nome"]}”' if len(fams) == 1 else plural(len(fams), 'família', 'famílias')
        n_arq = len({a for f in fams for a in f['arquivos']})
        if confirmar and perguntar(self, nome_app(), f'Tem certeza de que deseja remover {rot}?',
                                   f'{plural(n_arq, "arquivo vai", "arquivos vão")} para a Lixeira.',
                                   (('cancelar', 'Cancelar'), ('remover', 'Remover')), 'remover') != 'remover':
            return False
        falhas = []
        for f in fams:
            _, fl = C.remover_familia(f)
            falhas += fl
        if falhas:
            perguntar(self, nome_app(), 'Alguns arquivos não foram para a Lixeira.',
                      '\n'.join(os.path.basename(x) for x in falhas), aviso=True)
        if self.no_detalhe:
            self.voltar()
        self.recarregar()
        return not falhas

    def essenciais(self):
        s = set(ESSENCIAIS)
        s.add(QApplication.font().family())
        s.add(QFontDatabase.systemFont(QFontDatabase.FixedFont).family())
        return s

    def alternar_ativa(self, confirmar=True):
        fams = self._alvos()
        if not fams:
            return
        if fams[0]['desativada']:
            for f in fams:
                C.reativar_familia(f)
        else:
            prot = [f['nome'] for f in fams if f['sistema'] and f['nome'] in self.essenciais()]
            if prot:
                perguntar(self, nome_app(), f'“{prot[0]}” é usada pelo sistema e não pode ser desativada.', aviso=True)
                return
            rot = f'a família “{fams[0]["nome"]}”' if len(fams) == 1 else plural(len(fams), 'família', 'famílias')
            if confirmar and perguntar(self, nome_app(), f'Tem certeza de que deseja desativar {rot}?',
                                       'Os apps deixam de mostrar as fontes desativadas (os abertos, ao reabrir). '
                                       'Elas continuam aqui, em cinza, para ativar quando quiser.',
                                       (('cancelar', 'Cancelar'), ('desativar', 'Desativar')),
                                       'desativar') != 'desativar':
                return
            for f in fams:
                C.desativar_familia(f)
        self.recarregar()

    def mostrar_no_finder(self):
        fams = self._alvos()
        if fams:
            mostrar_no_finder(fams[0]['regular']['arquivo'])

    # ---------- ajustes
    def gravar_cfg_depois(self):
        self.t_cfg.start()

    def gravar_cfg(self):
        d = C.ler_ajustes()
        for k in ('filtro', 'vista', 'tam_grade', 'tam_amostra', 'texto', 'lateral', 'idiomas_abertos'):
            if k in self.cfg:
                d[k] = self.cfg[k]
        d['tamanho'] = [self.width(), self.height()]
        d['divisoes'] = self.sp.sizes()
        C.gravar_ajustes(d)

    def closeEvent(self, e):
        self.gravar_cfg()
        super().closeEvent(e)


# ---------------------------------------------------------------- prévia de um arquivo (clique duplo nos Arquivos)

class Previa(QMainWindow):
    """A janelinha do Mac ao abrir um arquivo de fonte: amostra, estilo e o botão Instalar."""
    instalou = pyqtSignal(list)

    def __init__(self, caminho):
        super().__init__()
        self.caminho = caminho
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAcceptDrops(False)
        self.resize(620, 460)
        try:
            self.rostos = C.ler_arquivo(caminho)
            self.erro = None
        except C.ErroFonte as e:
            self.rostos, self.erro = [], str(e)
        self.fam = None
        if self.rostos:
            r0 = self.rostos[0]
            self.fam = {'nome': r0['familia'], 'rostos': self.rostos, 'regular': r0,
                        'idiomas': sorted({i for r in self.rostos for i in r.get('idiomas', [])}),
                        'desativada': False}
        self.setWindowTitle(self.rostos[0].get('nome_completo') or self.rostos[0]['familia'] if self.rostos
                            else os.path.basename(caminho))
        centro = QWidget()
        centro.setObjectName('centro')
        centro.setAttribute(Qt.WA_StyledBackground, True)
        self.setCentralWidget(centro)
        v = QVBoxLayout(centro)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        topo = QWidget()
        topo.setObjectName('faixa')
        topo.setAttribute(Qt.WA_StyledBackground, True)
        ht = QHBoxLayout(topo)
        ht.setContentsMargins(20, 10, 20, 10)
        self.nome = QLabel(self.rostos[0].get('designer') or self.rostos[0].get('fabricante') or ''
                           if self.rostos else '')
        self.nome.setFont(fonte_ui(12))
        ht.addWidget(self.nome, 1)
        self.b_estilo = QToolButton()
        self.b_estilo.setObjectName('estilo')
        self.b_estilo.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        for r in self.rostos:
            m.addAction(r['estilo'], lambda r=r: self.escolher(r))
        self.b_estilo.setMenu(m)
        self.b_estilo.setVisible(len(self.rostos) > 1)
        ht.addWidget(self.b_estilo)
        v.addWidget(topo)
        self.amostra = Amostra()
        self.amostra.setObjectName('amostra')
        self.amostra.setAttribute(Qt.WA_StyledBackground, True)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(self.amostra)
        v.addWidget(sa, 1)
        rod = QWidget()
        rod.setObjectName('rodape')
        rod.setAttribute(Qt.WA_StyledBackground, True)
        hr = QHBoxLayout(rod)
        hr.setContentsMargins(20, 10, 16, 10)
        self.estado = QLabel('')
        self.estado.setFont(fonte_ui(12))
        hr.addWidget(self.estado, 1)
        self.b_instalar = QPushButton('Instalar')
        self.b_instalar.setObjectName('instalar')
        self.b_instalar.setDefault(True)
        self.b_instalar.clicked.connect(self.instalar)
        hr.addWidget(self.b_instalar)
        v.addWidget(rod)
        self._aparencia()
        if self.rostos:
            self.escolher(self.rostos[0])
        self._estado()

    def _aparencia(self):
        c = cores()
        self.setPalette(paleta())
        self.setStyleSheet(f"""
            Previa, QWidget#centro {{ background: {css(c['fundo'])}; }}
            QWidget#centro QLabel {{ background: transparent; color: {css(c['texto'])}; }}
            QWidget#faixa {{ background: {css(c['barra'])}; border-bottom: 1px solid {css(c['linha'])}; }}
            QWidget#rodape {{ background: {css(c['barra'])}; border-top: 1px solid {css(c['linha'])}; }}
            QScrollArea, QWidget#amostra {{ background: {css(c['fundo'])}; border: none; }}
            QToolButton#estilo {{ background: {css(c['campo'])}; border: none; border-radius: 6px;
                padding: 4px 10px; font-size: 13px; }}
            QToolButton::menu-indicator {{ image: none; width: 0; }}
            QPushButton#instalar {{ background: {css(AZUL)}; color: white; border: none; border-radius: 6px;
                padding: 5px 22px; font-size: 13px; font-weight: 600; }}
            QPushButton#instalar:disabled {{ background: {css(c['campo'])}; color: {css(c['sub'])}; }}
        """)
        self.estado.setStyleSheet(f'color: {css(c["sub"])};')
        self.nome.setStyleSheet(f'color: {css(c["sub"])};')

    def escolher(self, r):
        self.b_estilo.setText(r['estilo'] + '  ▾')
        self.amostra.definir(self.fam, r, 40)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.b_instalar.isEnabled():
            self.instalar()
            return
        if e.key() == Qt.Key_Escape or (e.key() == Qt.Key_W and e.modifiers() & Qt.ControlModifier):
            self.close()
            return
        super().keyPressEvent(e)

    def ja_instalada(self):
        if C.e_do_usuario(self.caminho):
            return True
        cat = C.Catalogo().carregar()
        return bool(self.rostos) and all(any(
            x.get('postscript') == r.get('postscript') and x.get('usuario') for x in cat.rostos) for r in self.rostos)

    def _estado(self):
        if self.erro:
            self.estado.setText(f'Fonte inválida: {self.erro}')
            self.b_instalar.setEnabled(False)
            return
        inst = self.ja_instalada()
        self.estado.setText(f'{plural(len(self.rostos), "estilo", "estilos")} · '
                            f'{self.rostos[0].get("tipo", "")} · {"Instalada" if inst else "Não instalada"}')
        self.b_instalar.setEnabled(not inst)
        self.b_instalar.setText('Instalada' if inst else 'Instalar')

    def instalar(self):
        j = JANELA[0] if JANELA else None
        feitos = j.instalar([self.caminho]) if j else instalar_arquivos(self, [self.caminho])
        if feitos:
            self.instalou.emit(feitos)
            self.estado.setText('Instalada em Minhas Fontes')
            self.b_instalar.setEnabled(False)
            self.b_instalar.setText('Instalada')
        return feitos


JANELA = []
PREVIAS = []


def janela_principal(cat=None):
    if not JANELA:
        JANELA.append(Janela(cat))
    return JANELA[0]


def abrir_previa(caminho):
    w = Previa(caminho)
    w.show()
    w.raise_()
    w.activateWindow()
    PREVIAS[:] = [x for x in PREVIAS if x.isVisible()] + [w]
    return w


def servidor():
    return os.environ.get('MACBOOK_FONTES_SERVIDOR') or f'{APP_ID}-{os.getuid()}'


def main():
    if '--version' in sys.argv:
        print(f'{APP_ID} {__version__}')
        return
    arqs = [os.path.abspath(a) for a in sys.argv[1:] if not a.startswith('-') and os.path.isfile(a)]
    if any(a.startswith('file://') for a in sys.argv[1:]):
        arqs += [QUrl(a).toLocalFile() for a in sys.argv[1:] if a.startswith('file://')]
    pedido = {'arquivos': arqs, 'instalar': '--instalar' in sys.argv}
    # --familia NOME [--vista amostra|repertorio|personalizado|informacoes]: abre direto a família (capturas, atalhos)
    for chave in ('--familia', '--vista'):
        if chave in sys.argv[:-1]:
            pedido[chave[2:]] = sys.argv[sys.argv.index(chave) + 1]
            arqs[:] = [a for a in arqs if a != os.path.abspath(pedido[chave[2:]])]
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    s = QLocalSocket()
    s.connectToServer(servidor())
    if s.waitForConnected(300):
        s.write(json.dumps(pedido).encode() + b'\n')
        s.waitForBytesWritten(1000)
        s.disconnectFromServer()
        return
    QLocalServer.removeServer(servidor())
    srv = QLocalServer()
    srv.listen(servidor())
    app.setApplicationName(nome_app())
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(QIcon.fromTheme(APP_ID, QIcon.fromTheme('preferences-desktop-font')))
    app.setPalette(paleta())
    if macmenu:
        macmenu.instalar(app)

    def atender(p):
        fs = p.get('arquivos') or []
        if fs and p.get('instalar'):
            j = janela_principal()
            j.show()
            j.instalar(fs)
            return
        if fs:
            for f in fs:
                abrir_previa(f)
            return
        j = janela_principal()
        j.show()
        j.raise_()
        j.activateWindow()
        if p.get('familia'):
            vistas = ['amostra', 'repertorio', 'personalizado', 'informacoes']
            v = C.sem_acento(p.get('vista', 'amostra').lower())
            vista = vistas.index(v) if v in vistas else 0

            def abrir():
                if j.cat is None or not j.cat.familias:
                    QTimer.singleShot(100, abrir)
                    return
                j.abrir_familia(p['familia'], vista)
            QTimer.singleShot(60, abrir)

    def chegou():
        c = srv.nextPendingConnection()

        def ler():
            if c.canReadLine():
                try:
                    atender(json.loads(bytes(c.readLine()).decode()))
                except ValueError:
                    atender({})
        c.readyRead.connect(ler)
        if c.bytesAvailable():
            ler()
    srv.newConnection.connect(chegou)
    app._srv = srv
    atender(pedido)
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
