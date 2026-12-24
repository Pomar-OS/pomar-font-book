[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Fonts

See every font as a large sample, install with a double-click, disable and organize into collections.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Fontes**).

![Fonts](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/fontes.webp)

## What it does

- Grid of "Aa" samples in each font, with a size slider, or a list with the name set in the font
- All Fonts, My Fonts, System Fonts and Languages (Portuguese, Greek, Japanese…) in the sidebar
- Sample, Repertoire (every character, with Copy), Custom (your own text) and Info (designer, version, licence, file)
- Install by dragging onto the window, with Add Fonts… or by double-clicking the file (.ttf, .otf, .ttc, .woff, .woff2), with validation and duplicate warnings
- Remove goes to the Trash (only yours; system fonts stay) and Disable hides the family from every app
- Collections: create, rename and drag families in

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘F | search |
| ⌘+ / ⌘− | sample size |
| ⌘I | font info |
| ⌘1 / ⌘2 | grid / list |
| ⌥⌘1…⌥⌘4 | Sample, Repertoire, Custom, Info |
| ⌘O | add fonts |
| ⌘N | new collection |
| ⇧⌘E | disable / enable family |
| ⌘⌫ | remove family (to the Trash) |
| ⌘C | copy the character |
| ⌘[ | back |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

