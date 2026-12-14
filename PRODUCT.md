# DeckDrop: Product Context

## Origin

Some of my decks start life as HTML: a single page with each slide as a section, styled with CSS, sometimes with transitions and position dots. That works well in a browser and badly everywhere a deck actually has to go, because the people receiving it expect a PowerPoint file they can open, present and edit.

DeckDrop began as a small Python tool called HTML to PPTX that captured each slide of an HTML deck into a .pptx. By the time it was installed on my PC it was a local web app: a server on a local port that drove Chrome to capture slides. This repo is the version that came out of a day of turning that into a proper desktop app.

## The user and the job

The user has a slide deck as an HTML page and needs it as a PowerPoint deck. The job is "drop the file in and get a deck that looks the same, and that I can still edit." Looking the same and being editable pull in opposite directions, and most of the product decisions are about that tension.

## Product decisions and tradeoffs

**Render with a real browser.** Both modes render the page in Chromium through Playwright, preferring the installed Chrome and falling back to a private Chromium download. Slides are the outermost `<section>` or `.slide` elements. Decks that stack every slide in the same spot and show one at a time are detected and shown slide by slide before capture. Pages without sections are cut between elements. Speaker notes come from `<aside class="notes">`.

**Two modes: Exact pictures and Editable slides.** Exact mode makes each slide a picture that matches the page pixel for pixel, which was the original approach. That failed the second half of the job: the text in the PowerPoint could not be edited. Editable mode, now the default, reads each element's computed position and style from the rendered page and rebuilds it as native PowerPoint text boxes and shapes, with a background picture only for what cannot be rebuilt. It keeps layout, text styling and line breaks, cards, pills, accent borders, simple bar charts and grids as editable shapes, bullets, links and notes. It does not keep fonts that are embedded in the HTML but not installed (they are swapped for a standard sans, which can change line wraps, and the app names the swapped fonts after each conversion), and SVG charts, gradients and shadows stay as pictures. Exact stays available for when fidelity matters more than editing.

**Carry over what makes it feel like a deck.** Transitions are read from CSS transitions, CSS keyframe animations, reveal.js settings (including per-slide overrides) and `data-transition` attributes, and mapped to PowerPoint's Fade, Push (with direction) or Zoom at the same duration. A one-at-a-time deck with no clue gets a gentle Fade; a plain scrolling page gets none. Position indicators outside the slides (dots, "N / M" counters, thin progress bars) are kept in the right state on every slide, by moving the deck to each slide its own way before capture. Next and previous buttons and keyboard hints are dropped. Both features have switches, and the app shows what it detected.

**A desktop window with no local port.** The web version needed a browser tab and a port. DeckDrop now opens in its own window through pywebview on Edge WebView2 (WebKit on a Mac), and the page calls the converter in-process. On Windows a small C# launcher, compiled by setup with the compiler that ships with Windows, starts the private Python with no console window, the same approach as SnapNote. Save and Browse use native dialogs, a second launch brings the existing window forward, and it follows the system's light or dark mode.

**Nothing installed system-wide.** Setup keeps Python packages in a private `.venv` next to the app. The UI's Linework styles and scripts are bundled, so it works offline.

**Small, purposeful motion.** A slide stack that leans toward the pointer, a tray that opens as a file comes near, a block that drops onto the platform when a file is loaded, an assembly line during conversion, and a progress bar that counts real slides ("11 of 22"). With reduced motion on, the movement stops but the progress bar still fills.

### Rejected or changed

Hiding all navigation chrome before capture was the first fix for clean slides; it was later narrowed so position indicators come back in the right state while buttons and hints stay out. Exact pictures were the default until editability became the requirement. The local web server and browser tab were replaced by a desktop window.

## Build plan

- [x] HTML deck to PowerPoint with Chromium capture
- [x] Stacked one-at-a-time decks captured slide by slide
- [x] Desktop window with no local port, Windows launcher
- [x] Renamed from HTML to PPTX to DeckDrop
- [x] Mac version with a setup script that builds DeckDrop.app
- [x] Editable mode as the default, Exact pictures kept
- [x] Load and convert animations, real progress bar
- [x] Transitions and position indicators carried into PowerPoint
- [x] Command line with `--editable`, `--no-transitions`, `--no-indicators`
- [ ] Test the Mac version on a Mac
- [ ] Test `setup.bat` on a clean machine, including the Chromium download path
- [ ] Settle the app logo and publish it

## What this demonstrates

Naming the core tension in a product (looks identical versus stays editable) and resolving it with two explicit modes instead of a compromise that does neither well. Treating the small cues that make a deck feel like a deck, transitions and position dots, as part of fidelity. Turning a working internal script into something shareable by removing setup friction, while being honest in the docs about what has and has not been tested.
