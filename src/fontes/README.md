# Fontes (macbook-fontes)

O Catálogo de Fontes do macOS (Ventura a Tahoe), escrito do zero em PyQt5. Nome visível pela marca: chave
`fontes` (Pomar: "Fontes"; Apple: "Catálogo de Fontes").

- **Barra lateral**: Todas as Fontes, Minhas Fontes (instaladas por você), Fontes do Sistema, Idiomas (só os que
  alguma fonte cobre: Português, Inglês, Grego, Japonês…; clique em "Idiomas" para recolher) e as suas Coleções.
- **Grade** de amostras grandes ("Aa" na própria fonte; "永字", "Αα"… nas fontes sem latim), com o tamanho no controle
  deslizante (⌘+ ⌘−), ou **Lista** com o nome escrito na fonte (⌘1/⌘2). As amostras são desenhadas só quando
  aparecem na tela e cada arquivo só é registrado no Qt na primeira vez que é desenhado (leve na HD 3000).
- **Família** (clique duplo ou ↩): estilo no botão "Regular ▾" e as vistas **Amostra** (alfabeto, ou uma linha por
  estilo em "Todos os Estilos"), **Repertório** (todos os caracteres; Copiar com ⌘C, clique duplo, botão ou menu),
  **Personalizado** (o seu texto, guardado) e **Informações** (nome PostScript, versão, designer, fabricante,
  licença, idiomas, glifos, arquivo com "Mostrar nos Arquivos"). ⌘I alterna Informações; ⌘[ volta.
- **Instalar**: arrastar .ttf/.otf/.ttc/.woff/.woff2 (ou uma pasta) para a janela, Arquivo ▸ Adicionar Fontes… (⌘O)
  ou abrir o arquivo nos Arquivos (prévia com "Instalar", como no Mac). Vai para `~/.local/share/fonts` e roda o
  `fc-cache` dessa pasta. Antes: validação (fontTools, se houver; senão leitura própria das tabelas + Qt) e aviso
  de duplicada (mesmo nome PostScript): Pular, Instalar Mesmo Assim ou, se a outra cópia for sua, Substituir.
  WOFF/WOFF2 viram .ttf/.otf ao instalar (todos os apps leem).
- **Remover** (⌘⌫): só as suas fontes, com confirmação, e sempre para a Lixeira (`kioclient5` na sessão, senão
  `gio trash`). Se nenhum dos dois funcionar, o arquivo fica: nunca é apagado de vez. Fontes do sistema: nunca.
- **Desativar/Ativar** (⇧⌘E): `<rejectfont>` por arquivo em
  `~/.config/fontconfig/conf.d/90-pomar-fontes-desativadas.conf`; a família fica em cinza no app. As fontes que a
  interface usa (Inter, DejaVu, Noto…) não podem ser desativadas.
- **Coleções**: ⌘N, "Nova Coleção" embaixo da barra lateral, ou soltar famílias no título "Coleções"; arrastar
  famílias para uma coleção; renomear e apagar no clique direito. Ficam em `~/.config/macbook-fontes.json`.
- Claro/escuro como o sistema (`~/.config/macbook-aparencia`, com vigia). Busca (⌘F) sem acento e por nome PostScript.

Linha de comando: `macbook-fontes [arquivo…]` (prévia), `--instalar arquivo…`, `--familia NOME --vista
amostra|repertorio|personalizado|informacoes` (abre direto; usado nas capturas).

Arquivos: `fontes.py` (interface), `catalogo.py` (sem Qt: leitura sfnt/WOFF, catálogo com cache em
`~/.cache/pomar/fontes`, instalar, remover, desativar, coleções), `teste_fontes.py` (offscreen, HOME falso, fontes
de teste geradas no próprio teste), `instalar.sh` (root; `--remover`).
