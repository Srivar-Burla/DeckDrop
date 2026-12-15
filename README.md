# DeckDrop

**HTML in, PowerPoint out.**

DeckDrop is a small desktop app that turns an HTML page or slide deck into a PowerPoint (.pptx) deck. It opens in its own window, with no browser tab and no local web server, and everything runs on your own computer.

- **Editable slides** (default): each slide is rebuilt from PowerPoint text boxes and shapes, so you can change words, colours and boxes. Charts and images come in as pictures.
- **Exact pictures**: each slide is a picture that matches the page pixel for pixel.
- Keeps the deck's **slide transition** (CSS transitions or animations, reveal.js settings) and its **position dots, slide counter or progress bar**, on every slide in the right state.
- Speaker notes come from `<aside class="notes">`.

## Download and set up

| | Folder | Set up once | Then open |
| --- | --- | --- | --- |
| Windows 10/11 | [`windows/`](windows/) | double-click `setup.bat` | `DeckDrop.exe` |
| macOS 11+ | [`mac/`](mac/) | right-click `Set up DeckDrop.command`, Open | `DeckDrop.app` |

Both need Python 3.10 or newer, and Google Chrome is recommended (without it, setup downloads a private Chromium). Setup keeps everything in a `.venv` folder next to the app; nothing is installed system-wide. Each folder's README has the details and manual steps.

The Windows version has been tested on Windows 11. The Mac version is written to match it but has not been tested on a Mac yet; `mac/README.md` lists what to check on the first run.

## What's here

- `windows/` and `mac/`: the same app (`app.py`, `html2pptx.py`, `editable.py`, `static/`) with each system's setup and launcher.
- `test-decks/`: two small decks used to check transition and indicator detection (a reveal.js deck, which loads reveal.js from a CDN, and a CSS keyframes deck).

## Updates

DeckDrop updates itself from this repository's GitHub Releases. It looks shortly after it opens and then every few hours, tells you when a new version is out, and **Update now** installs it and reopens DeckDrop. Turn the automatic check off, or check right away, under **Updates** in the top bar. Publishing a release is described in [RELEASING.md](RELEASING.md).

Command line, without the window: `python html2pptx.py deck.html -o deck.pptx [--editable] [--no-transitions] [--no-indicators]`.

## Licence

MIT. See [LICENSE](LICENSE).
