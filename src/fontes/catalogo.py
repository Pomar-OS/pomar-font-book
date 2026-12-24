"""Catálogo de fontes do Fontes (o Catálogo de Fontes do macOS), sem Qt: ler, instalar, remover, desativar.

- Leitura própria das tabelas sfnt (name, OS/2, head, post, maxp, cmap) de .ttf, .otf, .ttc e .woff; .woff2 pelo
  fontTools, se houver (senão, pelo fc-scan). Só lê o índice e as tabelas pequenas: rápido mesmo com CJK de 20 MB.
- Fontes do usuário: $XDG_DATA_HOME/fonts (~/.local/share/fonts) e ~/.fonts. As outras pastas são do sistema e
  nunca são alteradas.
- Instalar: valida, avisa de duplicadas, copia para ~/.local/share/fonts e roda fc-cache.
- Remover: só fontes do usuário, e sempre para a Lixeira (kioclient5 ou gio trash); nada é apagado de vez.
- Desativar: <rejectfont> no ~/.config/fontconfig/conf.d/90-pomar-fontes-desativadas.conf (por arquivo).
- Coleções e ajustes em ~/.config/macbook-fontes.json; cache das leituras em ~/.cache/pomar/fontes.

Ambiente (testes): POMAR_FONTES_SISTEMA (pastas do sistema, separadas por ':'), XDG_DATA_HOME, XDG_CONFIG_HOME,
XDG_CACHE_HOME e HOME.
"""
import io
import json
import os
import shutil
import struct
import subprocess
import unicodedata
import zlib
from xml.sax.saxutils import escape

EXTENSOES = ('.ttf', '.otf', '.ttc', '.otc', '.woff', '.woff2')
PASTAS_SISTEMA = ('/usr/share/fonts', '/usr/local/share/fonts', '/var/lib/defoma/fontconfig.d')
CONF_NOME = '90-pomar-fontes-desativadas.conf'
VERSAO_CACHE = 4

