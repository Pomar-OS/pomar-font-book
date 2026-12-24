# Integrar: Fontes (o Catálogo de Fontes)

Tudo está em `scripts/remote/arquivos/fontes/`. Fora desta pasta nada foi alterado.

## 0. Marca (proposta; não editei marca/ nem comum/)

O app lê `marca.nome('fontes', 'Fontes')` (título, nome do app e alertas) e `marca.texto('Mostrar {no:finder}')`
("Mostrar nos Arquivos" / "Mostrar no Finder"). Chaves a acrescentar:

```ini
# marca/pomar/nomes
fontes=Fontes
fontes.genero=fp
# marca/apple/nomes
fontes=Catálogo de Fontes
fontes.genero=m
```

(`fontes.genero` só importa se algum texto usar `{no:fontes}`; hoje nenhum usa. Se o pacote novo não tiver o
gênero `fp`, usar `f`.) E em `comum/marca.py`, no `PADRAO`: `'fontes': 'Fontes'`. O `.desktop` diz `Name=Fontes`;
para a marca Apple, o `aplicar-marca.sh` pode trocar o `Name=` como faz com os outros (chave `fontes`).

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Fontes (Catálogo de Fontes): grade, repertório, instalar/remover/desativar, coleções; padrão para .ttf/.otf
bash "$ARQ/fontes/instalar.sh" "$DESKTOP_USER" || aviso "Fontes não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/fontes/instalar.sh" --remover "$DESKTOP_USER" || true
```

Pacotes (o `instalar.sh` instala se faltar; ~6 MB): `python3-fonttools python3-brotli`. Opcionais: sem eles o app
valida pela leitura própria das tabelas + `QFontDatabase.addApplicationFont`, e .woff2 é lido pelo `fc-scan` e
instalado como está. Se preferir pôr na lista `apt_i` do 75-macos: `python3-fonttools python3-brotli`.

## 2. Padrão de arquivos (70-usuario.sh)

Junto dos outros `padrao` (o `instalar.sh` grava o mesmo no mimeapps.list do usuário; esta linha mantém o
70-usuario como fonte única):

```bash
padrao macbook-fontes.desktop font/ttf font/otf font/collection font/woff font/woff2 application/x-font-ttf application/x-font-otf application/vnd.ms-opentype application/font-woff application/x-font-ttc
```

Testado na VM: `xdg-open arquivo.ttf` abre a prévia com "Instalar".

## 3. Dock e Colheita (Apps)

Nada na Dock (o Mac não põe o Catálogo de Fontes lá). Na grade de apps, `macos/launchpad.py` já tem
`'macbook-fontes.desktop': UTILITARIOS` no `MAPA`: vai para a pasta **Utilitários**, como no Mac. Nenhuma mudança.

## 4. Testes (85-testes.sh)

```bash
teste_app "Fontes"               fontes/teste_fontes.py   /usr/local/share/pomar/fontes/fontes.py
```

Checagens:

```bash
chk "Fontes: padrão para .ttf"     "runuser -u $DESKTOP_USER -- xdg-mime query default font/ttf | grep -q macbook-fontes"
chk "Fontes: fontTools"            "python3 -c 'import fontTools, brotli'"
```

Capturas:

```bash
  app 51-fontes                  macbook-fontes
  app 51b-fontes-repertorio      macbook-fontes --familia Inter --vista repertorio
  app 51c-fontes-informacoes     macbook-fontes --familia Inter --vista informacoes
