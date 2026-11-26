# DeckDrop for Windows

**HTML in, PowerPoint out.**

DeckDrop is a small Windows app that turns an HTML page into a PowerPoint (.pptx) deck. It opens in its own window: no browser tab, no local web server, no port. Paste HTML, drop in an .html file, or browse to one on your PC, then choose where to save the .pptx.

Each `<section>` (or element with `class="slide"`) becomes one slide, captured as a picture of exactly what Chrome draws, so fonts, CSS, SVG and images come through unchanged. A page with no sections is cut into slide-sized pieces between elements. `<aside class="notes">` becomes speaker notes. Everything runs on your own PC; nothing is uploaded.

## What you need first

1. **Windows 10 or 11.** The window uses Microsoft Edge WebView2, which comes with Windows 11 and up-to-date Windows 10.
2. **Python 3.10 or newer.** Get it from https://www.python.org/downloads/ and tick **"Add python.exe to PATH"** in the installer. To check, run `py --version` in PowerShell.
3. **Google Chrome** (recommended). Slides are captured with Chrome. Without it, setup downloads a private copy of Chromium (about 150 MB).
4. Internet for the first setup only (to download the Python packages).

## Set up (once)

> setup.bat is a best guess, tested on one PC (Windows 11, Python 3.14, Chrome). If it fails, use the manual steps below.

1. Put this **DeckDrop** folder wherever you like, for example `D:\Tools\DeckDrop`.
2. Double-click **setup.bat**. It makes a private Python environment in a `.venv` folder here (nothing is installed system-wide), installs the packages into it, and builds **DeckDrop.exe** with the C# compiler that ships inside Windows.

## Use

Double-click **DeckDrop.exe**. To keep it handy, right-click it and choose **Pin to Start**, or **Send to > Desktop (create shortcut)**. Opening it again while it is open just brings the window forward.

1. Pick **Paste HTML**, **Upload file** or **File path**. Use File path (or **Browse…**) when the HTML points to images, CSS or fonts in its own folder, so they load.
2. Choose slide size and sharpness if you like.
3. Click **Convert and save**, pick where to save, and wait a few seconds. Then **Open** the deck or **Show in folder**.

The line drawings move with you: the stack of slides at the top answers your pointer, the tray's dotted outline lowers as you bring a file to it, and once a file is loaded it becomes a solid block that drops onto the tray. While converting, an assembly line turns a block into a deck above a progress bar that counts the slides as they're made. Drag an .html file anywhere onto the window to load it.

**Editable or exact.** The **Slides** setting picks how each slide is made:

- **Editable text and shapes** (default): DeckDrop reads where everything sits on the page and rebuilds the slide from PowerPoint text boxes and shapes, so you can change words, colours and boxes. Text keeps its size, weight, colour, spacing, alignment and links; boxes keep their fill, border and rounded corners. Charts drawn in SVG and images come in as pictures you can move or resize. Anything PowerPoint can't draw itself (gradients, shadows, background images) goes into one picture at the back of the slide.
- **Exact pictures**: each slide is one picture that matches the page pixel for pixel, but its text can't be edited.

Fonts that a page loads from the web, and that aren't installed on your computer, are swapped for one that is. DeckDrop tells you which ones. Install them and convert again to get the real typefaces.

**Transitions and position indicators.** For decks that show one slide at a time, DeckDrop works out how the deck changes slide and gives every PowerPoint slide the closest built-in transition, with the same timing. It reads CSS transitions and CSS keyframe animations on the slides, reveal.js settings (including a different transition on one slide), and `data-transition` attributes. It maps them to Fade, Push (with the right direction) or Zoom, and uses a gentle Fade when it can't tell. Position indicators are kept on every slide in that slide's state: a row of dots or pills (one per slide), a "3 / 22" counter, or a thin progress bar. Next and previous buttons and keyboard hints are left out. In Editable mode the indicators are shapes and text you can change. Two switches turn either feature off, and DeckDrop says what it found after each conversion. A page that simply scrolls gets no transition.

## Manual setup (PowerShell)

Open PowerShell in this folder, then:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Only if Google Chrome is **not** installed:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
```

Start the app without the exe:

```powershell
.\.venv\Scripts\pythonw.exe app.py
```

## Command line (no window)

```powershell
.\.venv\Scripts\python.exe html2pptx.py deck.html -o deck.pptx --size auto --scale 2 --editable
# add --no-transitions or --no-indicators to leave those out
```

`--size` is `auto`, `16:9` or `4:3`. `--scale` (1 to 3) sets image sharpness. Leave out `--editable` for exact pictures.

## Try it

`sample.html` here is a 3-slide example. In the app choose **File path**, click **Browse…** and pick `sample.html`.

## Good to know

- In **Exact pictures** mode, slides are pictures, so their text can't be edited (it is kept as each picture's alt text). Use **Editable** to edit.
- In **Editable** mode, line breaks can shift a little when a font is swapped, and links show PowerPoint's underline.
- Pasted or uploaded HTML can't load images or CSS that sit next to the original file. Use **File path** for those decks.
- **Nothing happens when I open the exe:** look in `deckdrop.log` in this folder for the error. Running `.\.venv\Scripts\python.exe app.py` in PowerShell also shows it.
- **"Could not open its window":** the Microsoft Edge WebView2 Runtime is missing. Install it from Microsoft's WebView2 page, then try again.
- **Conversion fails about a browser:** install Google Chrome, or run the `playwright install chromium` command above.
- **Windows SmartScreen warns about the exe:** it was built on your own PC from `src\Launcher.cs`, which you can read in Notepad.

## What's in this folder

- `DeckDrop.exe` the launcher (built by setup.bat from `src\Launcher.cs`). It starts `app.py` with the Python in `.venv`, with no console window.
- `app.py` the desktop app: a native window showing the app page, which calls Python directly (pywebview). No server, no port.
- `html2pptx.py` the converter, and `editable.py`, which rebuilds slides as text boxes and shapes
- `static/` the app page, styled with the Linework design system (styles only the app, never your slides). `static/linework/figure.js` draws the moving line figures; everything is local, so it works offline.
- `app.ico` the app icon
- `requirements.txt` Python packages: python-pptx, playwright, pillow, pywebview
- `sample.html` an example deck
- `setup.bat` one-time setup
