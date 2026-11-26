# DeckDrop for Mac

**HTML in, PowerPoint out.**

DeckDrop is a small Mac app that turns an HTML page into a PowerPoint (.pptx) deck. It opens in its own window: no browser tab, no local web server, no port. Paste HTML, drop in an .html file, or browse to one on your Mac, then choose where to save the .pptx.

Each `<section>` (or element with `class="slide"`) becomes one slide, captured as a picture of exactly what Chrome draws, so fonts, CSS, SVG and images come through unchanged. A page with no sections is cut into slide-sized pieces between elements. `<aside class="notes">` becomes speaker notes. Everything runs on your own Mac; nothing is uploaded.

> **Not yet tested on a Mac.** This pack was written and checked on Windows, where the same app works. The Mac setup script and app launcher are a best guess. If something fails, the manual steps below always work, and the checklist at the end says what to look at.

## What you need first

1. **macOS 11 (Big Sur) or newer.** Apple silicon or Intel.
2. **Python 3.10 or newer** from https://www.python.org/downloads/macos/ (or Homebrew: `brew install python`). The `python3` that comes with the Mac's developer tools is often too old.
3. **Google Chrome** (recommended). Slides are captured with Chrome. Without it, setup downloads a private copy of Chromium (about 150 MB).
4. Internet for the first setup only.

## Set up (once)

1. Unzip and put the **DeckDrop** folder somewhere it can stay, for example your **Applications** folder or **Documents**.
2. Right-click **Set up DeckDrop.command** and choose **Open**, then **Open** again. (macOS asks because the script isn't from the App Store. A plain double-click may only show a warning the first time.)
3. A Terminal window sets things up: a private Python environment in a `.venv` folder (nothing is installed system-wide), the packages, and **DeckDrop.app** in this folder. Press any key when it says it's finished.

## Use

Double-click **DeckDrop.app**. To keep it handy, drag it to the Dock. Leave the app inside the DeckDrop folder, because it runs the files next to it.

1. Pick **Paste HTML**, **Upload file** or **File path**. Use File path (or **Browse…**) when the HTML points to images, CSS or fonts in its own folder, so they load.
2. Choose slide size and sharpness if you like.
3. Click **Convert and save**, pick where to save, and wait a few seconds. Then **Open** the deck or **Show in folder** (reveals it in Finder).

The line drawings move with you: the stack of slides at the top answers your pointer, the tray's dotted outline lowers as you bring a file to it, and once a file is loaded it becomes a solid block that drops onto the tray. While converting, an assembly line turns a block into a deck above a progress bar that counts the slides as they're made. Drag an .html file anywhere onto the window to load it.

**Editable or exact.** The **Slides** setting picks how each slide is made:

- **Editable text and shapes** (default): DeckDrop reads where everything sits on the page and rebuilds the slide from PowerPoint text boxes and shapes, so you can change words, colours and boxes. Text keeps its size, weight, colour, spacing, alignment and links; boxes keep their fill, border and rounded corners. Charts drawn in SVG and images come in as pictures you can move or resize. Anything PowerPoint can't draw itself (gradients, shadows, background images) goes into one picture at the back of the slide.
- **Exact pictures**: each slide is one picture that matches the page pixel for pixel, but its text can't be edited.

Fonts that a page loads from the web, and that aren't installed on your computer, are swapped for one that is. DeckDrop tells you which ones. Install them and convert again to get the real typefaces.

**Transitions and position indicators.** For decks that show one slide at a time, DeckDrop works out how the deck changes slide and gives every PowerPoint slide the closest built-in transition, with the same timing. It reads CSS transitions and CSS keyframe animations on the slides, reveal.js settings (including a different transition on one slide), and `data-transition` attributes. It maps them to Fade, Push (with the right direction) or Zoom, and uses a gentle Fade when it can't tell. Position indicators are kept on every slide in that slide's state: a row of dots or pills (one per slide), a "3 / 22" counter, or a thin progress bar. Next and previous buttons and keyboard hints are left out. In Editable mode the indicators are shapes and text you can change. Two switches turn either feature off, and DeckDrop says what it found after each conversion. A page that simply scrolls gets no transition.

## Manual setup (Terminal)

Open Terminal, type `cd ` (with a space), drag the DeckDrop folder into the window, press Return, then:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Only if Google Chrome is **not** installed:

```bash
.venv/bin/python -m playwright install chromium
```

Start the app:

```bash
.venv/bin/python app.py
```

## Command line (no window)

```bash
.venv/bin/python html2pptx.py deck.html -o deck.pptx --size auto --scale 2 --editable
# add --no-transitions or --no-indicators to leave those out
```

## Try it

`sample.html` here is a 3-slide example. In the app choose **File path**, click **Browse…** and pick `sample.html`. You should get a 3-slide deck: a dark gradient title slide with a speaker note, a cream slide with three cards, and a slide with a red circle.

## If something goes wrong

- **"cannot be opened because it is from an unidentified developer":** right-click the file, choose **Open**, then **Open**. Or allow it in **System Settings > Privacy & Security**.
- **DeckDrop.app does nothing:** look in `deckdrop.log` in this folder. Running `.venv/bin/python app.py` in Terminal also shows the error.
- **Package install fails on pyobjc:** your Python may be too new for the packages. Install Python 3.12 from python.org, delete the `.venv` folder, and run setup again.
- **Conversion fails about a browser:** install Google Chrome, or run the `playwright install chromium` command above.

## What to check on your Mac (first run)

1. Setup finishes without a red `[!]` line, and **DeckDrop.app** appears in the folder with the DeckDrop icon.
2. Double-clicking DeckDrop.app opens a window titled **DeckDrop**, with no Terminal window and no browser tab.
3. The menu bar and Dock say **DeckDrop** (not "Python") and show the DeckDrop icon. If they say Python, it still works; tell me and I'll fix the name.
4. The page follows your Mac's light or dark mode, and the stack of slides moves when you point at it.
5. Converting `sample.html` asks where to save, then makes a 3-slide .pptx that opens in PowerPoint or Keynote, with the note "Note for slide one" on slide 1. In Editable mode, clicking "Three cards" on slide 2 lets you change the words.
6. **Open** opens the deck, and **Show in folder** reveals it in Finder.
7. Opening DeckDrop.app a second time brings the open window forward instead of making a new one.

## What's in this folder

- `Set up DeckDrop.command` one-time setup; it also makes `DeckDrop.app`
- `app.py` the desktop app: a native window (WebKit) showing the app page, which calls Python directly (pywebview). No server, no port.
- `html2pptx.py` the converter, and `editable.py`, which rebuilds slides as text boxes and shapes (the same files as on Windows)
- `static/` the app page, styled with the Linework design system (styles only the app, never your slides). Everything is local, so it works offline.
- `AppIcon.icns`, `app.png` the app icon
- `requirements.txt` Python packages: python-pptx, playwright, pillow, pywebview
- `sample.html` an example deck
