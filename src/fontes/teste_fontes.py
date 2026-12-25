#!/usr/bin/env python3
"""Testes do Fontes, sem tela e com HOME falso: leitura das tabelas (TTF, TTC, WOFF), catálogo de uma pasta de
fontes de teste (do usuário × do sistema, idiomas, busca), instalar (cópia + fc-cache simulado), aviso de duplicada,
remover (Lixeira simulada; nunca as do sistema), desativar/ativar (fontconfig), coleções gravadas e a interface.
As fontes de teste são geradas aqui mesmo (TrueType mínimas, válidas para o FreeType).
Uso: python3 teste_fontes.py [caminho/do/fontes.py]     SO=trecho filtra os casos; DEPURAR=1 mostra o erro."""
import os
import shutil
import struct
import sys
import tempfile
import traceback
import xml.etree.ElementTree as ET
import zlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

TMP = tempfile.mkdtemp(prefix='teste-fontes-')
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['HOME'] = TMP
os.environ['XDG_DATA_HOME'] = os.path.join(TMP, 'dados')
os.environ['XDG_CONFIG_HOME'] = os.path.join(TMP, 'config')
os.environ['XDG_CACHE_HOME'] = os.path.join(TMP, 'cache')
os.environ['MACBOOK_APARENCIA'] = 'claro'
os.environ['MACBOOK_FONTES_SERVIDOR'] = 'teste-fontes-' + str(os.getpid())
os.environ.pop('DISPLAY', None)
SIS = os.path.join(TMP, 'sistema')
os.environ['POMAR_FONTES_SISTEMA'] = SIS
APP = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name('fontes.py'))
casos = []


def caso(f):
    casos.append(f)
    return f


# ---------------------------------------------------------------- fontes de teste

