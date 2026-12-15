# DeckDrop Build Log

A chronological record of decisions and observations while building DeckDrop. Newest entries at the bottom.

These entries were reconstructed on 14 December 2026 from the Claude Code build sessions on my Windows PC and the repository's commit history. The tool's earlier life as a command line script happened before those sessions, so it is only summarised. Times are IST.

---

## Entry 1: Installing HTML to PPTX as a shareable tool (25 November 2026, 19:45)

**The starting point was a working web app, not a blank page.** HTML to PPTX was a Python app that served a page on a local port and drove Chrome through Playwright to capture each slide. I asked for it to be installed in its own folder under my Tools directory, with a share pack folder holding the install files and a README, since that is the folder I zip and send to other people. It was installed with its packages in a private `.venv`, reusing the Chrome already on the PC instead of downloading Chromium, and the bundled sample converted to a valid three-slide deck. The share pack's `setup.bat` was only checked on a copy on the same PC, so the path where Chrome is missing was never exercised.

## Entry 2: Every slide was slide 1 (25 November 2026, 19:53)

**My 22-slide deck came out as the first slide 22 times.** The deck stacks all slides in the same spot and hides all but the current one with opacity. The converter treated all 22 as visible and captured whatever was on top. The fix detects stacked slides and shows each one alone before its capture. The same change hid the deck's navigation dots and buttons so they would not appear in the pictures, a choice reversed later (Entry 7). All 22 slides then matched the deck's own print layout pixel for pixel.

## Entry 3: No port, no browser tab (25 November 2026, 22:05)

**I asked whether this could be a self-contained app that does not open a browser and use a port.** SnapNote was the model: a real app window, nothing installed system-wide. The lightest approach that actually removed the port was pywebview on Edge WebView2, which ships with Windows, installed into the app's own `.venv`. The page now calls the converter in-process instead of making web requests, and a small C# launcher built by setup with the Windows compiler starts the private Python without a console. It got native Save and Browse dialogs, Open and Show in folder after a conversion, a single-instance window, light and dark mode, and its own icon. Output was checked pixel-identical to the web version, speaker notes included, with no listening ports. The web version was backed up before being replaced.

## Entry 4: Motion, a new name, and a Mac version (25 November 2026, 22:17)

**I asked for it to be a bit more fun with moving hairline elements, and for a Mac version for my MacBook.** The Linework figure was ported to plain JavaScript so it works offline: a stack of sheets at the top that leans toward the pointer, and a tray in the drop zone whose outline drops in as a file comes near. Dragging a file anywhere onto the window loads it. The app was renamed DeckDrop, with the line "HTML in, PowerPoint out." The Mac pack got `Set up DeckDrop.command`, which builds `DeckDrop.app` around the same Python app, and a README listing what to check on first run. It could not be tested without a Mac.

## Entry 5: Editable slides (25 November 2026, 22:27)

**Picture slides failed the real job: I could not edit the text or the components.** The answer was a second mode rather than replacing the first. Editable mode renders the page in Chrome, reads every element's computed position and style, and rebuilds native PowerPoint text boxes and shapes, keeping a background picture only for what cannot be rebuilt. It became the default, with Exact pictures kept as before. Tested on my 22-slide deck side by side with the HTML, layout, text styles and line breaks, cards and pills, accent borders, bar charts, the timeline grid, bullets, links and notes all came through as editable objects. What did not: fonts embedded in the HTML but not installed are swapped for a standard sans so some lines wrap differently (the app now lists the swapped fonts after each conversion), links show PowerPoint's underline, and SVG charts, gradients and shadows stay as pictures.

## Entry 6: The block, the assembly line and a real progress bar (25 November 2026, 22:39)

**I wanted the loaded file to become a solid block that drops onto the platform, conversion to look like an assembly line, and a progress bar instead of a "Converting" badge.** The block now drops in with a small bounce and lifts away when another file is dragged over. During conversion the drop area becomes an assembly line (block in, press, deck out), and the progress bar counts actual slides before showing "Saving the deck". With reduced motion on there is no fall and the line holds still, but the bar still fills. Along the way it turned out that an earlier claim that the top stack fanned out during conversion was wrong, because that code had never been connected; the assembly line took over that role.

## Entry 7: Transitions and position dots (25 November 2026, 22:52)

**The converted deck had lost the HTML's slide transitions and the pills at the bottom showing deck size and position.** Transitions are now read from CSS transitions, keyframe animations, reveal.js settings including per-slide overrides, and `data-transition` attributes, and mapped to PowerPoint Fade, Push with direction, or Zoom at the same duration. A one-at-a-time deck with no other clue gets a gentle Fade, and a plain scrolling page gets nothing. Floating elements outside the slides are sorted: dots, counters and thin progress bars are kept, buttons and keyboard hints are dropped. To get each slide's indicator right, DeckDrop moves the deck to that slide the deck's own way (its API, its dots or its arrow keys) before capturing. This reverses the earlier choice to hide all navigation chrome. Both features have switches, and the app reports what it found. It was tested on four decks (mine, a reveal.js deck, a CSS keyframes deck and a plain page), each producing the expected transition and indicators or, for the plain page, none. Exact mode stayed pixel-identical, and two of the test decks were saved in `test-decks/`.

## Entry 8: Published (26 November 2026, 11:16)

**The Windows and Mac versions were checked to be in sync before going up.** The shared app files were compared across the Windows pack, the Mac pack and the install, and only the setup scripts and launchers differed, as intended. The repo got `windows/`, `mac/` and `test-decks/` with built files, the `.venv` and logs left out, and the Mac setup script's executable flag kept in git. I chose the MIT licence. The README says plainly that the Mac version has not been tested on a Mac.

## Entry 9: A logo, still open (26 November 2026, 11:42)

**I was surprised the app had no logo yet.** A first mark showed a block dropping onto a stack of slides, mirroring the animation, and was applied to the app icon, title bar and a short opening splash. I wanted it to say more clearly that this is a tool for decks, so new options were drawn: a presentation screen with a chart and a drop arrow, or three fanned slides, with an easel rejected because it did not read at small sizes. No choice is recorded and no logo has been committed to this repo.

## Entry 10: Does the Mac version jump desktops like SnapNote did? (27 November 2026, 09:47)

**I asked whether DeckDrop's Mac version has SnapNote's bug where macOS switches desktops when the window opens.** The cause in SnapNote was switching from a menu bar app to a Dock app as the window opened. DeckDrop is a Dock app from launch and never switches, so that cause does not apply. Opening it from a full-screen app, or reopening it while its window is on another desktop, could look similar. Copying SnapNote's fix was turned down, because it would remove DeckDrop's Dock icon and Command-Tab entry, and the question of which case I had seen was left open.

## Entry 11: About and how to use (15 December 2026)

**I asked for a quick way to see what each app is, what it does and how to use it.** DeckDrop 3.7 has an **About** button in the top bar (also F1 or ?) that opens a Linework card: one line on what DeckDrop is, what it does, four steps from deck to .pptx, a few things worth knowing, the version, the license, a GitHub link and Check for updates. The card comes from `static/linework/about.js`, the same file in every app that has a web page, with each app passing its own words.