```

(O app é de instância única: entre uma captura e outra, fechar a janela anterior, como nos outros apps.)

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Fontes próprio (`macbook-fontes`, PyQt5) no lugar do font-manager/KFontView | Nenhum gerenciador do Ubuntu (font-manager, KFontView/kcm de fontes do Plasma) tem a grade, o Repertório e as Coleções do Catálogo de Fontes nem o nosso visual |
| 2026-12-24 | Leitura própria das tabelas sfnt (name, OS/2, head, post, maxp, cmap) de .ttf/.otf/.ttc/.woff, com cache por arquivo (mtime+tamanho) | ~600 rostos em ~3 s na primeira vez (uma vez só), ~0,1 s depois; lê só o índice e tabelas pequenas, mesmo nos CJK de 20 MB. O fc-list não mostra as fontes desativadas, por isso o app varre as pastas |
| 2026-12-24 | Amostras desenhadas sob demanda (QListView com delegado) e arquivo registrado no Qt só na primeira vez que aparece | Leve na HD 3000: rolar a grade não carrega 270 fontes de uma vez |
| 2026-12-24 | Instalar em `~/.local/share/fonts` + `fc-cache -f` só dessa pasta; WOFF/WOFF2 viram .ttf/.otf | Por usuário, sem senha, como "Instalar para o usuário atual" do Mac; fontes web não são lidas por todos os apps |
| 2026-12-24 | python3-fonttools (+ brotli) opcional, para validar a fonte inteira e converter WOFF2 | Pequeno e do Ubuntu; sem ele o app segue com a leitura própria + Qt |
| 2026-12-24 | Desativar por `<rejectfont><glob>arquivo</glob>` em `~/.config/fontconfig/conf.d/90-pomar-fontes-desativadas.conf` | É o "Desativar" do Mac no fontconfig: vale para todos os apps (os abertos, ao reabrir), reversível; por arquivo para não pegar outra família de mesmo nome. As fontes da interface (Inter, DejaVu, Noto…) não podem ser desativadas |
| 2026-12-24 | Remover só fontes do usuário, sempre para a Lixeira (kioclient5, senão gio trash; sem os dois, não apaga) | Regra do projeto: nada é apagado de vez; fontes do sistema são dos pacotes |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-font-book', nome='Fontes', en='Fonts', pagina='fontes',
         papel='Catálogo de Fontes', papel_en='Font Book',
         fontes=['fontes'], bin='macbook-fontes', imagens=['fontes', 'fontes-repertorio', 'fontes-informacoes'],
         resumo='Veja todas as fontes em amostras grandes, instale com um clique duplo, desative e organize em coleções.',
         resumo_en='See every font as a large sample, install with a double-click, disable and organize into collections.',
         itens=['Grade de amostras "Aa" na própria fonte, com controle de tamanho, ou lista com o nome escrito na fonte',
                'Todas as Fontes, Minhas Fontes, Fontes do Sistema e Idiomas (Português, Grego, Japonês…) na barra lateral',
                'Amostra, Repertório (todos os caracteres, com Copiar), Personalizado (o seu texto) e Informações (designer, versão, licença, arquivo)',
                'Instalar arrastando para a janela, por Adicionar Fontes… ou com um clique duplo no arquivo (.ttf, .otf, .ttc, .woff, .woff2), com validação e aviso de duplicadas',
                'Remover vai para a Lixeira (só as suas; as do sistema ficam) e Desativar esconde a família de todos os apps',
                'Coleções: crie, renomeie e arraste famílias para dentro'],
         itens_en=['Grid of "Aa" samples in each font, with a size slider, or a list with the name set in the font',
                   'All Fonts, My Fonts, System Fonts and Languages (Portuguese, Greek, Japanese…) in the sidebar',
                   'Sample, Repertoire (every character, with Copy), Custom (your own text) and Info (designer, version, licence, file)',
                   'Install by dragging onto the window, with Add Fonts… or by double-clicking the file (.ttf, .otf, .ttc, .woff, .woff2), with validation and duplicate warnings',
                   'Remove goes to the Trash (only yours; system fonts stay) and Disable hides the family from every app',
                   'Collections: create, rename and drag families in'],
         atalhos=[('⌘F', 'buscar', 'search'), ('⌘+ / ⌘−', 'tamanho da amostra', 'sample size'),
                  ('⌘I', 'informações da fonte', 'font info'), ('⌘1 / ⌘2', 'grade / lista', 'grid / list'),
                  ('⌥⌘1…⌥⌘4', 'Amostra, Repertório, Personalizado, Informações', 'Sample, Repertoire, Custom, Info'),
                  ('⌘O', 'adicionar fontes', 'add fonts'), ('⌘N', 'nova coleção', 'new collection'),
                  ('⇧⌘E', 'desativar / ativar família', 'disable / enable family'),
                  ('⌘⌫', 'remover família (para a Lixeira)', 'remove family (to the Trash)'),
                  ('⌘C', 'copiar o caractere', 'copy the character'), ('⌘[', 'voltar', 'back')]),
```

EQUIVALENCIAS (macOS → Pomar), seção "Sistema e apps próprios":

| pt | en |
|---|---|
| `\| Catálogo de Fontes \| [**Fontes**](apps/fontes.md) \| grade de amostras, Repertório com Copiar, instalar com clique duplo, desativar e coleções \|` | `\| Font Book \| [**Fontes**](apps/fontes.en.md) (Fonts) \| sample grid, Repertoire with Copy, double-click to install, disable and collections \|` |
| `\| Instalar fonte (clique duplo no .ttf/.otf) \| [Fontes](apps/fontes.md): prévia com Instalar \| vai para ~/.local/share/fonts \|` | `\| Installing a font (double-click a .ttf/.otf) \| [Fontes](apps/fontes.en.md): preview with Install \| goes to ~/.local/share/fonts \|` |

Capturas para a página: `docs/imagens/fontes.png` (grade), `fontes-repertorio.png`, `fontes-informacoes.png`
(das capturas 51, 51b e 51c acima; ver também as da VM no relatório).