def _soma(b):
    b = b + b'\0' * (-len(b) % 4)
    return sum(struct.unpack('>%dI' % (len(b) // 4), b)) & 0xFFFFFFFF


def _sfnt(tabelas):
    tags = sorted(tabelas)
    n = len(tags)
    es = max(i for i in range(n + 1) if 2 ** i <= n)
    cab = struct.pack('>IHHHH', 0x00010000, n, 16 * 2 ** es, es, 16 * n - 16 * 2 ** es)
    off = 12 + 16 * n
    dir_, dados = b'', b''
    for t in tags:
        b = tabelas[t]
        dir_ += struct.pack('>4sIII', t.encode(), _soma(b), off + len(dados), len(b))
        dados += b + b'\0' * (-len(b) % 4)
    return cab + dir_ + dados


def tabelas_ttf(familia, estilo='Regular', ps=None, designer='Ana Tipógrafa', licenca='SIL Open Font License 1.1',
                versao='Version 1.000', chars=None, peso=400, italico=False):
    chars = sorted(set(chars or (C_LATIM)))
    ps = ps or (familia + '-' + estilo).replace(' ', '')
    head = struct.pack('>IIIIHHqqhhhhHHhhh', 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 3, 1000, 3800000000, 3800000000, 0, -200, 600, 800,
                       (1 if peso >= 700 else 0) | (2 if italico else 0), 8, 2, 0, 0)
    hhea = struct.pack('>IhhhHhhhhhhhhhhhH', 0x00010000, 800, -200, 0, 600, 0, 0, 600, 1, 0, 0, 0, 0, 0, 0, 0, 2)
    hmtx = struct.pack('>HhHh', 600, 0, 600, 50)
    maxp = struct.pack('>IHHHHHHHHHHHHHH', 0x00010000, 2, 4, 1, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0)
    g1 = struct.pack('>hhhhhHH', 1, 50, 0, 550, 700, 3, 0) + bytes([1, 1, 1, 1]) + \
        struct.pack('>hhhhhhhh', 50, 500, 0, -500, 0, 0, 700, 0)
    g1 += b'\0' * (len(g1) % 2)
    glyf = g1
    loca = struct.pack('>HHH', 0, 0, len(g1) // 2)
    post = struct.pack('>IihhIIIII', 0x00030000, (-12 << 16) if italico else 0, -100, 50, 0, 0, 0, 0, 0)
    fs = (1 if italico else 0) | (32 if peso >= 700 else 0) | (64 if peso == 400 and not italico else 0)
    os2 = struct.pack('>HhHHH', 4, 600, peso, 5, 0) + b'\0' * 20 + struct.pack('>h', 0) + b'\0' * 10 + \
        b'\0' * 16 + b'TSTE' + struct.pack('>HHHhhhHHII', fs, chars[0], min(chars[-1], 0xFFFF), 800, -200, 0, 800,
                                           200, 1, 0) + struct.pack('>hhHHH', 500, 700, 0, 32, 1)
    # cmap formato 4: um segmento por caractere, todos no glifo 1
    segs = [c for c in chars if c <= 0xFFFF] + [0xFFFF]
    n = len(segs)
    sr = 2 * 2 ** max(i for i in range(n + 1) if 2 ** i <= n)
    es = sr.bit_length() - 2
    sub = struct.pack('>HHHHHHH', 4, 0, 0, 2 * n, sr, es, 2 * n - sr)
    sub += struct.pack('>%dH' % n, *segs) + b'\0\0' + struct.pack('>%dH' % n, *segs)
    sub += struct.pack('>%dH' % n, *[((1 - c) & 0xFFFF) if c != 0xFFFF else 1 for c in segs])
    sub += struct.pack('>%dH' % n, *([0] * n))
    sub = sub[:2] + struct.pack('>H', len(sub)) + sub[4:]
    cmap = struct.pack('>HHHHI', 0, 1, 3, 1, 12) + sub
    nomes = {0: 'Copyright 2026 Teste', 1: familia, 2: estilo, 3: ps + ';1.0', 4: f'{familia} {estilo}', 5: versao,
             6: ps, 8: 'Fundição Teste', 9: designer, 13: licenca, 14: 'https://openfontlicense.org'}
    recs, txt = b'', b''
    for nid in sorted(nomes):
        t = nomes[nid].encode('utf-16-be')
        recs += struct.pack('>HHHHHH', 3, 1, 0x409, nid, len(t), len(txt))
        txt += t
    name = struct.pack('>HHH', 0, len(nomes), 6 + len(recs)) + recs + txt
    return {'head': head, 'hhea': hhea, 'hmtx': hmtx, 'maxp': maxp, 'glyf': glyf, 'loca': loca, 'post': post,
            'OS/2': os2, 'cmap': cmap, 'name': name}


C_LATIM = [ord(c) for c in ' abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?áàâãçéêíóôõúÁÀÂÃÇÉÊÍÓÔÕÚ'
           'ñÑ¿¡äöüßÄÖÜæèëîïœùûÿ']


def ttf(caminho, *a, **k):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    Path(caminho).write_bytes(_sfnt(tabelas_ttf(*a, **k)))
    return caminho


def ttc(caminho, faces):
    bins = [_sfnt(tabelas_ttf(*f)) for f in faces]
    cab = struct.pack('>4sII', b'ttcf', 0x00010000, len(bins))
    off = len(cab) + 4 * len(bins)
    offs, dados = [], b''
    for b in bins:
        offs.append(off + len(dados))
        dados += b
    # os deslocamentos das tabelas de cada face são relativos ao início do arquivo
    out = bytearray(cab + struct.pack('>%dI' % len(offs), *offs) + dados)
    for base in offs:
        n = struct.unpack_from('>H', out, base + 4)[0]
        for i in range(n):
            p = base + 12 + 16 * i + 8
            struct.pack_into('>I', out, p, struct.unpack_from('>I', out, p)[0] + base)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    Path(caminho).write_bytes(bytes(out))
    return caminho


def woff(caminho, *a, **k):
    tabs = tabelas_ttf(*a, **k)
    tags = sorted(tabs)
    off = 44 + 20 * len(tags)
    dir_, dados = b'', b''
    for t in tags:
        orig = tabs[t]
        comp = zlib.compress(orig)
        if len(comp) >= len(orig):
            comp = orig
        dir_ += struct.pack('>4sIIII', t.encode(), off + len(dados), len(comp), len(orig), _soma(orig))
        dados += comp + b'\0' * (-len(comp) % 4)
    total = off + len(dados)
    cab = struct.pack('>4s4sIHHI HH IIIII', b'wOFF', b'\x00\x01\x00\x00', total, len(tags), 0, 0, 1, 0, 0, 0, 0, 0, 0)
    Path(caminho).write_bytes(cab + dir_ + dados)
    return caminho


def main():
    from PyQt5.QtCore import QMimeData, QUrl
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv)
    spec = spec_from_file_location('fontes_app', str(APP), loader=SourceFileLoader('fontes_app', str(APP)))
    F = module_from_spec(spec)
    spec.loader.exec_module(F)
    C = F.C
    USU = C.pasta_usuario()
    LIXO = os.path.join(TMP, 'Lixeira')
    chamadas = []

    def rodar_falso(args, timeout=120):
        chamadas.append(list(args))
        if args[:2] == ['gio', 'trash'] or args[:1] == ['kioclient5']:
            alvo = args[2] if args[0] == 'gio' else args[-2]
            os.makedirs(LIXO, exist_ok=True)
            shutil.move(alvo, os.path.join(LIXO, os.path.basename(alvo)))
        return 0
    C.rodar = rodar_falso
    C.tem = lambda p: p in ('gio', 'fc-cache')
    respostas = []
    perguntas = []

    def perguntar_falso(pai, titulo, texto, info='', botoes=(('ok', 'OK'),), padrao=None, aviso=False):
        perguntas.append((texto, [b[0] for b in botoes]))
        return respostas.pop(0) if respostas else padrao or botoes[-1][0]
    F.perguntar = perguntar_falso

    # pasta "do sistema" e do usuário
    ttf(f'{SIS}/truetype/sans/SistemaSans-Regular.ttf', 'Sistema Sans', 'Regular')
    ttf(f'{SIS}/truetype/sans/SistemaSans-Bold.ttf', 'Sistema Sans', 'Bold', peso=700)
    ttf(f'{SIS}/truetype/sans/SistemaSans-Italic.ttf', 'Sistema Sans', 'Italic', italico=True)
    ttf(f'{SIS}/grego/Helade.ttf', 'Helade', chars=[ord(c) for c in ' αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔ'])
    Path(f'{SIS}/quebrada.ttf').write_bytes(b'isto nao e uma fonte' * 10)
    ttf(f'{USU}/MinhaSerif.ttf', 'Minha Serif', designer='Beto Letras')
    ORIG = os.path.join(TMP, 'baixadas')

    def novo_cat():
        return C.Catalogo().carregar()

    @caso
    def leitura_das_tabelas():
        rs = C.ler_arquivo(f'{SIS}/truetype/sans/SistemaSans-Bold.ttf')
        r = rs[0]
        assert len(rs) == 1 and r['familia'] == 'Sistema Sans' and r['estilo'] == 'Bold', r
        assert r['postscript'] == 'SistemaSans-Bold' and r['designer'] == 'Ana Tipógrafa', r
        assert r['licenca'].startswith('SIL') and r['versao'] == 'Version 1.000' and r['glifos'] == 2, r
        assert r['peso'] == 700 and r['negrito'] and not r['italico'] and r['tipo'] == 'TrueType', r
        assert {'pt', 'en', 'es', 'fr', 'de'} <= set(r['idiomas']) and 'el' not in r['idiomas'], r['idiomas']
        assert C.ler_arquivo(f'{SIS}/grego/Helade.ttf')[0]['idiomas'] == ['el']
        cps = C.repertorio(r)
        assert ord('ã') in cps and ord('A') in cps and cps == sorted(cps) and 0x20 in cps
        try:
            C.ler_arquivo(f'{SIS}/quebrada.ttf')
            raise AssertionError('aceitou arquivo quebrado')
        except C.ErroFonte:
            pass

    @caso
    def colecao_ttc_e_woff():
        p = ttc(os.path.join(ORIG, 'Dupla.ttc'), [('Dupla', 'Regular'), ('Dupla', 'Bold', None, 'x', 'y', 'v', None,
                                                                          700)])
        rs = C.ler_arquivo(p)
        assert [r['estilo'] for r in rs] == ['Regular', 'Bold'] and rs[1]['indice'] == 1, rs
        assert rs[0]['tipo'] == 'Coleção TrueType'
        assert len(C.repertorio(rs[1])) > 50
        w = woff(os.path.join(ORIG, 'Teia.woff'), 'Teia Web', 'Regular')
        r = C.ler_arquivo(w)[0]
        assert r['familia'] == 'Teia Web' and r['tipo'] == 'Fonte Web (WOFF)' and 'pt' in r['idiomas'], r
        assert ord('ç') in C.repertorio(r)
        assert F.familia_qt(r) == 'Teia Web', 'WOFF não registrado no Qt'

    @caso
    def catalogo_usuario_e_sistema():
        cat = novo_cat()
        assert set(cat.familias) == {'Sistema Sans', 'Helade', 'Minha Serif'}, list(cat.familias)
        assert f'{SIS}/quebrada.ttf' in cat.erros
        s = cat.familias['Sistema Sans']
        assert len(s['rostos']) == 3 and s['sistema'] and not s['usuario']
        assert s['regular']['estilo'] == 'Regular' and [r['estilo'] for r in s['rostos']] == ['Regular', 'Italic',
                                                                                              'Bold']
        assert cat.familias['Minha Serif']['usuario'] and not cat.familias['Minha Serif']['sistema']
        assert cat.nomes('usuario') == ['Minha Serif'] and cat.nomes('sistema') == ['Helade', 'Sistema Sans']
        assert cat.nomes('idioma:el') == ['Helade'] and 'Helade' not in cat.nomes('idioma:pt')
        assert cat.nomes('todas', busca='SISTEMA') == ['Sistema Sans'] and cat.nomes('todas', busca='hélade')
        assert cat.nomes('todas', colecao={'Helade'}) == ['Helade']
        assert os.path.isfile(C.arquivo_cache())
        cat2 = novo_cat()   # pelo cache
        assert set(cat2.familias) == set(cat.familias) and cat2.familias['Minha Serif']['regular']['designer'] == \
            'Beto Letras'

    @caso
    def instalar_copia_e_fc_cache():
        p = ttf(os.path.join(ORIG, 'Nova Grotesca.ttf'), 'Nova Grotesca')
        chamadas.clear()
        feitos = F.instalar_arquivos(None, [p], novo_cat())
        assert feitos == [os.path.join(USU, 'Nova Grotesca.ttf')] and os.path.isfile(feitos[0]), feitos
        assert os.path.isfile(p), 'o original deve ficar onde estava'
        assert ['fc-cache', '-f', USU] in chamadas, chamadas
        assert 'Nova Grotesca' in novo_cat().nomes('usuario')
        w = woff(os.path.join(ORIG, 'Teia.woff'), 'Teia Web', 'Regular')
        d = F.instalar_arquivos(None, [w], novo_cat())
        assert d and d[0].endswith('Teia.ttf') and C.ler_arquivo(d[0])[0]['tipo'] == 'TrueType', d
        assert open(d[0], 'rb').read() == C.woff_para_sfnt(w)

    @caso
    def arquivo_invalido_nao_instala():
        ruim = os.path.join(ORIG, 'falsa.ttf')
        Path(ruim).write_bytes(b'\0\1\0\0' + b'lixo' * 3)
        perguntas.clear()
        assert F.instalar_arquivos(None, [ruim], novo_cat()) == []
        assert perguntas and 'não pôde ser instalado' in perguntas[0][0], perguntas
        assert not os.path.exists(os.path.join(USU, 'falsa.ttf'))
        assert C.validar(os.path.join(ORIG, 'x.txt'))[1]

    @caso
    def aviso_de_duplicada():
        dup = ttf(os.path.join(ORIG, 'copia-sistema.ttf'), 'Sistema Sans', 'Regular')
        perguntas.clear()
        respostas[:] = ['pular']
        assert F.instalar_arquivos(None, [dup], novo_cat()) == []
        assert 'já está instalada' in perguntas[0][0] and 'substituir' not in perguntas[0][1], perguntas
        respostas[:] = ['instalar']
        feitos = F.instalar_arquivos(None, [dup], novo_cat())
        assert len(feitos) == 1 and os.path.isfile(feitos[0])
        C.para_lixeira(feitos[0])
        # duplicada de uma fonte do usuário: pode substituir (a antiga vai para a Lixeira)
        dup2 = ttf(os.path.join(ORIG, 'outra', 'MinhaSerif.ttf'), 'Minha Serif', designer='Beto Letras 2')
        perguntas.clear()
        respostas[:] = ['substituir']
        feitos = F.instalar_arquivos(None, [dup2], novo_cat())
        assert 'substituir' in perguntas[0][1], perguntas
        assert os.path.exists(os.path.join(LIXO, 'MinhaSerif.ttf')), os.listdir(LIXO)
        assert feitos == [os.path.join(USU, 'MinhaSerif.ttf')]
        assert novo_cat().familias['Minha Serif']['regular']['designer'] == 'Beto Letras 2'

    @caso
    def remover_vai_para_a_lixeira():
        p = ttf(os.path.join(USU, 'Descartavel-Regular.ttf'), 'Descartável')
        ttf(os.path.join(USU, 'Descartavel-Bold.ttf'), 'Descartável', 'Bold', peso=700)
        cat = novo_cat()
        ok, falhas = C.remover_familia(cat.familias['Descartável'])
        assert len(ok) == 2 and not falhas and not os.path.exists(p)
        assert os.path.exists(os.path.join(LIXO, 'Descartavel-Regular.ttf')), 'não foi para a Lixeira'
        assert 'Descartável' not in novo_cat().familias
        try:
            C.remover_familia(cat.familias['Sistema Sans'])
            raise AssertionError('removeu fonte do sistema')
        except PermissionError:
            pass
        assert os.path.exists(f'{SIS}/truetype/sans/SistemaSans-Regular.ttf')
        # sem gio nem kioclient5: não apaga
        C.tem = lambda p: False
        try:
            q = ttf(os.path.join(USU, 'Fica.ttf'), 'Fica')
            assert not C.para_lixeira(q) and os.path.exists(q), 'apagou sem Lixeira'
            os.remove(q)
        finally:
            C.tem = lambda p: p in ('gio', 'fc-cache')

    @caso
    def desativar_e_ativar_no_fontconfig():
        cat = novo_cat()
        C.desativar_familia(cat.familias['Sistema Sans'])
        conf = C.arquivo_conf()
        assert conf == os.path.join(TMP, 'config', 'fontconfig', 'conf.d', '90-pomar-fontes-desativadas.conf')
        raiz = ET.parse(conf).getroot()
        assert raiz.tag == 'fontconfig'
        globs = [g.text for g in raiz.find('selectfont').find('rejectfont').findall('glob')]
        assert sorted(globs) == sorted(r['arquivo'] for r in cat.familias['Sistema Sans']['rostos']), globs
        cat = novo_cat()
        assert cat.familias['Sistema Sans']['desativada'] and not cat.familias['Helade']['desativada']
        C.desativar_familia(cat.familias['Helade'])
        C.reativar_familia(cat.familias['Sistema Sans'])
        assert C.arquivos_desativados() == [f'{SIS}/grego/Helade.ttf']
        C.reativar_familia(cat.familias['Helade'])
        assert not os.path.exists(conf), 'arquivo vazio devia sumir'

    @caso
    def colecoes_gravadas():
        cs = C.Colecoes()
        n = cs.criar()
        assert n == 'Coleção sem Título' and cs.criar() == 'Coleção sem Título 2'
        assert cs.renomear(n, 'Títulos') and not cs.renomear('Títulos', 'Coleção sem Título 2')
        assert cs.adicionar('Títulos', ['Helade', 'Minha Serif', 'Helade']) == 2
        cs.tirar('Títulos', ['Helade'])
        cs.apagar('Coleção sem Título 2')
        cs2 = C.Colecoes()
        assert cs2.nomes() == ['Títulos'] and cs2.get('Títulos')['familias'] == ['Minha Serif'], cs2.lista
        cs2.apagar('Títulos')

    @caso
    def interface_grade_lista_e_detalhe():
        j = F.Janela(novo_cat())
        j.resize(1000, 640)
        j.show()
        app.processEvents()
        tipos = [j.lat.item(i).data(0x0100)['chave'] for i in range(j.lat.count())]
        for k in ('todas', 'usuario', 'sistema', 'idiomas', 'idioma:pt', 'idioma:el', 'colecoes'):
            assert k in tipos, tipos
        assert j.modelo.rowCount() == len(j.cat.familias) and j.titulo.text() == 'Todas as Fontes'
        assert j.subtitulo.text().endswith('famílias')
        j.lat.setCurrentRow(tipos.index('usuario'))
        assert all(j.cat.familias[n]['usuario'] for n in j.modelo.nomes) and j.titulo.text() == 'Minhas Fontes'
        j.lat.setCurrentRow(tipos.index('idioma:el'))
        assert j.modelo.nomes == ['Helade']
        j.lat.setCurrentRow(tipos.index('todas'))
        j.busca.setText('serif')
        assert j.modelo.nomes == ['Minha Serif']
        j.busca.clear()
        j.vista.grab()   # desenha as amostras (registro preguiçoso no Qt)
        assert any(F._REG.values()), 'nenhuma fonte foi registrada no Qt'
        j.ver_lista(True)
        assert j.vista.viewMode() == j.vista.ListMode and j.a_lista.isChecked()
        j.vista.grab()
        j.ver_lista(False)
        t = j.tam_grade
        j.tamanho(1)
        assert j.tam_grade > t
        j.tamanho(-1)
        j.abrir_familia('Sistema Sans')
        assert j.no_detalhe and j.titulo.text() == 'Sistema Sans' and j.subtitulo.text().startswith('3 estilos')
        assert j.seg_vistas.isVisible() and not j.seg_modo.isVisible()
        j.mudar_vista(0)
        assert j.detalhe.rosto is None and j.detalhe.pilha.currentIndex() == 0
        j.detalhe.grab()
        tam = j.detalhe.tam
        j.tamanho(1)
        assert j.detalhe.tam > tam
        j.mudar_vista(1)
        rep = j.detalhe.repertorio
        assert rep.modelo.rowCount() > 50 and j.detalhe.rosto is not None
        rep.grade.setCurrentIndex(rep.modelo.index(rep.modelo.cps.index(ord('ã'))))
        assert j.copiar() == 'ã' and QApplication.clipboard().text() == 'ã'
        assert 'U+00E3' in rep.info.text()
        j.detalhe.grab()
        j.mudar_vista(2)
        assert j.detalhe.personalizado.font().pixelSize() == j.detalhe.tam
        j.mudar_vista(3)
        campos = dict(j.detalhe.info.campos)
        assert campos['Designer'] == 'Ana Tipógrafa' and campos['Licença'].startswith('SIL'), campos
        assert campos['Local'].endswith('SistemaSans-Regular.ttf') and campos['Origem'] == 'Fontes do Sistema'
        assert campos['Glifos'] == '2' and 'Português' in campos['Idiomas'], campos
        j.detalhe.grab()
        j.mostrar_info()   # ⌘I de novo volta à Amostra
        assert j.detalhe.vista == 0
        j.voltar()
        assert not j.no_detalhe and j.pilha.currentIndex() == 0
        atalhos = {a.shortcut().toString() for a in j.findChildren(F.QAction)}
        for k in ('Ctrl+F', 'Ctrl++', 'Ctrl+-', 'Ctrl+I', 'Ctrl+O', 'Ctrl+N', 'Ctrl+1', 'Ctrl+2', 'Ctrl+['):
            assert k in atalhos, (k, atalhos)
        # escuro
        os.environ['MACBOOK_APARENCIA'] = 'escuro'
        j._aparencia()
        assert F.cores()['fundo'].lightness() < 60
        j.vista.grab()
        os.environ['MACBOOK_APARENCIA'] = 'claro'
        j._aparencia()
        j.close()

    @caso
    def interface_colecoes_remover_desativar():
        j = F.Janela(novo_cat())
        j.show()
        n = j.nova_colecao('Projetos')
        assert j.filtro == 'colecao:Projetos' and j.modelo.nomes == []
        j._soltou_em_colecao('Projetos', ['Helade', 'Minha Serif'])
        assert j.modelo.nomes == ['Helade', 'Minha Serif']
        m = j.modelo.mimeData([j.modelo.index(0)])
        assert m.hasFormat(F.MIME_FAM)
        j._soltou_em_colecao('', ['Sistema Sans'])   # soltar no título "Coleções" cria outra
        assert 'Sistema Sans' in C.Colecoes().get(C.Colecoes().nomes()[-1])['familias']
        j.filtro = 'colecao:' + n
        assert j.renomear_colecao(n, 'Projetos 2026') and j.filtro == 'colecao:Projetos 2026'
        assert C.Colecoes().get('Projetos 2026')['familias'] == ['Helade', 'Minha Serif']
        j.filtro = 'todas'
        j.encher_lateral()
        j.encher()
        # do sistema: não remove
        j._selecionar_familias({'Sistema Sans'})
        perguntas.clear()
        assert j.remover() is False and 'não podem ser removidas' in perguntas[0][0]
        assert not j.acoes['remover'].isEnabled()
        # essencial: não desativa
        fam = j.cat.familias['Sistema Sans']
        F.ESSENCIAIS.add('Sistema Sans')
        perguntas.clear()
        j.alternar_ativa()
        assert 'não pode ser desativada' in perguntas[0][0] and not C.arquivos_desativados()
        F.ESSENCIAIS.discard('Sistema Sans')
        respostas[:] = ['desativar']
        j.alternar_ativa()
        assert j.cat.familias['Sistema Sans']['desativada'] and len(C.arquivos_desativados()) == len(fam['rostos'])
        j._selecionar_familias({'Sistema Sans'})
        assert j.acoes['ativar'].text().startswith('Ativar')
        j.alternar_ativa()
        assert not C.arquivos_desativados()
        # do usuário: remove com confirmação, para a Lixeira
        p = ttf(os.path.join(USU, 'Apagavel.ttf'), 'Apagável')
        j.recarregar()
        j._selecionar_familias({'Apagável'})
        assert j.acoes['remover'].isEnabled()
        respostas[:] = ['cancelar']
        assert j.remover() is False and os.path.exists(p)
        respostas[:] = ['remover']
        assert j.remover() and not os.path.exists(p) and os.path.exists(os.path.join(LIXO, 'Apagavel.ttf'))
        assert 'Apagável' not in j.cat.familias
        # arrastar arquivo para a janela instala
        q = ttf(os.path.join(ORIG, 'Arrastada.ttf'), 'Arrastada')
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(q)])
        j.lat.soltou_arquivos.emit([q])
        assert 'Arrastada' in j.cat.familias and j.cat.familias['Arrastada']['usuario']
        assert j.selecionadas() == ['Arrastada']
        j.close()

    @caso
    def previa_com_instalar():
        q = ttf(os.path.join(ORIG, 'Previsao.ttf'), 'Previsão', 'Medium', peso=500)
        w = F.Previa(q)
        assert w.windowTitle() == 'Previsão Medium' and w.b_instalar.isEnabled()
        assert 'Não instalada' in w.estado.text()
        w.grab()
        F.JANELA.clear()
        assert w.instalar() and not w.b_instalar.isEnabled()
        assert os.path.isfile(os.path.join(USU, 'Previsao.ttf'))
        w2 = F.Previa(os.path.join(USU, 'Previsao.ttf'))
        assert not w2.b_instalar.isEnabled() and 'Instalada' in w2.estado.text()
        ruim = F.Previa(os.path.join(ORIG, 'falsa.ttf'))
        assert not ruim.b_instalar.isEnabled() and 'inválida' in ruim.estado.text()
        for x in (w, w2, ruim):
            x.close()

    @caso
    def nome_pela_marca():
        # o nome vem do pacote de marca ativo (Fontes no Pomar, Catálogo de Fontes na marca apple)
        assert F.nome_app() == (F.marca.nome('fontes', 'Fontes') if F.marca else 'Fontes')
        if F.marca:
            pac = os.path.join(TMP, 'marca-apple')
            os.makedirs(pac)
            Path(pac, 'nomes').write_text('fontes=Catálogo de Fontes\nfinder=Finder\n', encoding='utf-8')
            os.environ['POMAR_MARCA_DIR'] = pac
            F.marca.limpar_cache()
            try:
                assert F.nome_app() == 'Catálogo de Fontes' and F.nome_finder() == 'Finder'
                j = F.Janela(novo_cat())
                assert j.windowTitle() == 'Catálogo de Fontes'
                j.close()
            finally:
                os.environ.pop('POMAR_MARCA_DIR')
                F.marca.limpar_cache()

    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    fontes: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA fontes: {c.__name__.replace("_", " ")}\n        → {e!r}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Fontes: {ok}/{len(sel)} OK')
    shutil.rmtree(TMP, ignore_errors=True)
    sys.stdout.flush()
    os._exit(0 if ok == len(sel) else 1)


if __name__ == '__main__':
    main()
