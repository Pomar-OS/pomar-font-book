🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Fontes

Veja todas as fontes em amostras grandes, instale com um clique duplo, desative e organize em coleções.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Fontes](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/fontes.webp)

## O que faz

- Grade de amostras "Aa" na própria fonte, com controle de tamanho, ou lista com o nome escrito na fonte
- Todas as Fontes, Minhas Fontes, Fontes do Sistema e Idiomas (Português, Grego, Japonês…) na barra lateral
- Amostra, Repertório (todos os caracteres, com Copiar), Personalizado (o seu texto) e Informações (designer, versão, licença, arquivo)
- Instalar arrastando para a janela, por Adicionar Fontes… ou com um clique duplo no arquivo (.ttf, .otf, .ttc, .woff, .woff2), com validação e aviso de duplicadas
- Remover vai para a Lixeira (só as suas; as do sistema ficam) e Desativar esconde a família de todos os apps
- Coleções: crie, renomeie e arraste famílias para dentro

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘F | buscar |
| ⌘+ / ⌘− | tamanho da amostra |
| ⌘I | informações da fonte |
| ⌘1 / ⌘2 | grade / lista |
| ⌥⌘1…⌥⌘4 | Amostra, Repertório, Personalizado, Informações |
| ⌘O | adicionar fontes |
| ⌘N | nova coleção |
| ⇧⌘E | desativar / ativar família |
| ⌘⌫ | remover família (para a Lixeira) |
| ⌘C | copiar o caractere |
| ⌘[ | voltar |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