# Idiomas da barra lateral: (código, nome, caracteres que a fonte precisa ter). A ordem é a da barra lateral.
IDIOMAS = [
    ('pt', 'Português', 'abcçdefghijlmnopqrstuvxzáàâãéêíóôõúÁÀÂÃÇÉÊÍÓÔÕÚ'),
    ('en', 'Inglês', 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'),
    ('es', 'Espanhol', 'abcdefghijklmnñopqrstuvwxyzáéíóúüÑ¿¡'),
    ('fr', 'Francês', 'abcdefghijklmnopqrstuvwxyzàâæçéèêëîïôœùûüÿ'),
    ('de', 'Alemão', 'abcdefghijklmnopqrstuvwxyzäöüßÄÖÜ'),
    ('el', 'Grego', 'αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔ'),
    ('ru', 'Russo', 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГ'),
    ('he', 'Hebraico', 'אבגדהוזחטיכלמנסעפצקרשת'),
    ('ar', 'Árabe', 'ابتثجحخدذرزسشصضطظعغفقكلمنهوي'),
    ('hi', 'Hindi', 'अआइईउऊएऐओऔकखगघचछजझटठडढ'),
    ('th', 'Tailandês', 'กขคงจฉชซญดตถทธนบปผพฟมยรลวศสหอ'),
    ('zh', 'Chinês', '的一是不了人我在有他这中大来上国个到说们'),
    ('ja', 'Japonês', 'あいうえおかきくけこアイウエオカキクケコ日本語'),
    ('ko', 'Coreano', '가나다라마바사아자차카타파하한국어'),
]
NOME_IDIOMA = {c: n for c, n, _ in IDIOMAS}
_IDIOMA_CPS = [(c, {ord(x) for x in s}) for c, _, s in IDIOMAS]

# nameID → chave do registro
NOMES = {0: 'copyright', 1: 'familia1', 2: 'estilo1', 3: 'id_unico', 4: 'nome_completo', 5: 'versao',
         6: 'postscript', 7: 'marca', 8: 'fabricante', 9: 'designer', 10: 'descricao', 11: 'url_fabricante',
         12: 'url_designer', 13: 'licenca', 14: 'url_licenca', 16: 'familia16', 17: 'estilo17', 19: 'amostra'}


# ---------------------------------------------------------------- pastas

def home():
    return os.environ.get('HOME') or os.path.expanduser('~')


def pasta_usuario():
    """Onde o Fontes instala: $XDG_DATA_HOME/fonts (~/.local/share/fonts)."""
    return os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(home(), '.local', 'share'), 'fonts')


def pastas_usuario():
    return [pasta_usuario(), os.path.join(home(), '.fonts')]


def pastas_sistema():
    v = os.environ.get('POMAR_FONTES_SISTEMA')
    return [p for p in v.split(':') if p] if v is not None else list(PASTAS_SISTEMA)


def config_dir():
    return os.environ.get('XDG_CONFIG_HOME') or os.path.join(home(), '.config')


def arquivo_conf():
    return os.path.join(config_dir(), 'fontconfig', 'conf.d', CONF_NOME)


def arquivo_ajustes():
    return os.path.join(config_dir(), 'macbook-fontes.json')


def arquivo_cache():
    base = os.environ.get('XDG_CACHE_HOME') or os.path.join(home(), '.cache')
    return os.path.join(base, 'pomar', 'fontes', 'catalogo.json')


def e_do_usuario(caminho):
    c = os.path.realpath(caminho)
    for p in pastas_usuario():
        p = os.path.realpath(p)
        if c == p or c.startswith(p.rstrip('/') + '/'):
            return True
    return False


# ---------------------------------------------------------------- leitura sfnt

class ErroFonte(Exception):
    pass


def _u16(b, o):
    return struct.unpack_from('>H', b, o)[0]


def _i16(b, o):
    return struct.unpack_from('>h', b, o)[0]


def _u32(b, o):
    return struct.unpack_from('>I', b, o)[0]


class Sfnt:
    """Um rosto (face) de um arquivo sfnt/woff. tabela(tag) devolve os bytes (descomprimidos no woff)."""

    def __init__(self, f, base=0, woff=False):
        self.f = f
        self.tabelas = {}
        self.woff = woff
        f.seek(base)
        cab = f.read(44 if woff else 12)
        if woff:
            if len(cab) < 44:
                raise ErroFonte('WOFF truncado')
            self.sabor = cab[4:8]
            n = _u16(cab, 12)
            d = f.read(20 * n)
            for i in range(n):
                tag, off, comp, orig, _ = struct.unpack_from('>4sIIII', d, 20 * i)
                self.tabelas[tag.decode('latin-1')] = (off, comp, orig)
        else:
            if len(cab) < 12:
                raise ErroFonte('arquivo curto demais')
            self.sabor = cab[0:4]
            if self.sabor not in (b'\x00\x01\x00\x00', b'OTTO', b'true', b'typ1'):
                raise ErroFonte('não é uma fonte TrueType/OpenType')
            n = _u16(cab, 4)
            if not 0 < n < 200:
                raise ErroFonte('índice de tabelas inválido')
            d = f.read(16 * n)
            if len(d) < 16 * n:
                raise ErroFonte('índice de tabelas truncado')
            for i in range(n):
                tag, _, off, tam = struct.unpack_from('>4sIII', d, 16 * i)
                self.tabelas[tag.decode('latin-1')] = (off, tam, tam)

    def tem(self, tag):
        return tag in self.tabelas

    def tabela(self, tag, limite=None):
        if tag not in self.tabelas:
            return None
        off, comp, orig = self.tabelas[tag]
        if limite and comp == orig:
            comp = min(comp, limite)
        self.f.seek(off)
        b = self.f.read(comp)
        if len(b) < comp:
            raise ErroFonte(f'tabela {tag} truncada')
        if self.woff and comp < orig:
            b = zlib.decompress(b)
        return b


def _decodificar(plat, enc, raw):
    if plat == 0 or (plat == 3 and enc in (0, 1, 10)):
        return raw.decode('utf-16-be', 'replace')
    if plat == 1 and enc == 0:
        return raw.decode('mac_roman', 'replace')
    return None


def ler_nomes(b):
    """Tabela name → {nameID: texto}, preferindo pt-BR, depois inglês (EUA), depois o que houver."""
    if not b or len(b) < 6:
        return {}
    n, base = _u16(b, 2), _u16(b, 4)
    melhor = {}
    for i in range(n):
        o = 6 + 12 * i
        if o + 12 > len(b):
            break
        plat, enc, lang, nid, tam, off = struct.unpack_from('>HHHHHH', b, o)
        if nid not in NOMES:
            continue
        raw = b[base + off: base + off + tam]
        t = _decodificar(plat, enc, raw)
        if t is None:
            continue
        t = t.replace('\x00', '').strip()
        if not t:
            continue
        nota = {(3, 0x0416): 0, (3, 0x0816): 1, (3, 0x0409): 2, (1, 0): 4, (0, 0): 4}.get((plat, lang), 3 if plat == 3
                                                                                         else 5)
        if nid not in melhor or nota < melhor[nid][0]:
            melhor[nid] = (nota, t)
    return {k: v[1] for k, v in melhor.items()}


def ler_cmap(b):
    """Tabela cmap → conjunto de pontos de código com glifo."""
    if not b or len(b) < 4:
        return set()
    n = _u16(b, 2)
    subs = {}
    for i in range(n):
        plat, enc, off = struct.unpack_from('>HHI', b, 4 + 8 * i)
        if off + 2 <= len(b):
            subs[(plat, enc)] = off
    for chave in ((3, 10), (0, 6), (0, 4), (3, 1), (0, 3), (0, 2), (0, 1), (0, 0), (3, 0), (1, 0)):
        if chave not in subs:
            continue
        off = subs[chave]
        fmt = _u16(b, off)
        try:
            if fmt == 12 or fmt == 13:
                ng = _u32(b, off + 12)
                cps = set()
                for g in range(ng):
                    ini, fim, gid = struct.unpack_from('>III', b, off + 16 + 12 * g)
                    if fim - ini > 0x110000:
                        continue
                    if gid or fmt == 13 or ini != fim:
                        cps.update(range(ini, fim + 1))
                return cps
            if fmt == 4:
                seg = _u16(b, off + 6) // 2
                fins = off + 14
                inis = fins + 2 * seg + 2
                deltas = inis + 2 * seg
                ranges = deltas + 2 * seg
                cps = set()
                for s in range(seg):
                    fim, ini = _u16(b, fins + 2 * s), _u16(b, inis + 2 * s)
                    delta, ro = _u16(b, deltas + 2 * s), _u16(b, ranges + 2 * s)
                    if ini == 0xFFFF:
                        continue
                    if ro == 0:
                        cps.update(c for c in range(ini, fim + 1) if (c + delta) & 0xFFFF)
                    else:
                        for c in range(ini, fim + 1):
                            p = ranges + 2 * s + ro + 2 * (c - ini)
                            if p + 2 <= len(b) and _u16(b, p):
                                cps.add(c)
                return cps
            if fmt == 6:
                prim, cont = _u16(b, off + 6), _u16(b, off + 8)
                return {prim + i for i in range(cont) if _u16(b, off + 10 + 2 * i)}
            if fmt == 0:
                cps = {i for i in range(256) if b[off + 6 + i]}
                if chave == (1, 0):   # Mac Roman: converte para Unicode
                    cps = {ord(bytes([c]).decode('mac_roman')) for c in cps}
                return cps
        except (struct.error, IndexError):
            continue
    return set()


def idiomas_de(cps):
    return [c for c, req in _IDIOMA_CPS if req <= cps]


def _rosto(sf, caminho, indice, tamanho_arq, tipo_arq):
    nomes = ler_nomes(sf.tabela('name'))
    if not nomes.get(1) and not nomes.get(16) and not nomes.get(4):
        raise ErroFonte('fonte sem nome')
    r = {'arquivo': caminho, 'indice': indice}
    for nid, k in NOMES.items():
        if nid in nomes:
            r[k] = nomes[nid]
    r['familia'] = nomes.get(16) or nomes.get(1) or nomes.get(4)
    r['estilo'] = nomes.get(17) or nomes.get(2) or 'Regular'
    os2 = sf.tabela('OS/2', 80)
    r['peso'], r['italico'], r['negrito'] = 400, False, False
    if os2 and len(os2) >= 64:
        r['peso'] = _u16(os2, 4) or 400
        fs = _u16(os2, 62)
        r['italico'], r['negrito'] = bool(fs & 1), bool(fs & 32)
        r['incorporacao'] = _u16(os2, 8)
        r['largura'] = _u16(os2, 6) or 5
    head = sf.tabela('head', 54)
    if head and len(head) >= 46:
        ms = _u16(head, 44)
        r['negrito'] = r['negrito'] or bool(ms & 1)
        r['italico'] = r['italico'] or bool(ms & 2)
    post = sf.tabela('post', 32)
    if post and len(post) >= 16:
        r['mono'] = bool(_u32(post, 12))
        if struct.unpack_from('>i', post, 4)[0] != 0:
            r['italico'] = True
    maxp = sf.tabela('maxp', 6)
    r['glifos'] = _u16(maxp, 4) if maxp and len(maxp) >= 6 else 0
    cps = ler_cmap(sf.tabela('cmap'))
    r['caracteres'] = len(cps)
    r['idiomas'] = idiomas_de(cps)
    cff = sf.tem('CFF ') or sf.tem('CFF2')
    if tipo_arq == 'ttc':
        r['tipo'] = 'Coleção OpenType' if cff else 'Coleção TrueType'
    elif tipo_arq == 'woff':
        r['tipo'] = 'Fonte Web (WOFF)'
    elif tipo_arq == 'woff2':
        r['tipo'] = 'Fonte Web (WOFF2)'
    else:
        r['tipo'] = 'OpenType PostScript' if cff else ('OpenType' if sf.tem('GSUB') or sf.tem('GPOS') else 'TrueType')
    r['variavel'] = sf.tem('fvar')
    r['cor'] = sf.tem('COLR') or sf.tem('CBDT') or sf.tem('sbix') or sf.tem('SVG ')
    r['tamanho'] = tamanho_arq
    return r


def _abrir_woff2(caminho):
    """WOFF2 → sfnt em memória, pelo fontTools (se houver)."""
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return None
    out = io.BytesIO()
    ft = TTFont(caminho, lazy=False)
    ft.flavor = None
    ft.save(out)
    out.seek(0)
    return out


def woff_para_sfnt(caminho):
    """WOFF 1 → bytes de um .ttf/.otf comum (as tabelas descomprimidas, sem fontTools)."""
    with open(caminho, 'rb') as f:
        sf = Sfnt(f, 0, woff=True)
        tabs = {t: sf.tabela(t) for t in sf.tabelas}
    tags = sorted(tabs)
    n = len(tags)
    es = max(i for i in range(n + 1) if 2 ** i <= n)
    cab = struct.pack('>4sHHHH', sf.sabor, n, 16 * 2 ** es, es, 16 * n - 16 * 2 ** es)
    off = 12 + 16 * n
    dir_, dados = b'', b''
    for t in tags:
        b = tabs[t]
        pad = b + b'\0' * (-len(b) % 4)
        soma = sum(struct.unpack('>%dI' % (len(pad) // 4), pad)) & 0xFFFFFFFF
        dir_ += struct.pack('>4sIII', t.encode('latin-1'), soma, off + len(dados), len(b))
        dados += pad
    return cab + dir_ + dados


def sfnt_de(caminho):
    """Bytes sfnt de uma fonte web (.woff, ou .woff2 com fontTools); None para as outras ou se não der."""
    try:
        with open(caminho, 'rb') as f:
            tag = f.read(4)
        if tag == b'wOFF':
            return woff_para_sfnt(caminho)
        if tag == b'wOF2':
            mem = _abrir_woff2(caminho)
            return mem.getvalue() if mem else None
    except (OSError, ErroFonte, struct.error, zlib.error, Exception):
        return None
    return None


def _woff2_por_fcscan(caminho, tamanho):
    """Sem fontTools: o mínimo do .woff2 pelo fc-scan (o FreeType do Ubuntu lê WOFF2)."""
    try:
        s = subprocess.run(['fc-scan', '--format', '%{family[0]}\t%{style[0]}\t%{fullname[0]}\t%{postscriptname}\t'
                            '%{weight}\t%{slant}\n', caminho], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        s = ''
    rostos = []
    for i, linha in enumerate(x for x in s.splitlines() if x.strip()):
        p = (linha.split('\t') + [''] * 6)[:6]
        if not p[0]:
            continue
        rostos.append({'arquivo': caminho, 'indice': i, 'familia': p[0], 'estilo': p[1] or 'Regular',
                       'nome_completo': p[2], 'postscript': p[3], 'peso': 400, 'italico': p[5] not in ('', '0'),
                       'negrito': p[4].isdigit() and int(p[4]) >= 200, 'glifos': 0, 'caracteres': 0,
                       'idiomas': [], 'tipo': 'Fonte Web (WOFF2)', 'tamanho': tamanho})
    if not rostos:
        raise ErroFonte('WOFF2 ilegível (instale o python3-fonttools)')
    return rostos


def ler_arquivo(caminho):
    """Todos os rostos de um arquivo de fonte (lista de dicionários). Levanta ErroFonte se não for fonte."""
    try:
        tamanho = os.path.getsize(caminho)
        f = open(caminho, 'rb')
    except OSError as e:
        raise ErroFonte(f'não abre: {e.strerror or e}')
    with f:
        tag = f.read(4)
        try:
            if tag == b'ttcf':
                f.seek(8)
                n = _u32(f.read(4), 0)
                if not 0 < n < 512:
                    raise ErroFonte('coleção inválida')
                offs = struct.unpack('>%dI' % n, f.read(4 * n))
                return [_rosto(Sfnt(f, o), caminho, i, tamanho, 'ttc') for i, o in enumerate(offs)]
            if tag == b'wOFF':
                return [_rosto(Sfnt(f, 0, woff=True), caminho, 0, tamanho, 'woff')]
            if tag == b'wOF2':
                try:
                    mem = _abrir_woff2(caminho)
                except Exception as e:   # fontTools recusou: arquivo quebrado
                    raise ErroFonte(f'WOFF2 inválido: {e}')
                if mem is None:
                    return _woff2_por_fcscan(caminho, tamanho)
                return [_rosto(Sfnt(mem, 0), caminho, 0, tamanho, 'woff2')]
            return [_rosto(Sfnt(f, 0), caminho, 0, tamanho, 'ttf')]
        except (struct.error, zlib.error, IndexError) as e:
            raise ErroFonte(f'arquivo corrompido ({e})')


def repertorio(rosto):
    """Pontos de código do rosto, em ordem (para a vista Repertório)."""
    caminho, indice = rosto['arquivo'], rosto.get('indice', 0)
    try:
        with open(caminho, 'rb') as f:
            tag = f.read(4)
            if tag == b'ttcf':
                f.seek(12 + 4 * indice)
                sf = Sfnt(f, _u32(f.read(4), 0))
            elif tag == b'wOFF':
                sf = Sfnt(f, 0, woff=True)
            elif tag == b'wOF2':
                mem = _abrir_woff2(caminho)
                if mem is None:
                    return []
                sf = Sfnt(mem, 0)
            else:
                sf = Sfnt(f, 0)
            cps = ler_cmap(sf.tabela('cmap'))
    except (OSError, ErroFonte, struct.error, zlib.error, Exception):
        return []
    # sem os de controle e os invisíveis
    return sorted(c for c in cps if c >= 0x20 and not 0x7F <= c < 0xA0 and unicodedata.category(chr(c)) not in
                  ('Cc', 'Cs', 'Co'))


def nome_caractere(cp):
    try:
        return unicodedata.name(chr(cp))
    except ValueError:
        return ''


# ---------------------------------------------------------------- catálogo

def _arquivos(pastas):
    vistos = set()
    for base in pastas:
        if not os.path.isdir(base):
            continue
        for raiz, dirs, nomes in os.walk(base, followlinks=True):
            dirs.sort()
            for n in sorted(nomes):
                if n.lower().endswith(EXTENSOES):
                    p = os.path.join(raiz, n)
                    rp = os.path.realpath(p)
                    if rp not in vistos:
                        vistos.add(rp)
                        yield p


class Catalogo:
    """Rostos agrupados em famílias. familias: {nome: Familia-dict}. Usa cache por (caminho, mtime, tamanho)."""

    def __init__(self, usar_cache=True):
        self.usar_cache = usar_cache
        self.rostos = []
        self.familias = {}
        self.erros = {}

    def carregar(self):
        cache = {}
        arq = arquivo_cache()
        if self.usar_cache:
            try:
                with open(arq) as f:
                    d = json.load(f)
                if d.get('versao') == VERSAO_CACHE:
                    cache = d.get('arquivos', {})
            except (OSError, ValueError):
                pass
        novo, rostos, self.erros = {}, [], {}
        desativados = set(arquivos_desativados())
        for usuario, pastas in ((True, pastas_usuario()), (False, pastas_sistema())):
            for p in _arquivos(pastas):
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                chave = f'{st.st_mtime_ns}:{st.st_size}'
                c = cache.get(p)
                if c and c.get('chave') == chave:
                    lst = c['rostos']
                else:
                    try:
                        lst = ler_arquivo(p)
                    except ErroFonte as e:
                        self.erros[p] = str(e)
                        lst = []
                novo[p] = {'chave': chave, 'rostos': lst}
                for r in lst:
                    r = dict(r)
                    r['usuario'] = usuario and e_do_usuario(p)
                    r['desativada'] = p in desativados or os.path.realpath(p) in desativados
                    rostos.append(r)
        if self.usar_cache:
            try:
                os.makedirs(os.path.dirname(arq), exist_ok=True)
                tmp = arq + '.tmp'
                with open(tmp, 'w') as f:
                    json.dump({'versao': VERSAO_CACHE, 'arquivos': novo}, f)
                os.replace(tmp, arq)
            except OSError:
                pass
        self.rostos = rostos
        self._agrupar()
        return self

    def _agrupar(self):
        fams = {}
        for r in self.rostos:
            f = fams.setdefault(r['familia'], {'nome': r['familia'], 'rostos': []})
            f['rostos'].append(r)
        for f in fams.values():
            rs = f['rostos']
            rs.sort(key=lambda r: (abs(r.get('largura', 5) - 5), r.get('largura', 5), r.get('peso', 400),
                                   r.get('italico', False), r['estilo']))
            f['regular'] = min(rs, key=lambda r: (abs(r.get('largura', 5) - 5), r.get('italico', False),
                                                  abs(r.get('peso', 400) - 400)))
            f['usuario'] = any(r['usuario'] for r in rs)
            f['sistema'] = any(not r['usuario'] for r in rs)
            f['desativada'] = all(r['desativada'] for r in rs)
            f['idiomas'] = sorted({i for r in rs for i in r.get('idiomas', [])},
                                  key=lambda c: [x[0] for x in IDIOMAS].index(c))
            f['arquivos'] = sorted({r['arquivo'] for r in rs})
        self.familias = dict(sorted(fams.items(), key=lambda kv: kv[0].lower().lstrip('.')))

    def nomes(self, filtro='todas', colecao=None, busca=''):
        """Famílias de uma fonte da barra lateral: todas, usuario, sistema, idioma:pt, colecao (lista de nomes)."""
        busca = sem_acento(busca.strip().lower())
        res = []
        for n, f in self.familias.items():
            if filtro == 'usuario' and not f['usuario']:
                continue
            if filtro == 'sistema' and not f['sistema']:
                continue
            if filtro.startswith('idioma:') and filtro[7:] not in f['idiomas']:
                continue
            if colecao is not None and n not in colecao:
                continue
            if busca and busca not in sem_acento(n.lower()) and not any(
                    busca in sem_acento((r.get('postscript') or '').lower()) for r in f['rostos']):
                continue
            res.append(n)
        return res

    def duplicadas(self, rostos_novos):
        """[(rosto_novo, rosto_existente)] com o mesmo nome PostScript (ou família + estilo)."""
        por_ps, por_nome = {}, {}
        for r in self.rostos:
            if r.get('postscript'):
                por_ps.setdefault(r['postscript'], r)
            por_nome.setdefault((r['familia'].lower(), r['estilo'].lower()), r)
        res = []
        for n in rostos_novos:
            e = por_ps.get(n.get('postscript')) if n.get('postscript') else None
            e = e or por_nome.get((n['familia'].lower(), n['estilo'].lower()))
            if e and os.path.realpath(e['arquivo']) != os.path.realpath(n['arquivo']):
                res.append((n, e))
        return res


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


# ---------------------------------------------------------------- comandos externos (os testes trocam `rodar`)

def rodar(args, timeout=120):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).returncode
    except (OSError, subprocess.SubprocessError):
        return 127


def tem(programa):
    return shutil.which(programa) is not None


def atualizar_cache_fontes():
    """fc-cache da pasta do usuário (rápido: não refaz as do sistema)."""
    os.makedirs(pasta_usuario(), exist_ok=True)
    return rodar(['fc-cache', '-f', pasta_usuario()]) == 0


def para_lixeira(caminho):
    """Manda para a Lixeira pelo kioclient5 (sessão KDE) ou pelo gio. Nunca apaga de vez."""
    caminho = os.path.abspath(caminho)
    tentativas = []
    if tem('kioclient5') and (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        tentativas.append(['kioclient5', '--noninteractive', 'move', caminho, 'trash:/'])
    if tem('gio'):
        tentativas.append(['gio', 'trash', caminho])
    for t in tentativas:
        rodar(t)
        if not os.path.lexists(caminho):
            return True
    return False


# ---------------------------------------------------------------- instalar e remover

def validar(caminho):
    """(rostos, None) se a fonte é boa; ([], motivo) se não. Usa o fontTools quando houver (lê todas as tabelas)."""
    if not caminho.lower().endswith(EXTENSOES):
        return [], 'formato não suportado (use .ttf, .otf, .ttc, .woff ou .woff2)'
    try:
        rostos = ler_arquivo(caminho)
    except ErroFonte as e:
        return [], str(e)
    if not rostos:
        return [], 'nenhum rosto de fonte no arquivo'
    try:
        from fontTools.ttLib import TTCollection, TTFont
    except ImportError:
        return rostos, None
    try:
        fts = TTCollection(caminho).fonts if caminho.lower().endswith(('.ttc', '.otc')) else [TTFont(caminho)]
        for ft in fts:
            for tag in ('cmap', 'name', 'head', 'maxp'):
                if tag in ft:
                    ft[tag]   # decodifica: estoura se a tabela estiver quebrada
            if 'glyf' not in ft and 'CFF ' not in ft and 'CFF2' not in ft and 'CBDT' not in ft and 'sbix' not in ft:
                return [], 'fonte sem contornos de glifos'
    except Exception as e:   # o fontTools não tem uma exceção única
        return [], f'fonte inválida ({e.__class__.__name__}: {e})'
    return rostos, None


def _destino_livre(nome):
    os.makedirs(pasta_usuario(), exist_ok=True)
    base, ext = os.path.splitext(nome)
    d = os.path.join(pasta_usuario(), nome)
    i = 2
    while os.path.exists(d):
        d = os.path.join(pasta_usuario(), f'{base} {i}{ext}')
        i += 1
    return d


def instalar_arquivo(caminho, substituir=None):
    """Copia a fonte para ~/.local/share/fonts (WOFF2 vira .ttf/.otf se houver fontTools). substituir: arquivos
    antigos do usuário que vão para a Lixeira antes. WOFF vira .ttf/.otf (WOFF2 também, com fontTools). Devolve o caminho instalado. Não roda o fc-cache."""
    for velho in substituir or []:
        if e_do_usuario(velho) and os.path.exists(velho):
            if not para_lixeira(velho):
                raise OSError(f'não consegui mandar {os.path.basename(velho)} para a Lixeira')
    nome = os.path.basename(caminho)
    if nome.lower().endswith(('.woff', '.woff2')):   # fonte web vira .ttf/.otf: todos os apps leem
        dados = sfnt_de(caminho)
        if dados:
            ext = '.otf' if dados[:4] == b'OTTO' else '.ttf'
            d = _destino_livre(os.path.splitext(nome)[0] + ext)
            with open(d, 'wb') as f:
                f.write(dados)
            os.chmod(d, 0o644)
            return d
    d = _destino_livre(nome)
    shutil.copyfile(caminho, d)
    os.chmod(d, 0o644)
    return d


def remover_familia(fam):
    """Manda para a Lixeira os arquivos de uma família do usuário. Recusa se algum arquivo for do sistema.
    Devolve (removidos, falhas)."""
    arquivos = sorted({r['arquivo'] for r in fam['rostos']})
    sistema = [a for a in arquivos if not e_do_usuario(a)]
    if sistema:
        raise PermissionError('fontes do sistema não podem ser removidas')
    ok, falhas = [], []
    for a in arquivos:
        (ok if para_lixeira(a) else falhas).append(a)
    if ok:
        reativar_arquivos(ok)
        atualizar_cache_fontes()
    return ok, falhas


# ---------------------------------------------------------------- desativar (fontconfig rejectfont)

def arquivos_desativados():
    try:
        import xml.etree.ElementTree as ET
        raiz = ET.parse(arquivo_conf()).getroot()
    except (OSError, Exception):
        return []
    return [g.text for g in raiz.iter('glob') if g.text]


def _gravar_desativados(lista):
    arq = arquivo_conf()
    lista = sorted(set(lista))
    if not lista:
        if os.path.exists(arq):
            os.remove(arq)
        return
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    linhas = ['<?xml version="1.0"?>', '<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">',
              '<!-- Fontes desativadas no app Fontes (macbook-fontes). Gerado pelo app: edite por lá. -->',
              '<fontconfig>', '  <selectfont>', '    <rejectfont>']
    linhas += [f'      <glob>{escape(p)}</glob>' for p in lista]
    linhas += ['    </rejectfont>', '  </selectfont>', '</fontconfig>', '']
    tmp = arq + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('\n'.join(linhas))
    os.replace(tmp, arq)


def desativar_arquivos(arquivos):
    _gravar_desativados(arquivos_desativados() + list(arquivos))


def reativar_arquivos(arquivos):
    fora = set(arquivos) | {os.path.realpath(a) for a in arquivos}
    _gravar_desativados([a for a in arquivos_desativados() if a not in fora])


def desativar_familia(fam):
    desativar_arquivos(r['arquivo'] for r in fam['rostos'])


def reativar_familia(fam):
    reativar_arquivos([r['arquivo'] for r in fam['rostos']])


# ---------------------------------------------------------------- ajustes e coleções

def ler_ajustes():
    try:
        with open(arquivo_ajustes()) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_ajustes(d):
    arq = arquivo_ajustes()
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    tmp = arq + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, arq)


class Colecoes:
    """Coleções do usuário: lista ordenada de {'nome', 'familias'} dentro do macbook-fontes.json."""

    def __init__(self):
        self.lista = [c for c in ler_ajustes().get('colecoes', []) if isinstance(c, dict) and c.get('nome')]

    def gravar(self):
        d = ler_ajustes()
        d['colecoes'] = self.lista
        gravar_ajustes(d)

    def nomes(self):
        return [c['nome'] for c in self.lista]

    def get(self, nome):
        return next((c for c in self.lista if c['nome'] == nome), None)

    def nome_livre(self, base='Coleção sem Título'):
        n, i = base, 2
        while self.get(n):
            n, i = f'{base} {i}', i + 1
        return n

    def criar(self, nome=None, familias=()):
        nome = (nome or '').strip() or self.nome_livre()
        if self.get(nome):
            nome = self.nome_livre(nome)
        self.lista.append({'nome': nome, 'familias': list(dict.fromkeys(familias))})
        self.gravar()
        return nome

    def renomear(self, velho, novo):
        novo = novo.strip()
        c = self.get(velho)
        if not c or not novo or (novo != velho and self.get(novo)):
            return False
        c['nome'] = novo
        self.gravar()
        return True

    def apagar(self, nome):
        self.lista = [c for c in self.lista if c['nome'] != nome]
        self.gravar()

    def adicionar(self, nome, familias):
        c = self.get(nome)
        if not c:
            return 0
        antes = len(c['familias'])
        c['familias'] = list(dict.fromkeys(c['familias'] + list(familias)))
        self.gravar()
        return len(c['familias']) - antes

    def tirar(self, nome, familias):
        c = self.get(nome)
        if c:
            c['familias'] = [f for f in c['familias'] if f not in set(familias)]
            self.gravar()
