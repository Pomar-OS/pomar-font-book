#!/usr/bin/env bash
# Fontes do Pomar OS (o Catálogo de Fontes do macOS). Idempotente.
#   /usr/local/bin/macbook-fontes                                   lançador (arquivos de fonte → prévia com Instalar)
#   /usr/local/share/pomar/fontes/{fontes,catalogo}.py
#   /usr/local/share/applications/macbook-fontes.desktop            padrão para .ttf .otf .ttc .woff .woff2
#   /usr/local/share/icons/hicolor/scalable/apps/macbook-fontes.svg o ícone (desenho próprio)
# Pacotes: python3-fonttools + python3-brotli (valida a fonte inteira e converte WOFF2); sem ele o app usa a leitura própria + Qt.
# Os dados do usuário ficam: ~/.local/share/fonts (as fontes), ~/.config/macbook-fontes.json (coleções) e
# ~/.config/fontconfig/conf.d/90-pomar-fontes-desativadas.conf (as desativadas).
# Uso (root): instalar.sh [usuário]        instalar.sh --remover [usuário]
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
LIB=/usr/local/share/pomar/fontes
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
MIMES="font/ttf font/otf font/collection font/woff font/woff2 application/x-font-ttf application/x-font-otf application/vnd.ms-opentype application/font-woff application/x-font-ttc"
REMOVER=0
[ "${1:-}" = --remover ] && { REMOVER=1; shift; }
U=${1:-${DESKTOP_USER:-}}
UHOME=$([ -n "$U" ] && getent passwd "$U" | cut -d: -f6 || true)
padrao(){ local app=$1 m; shift
  [ -n "$UHOME" ] || return 0
  for m in "$@"; do
    if [ -n "$app" ]; then
      runuser -u "$U" -- env HOME="$UHOME" XDG_CONFIG_HOME="$UHOME/.config" \
        kwriteconfig5 --file mimeapps.list --group 'Default Applications' --key "$m" "$app" 2>/dev/null || true
    else
      runuser -u "$U" -- env HOME="$UHOME" XDG_CONFIG_HOME="$UHOME/.config" \
        kwriteconfig5 --file mimeapps.list --group 'Default Applications' --key "$m" --delete 2>/dev/null || true
    fi
  done; }

if [ $REMOVER = 1 ]; then
  [ -z "$U" ] || pkill -u "$U" -f "$LIB/fontes.py" 2>/dev/null || true
  rm -rf "$LIB" /usr/local/bin/macbook-fontes "$APPS/macbook-fontes.desktop" "$ICO/macbook-fontes.svg"
  padrao '' $MIMES
  update-desktop-database -q "$APPS" 2>/dev/null || true
  echo "fontes: removido (as fontes, coleções e desativadas do usuário ficam)"; exit 0
fi

dpkg -s python3-fonttools python3-brotli python3-pyqt5 >/dev/null 2>&1 || \
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends python3-fonttools python3-brotli python3-pyqt5 \
  >/dev/null || echo "AVISO: fontes: python3-fonttools não instalado (segue sem ele)" >&2
install -Dm644 "$AQUI/fontes.py" "$LIB/fontes.py"
install -Dm644 "$AQUI/catalogo.py" "$LIB/catalogo.py"
install -Dm755 "$AQUI/macbook-fontes" /usr/local/bin/macbook-fontes
install -Dm644 "$AQUI/macbook-fontes.desktop" "$APPS/macbook-fontes.desktop"
install -Dm644 "$AQUI/macbook-fontes.svg" "$ICO/macbook-fontes.svg"
python3 -m py_compile "$LIB/fontes.py" "$LIB/catalogo.py"
padrao macbook-fontes.desktop $MIMES
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database -q "$APPS" 2>/dev/null || true
echo "fontes: instalado"
