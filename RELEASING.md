# Publishing a DeckDrop update

DeckDrop checks this repository's **latest GitHub release**. When its tag is newer than the version it runs, it says so (a note in the corner, a card at the top of the page and a dot on **Updates** in the top bar), and **Update now** downloads that release's source code, swaps in the `windows/` or `mac/` files, runs setup again without any prompts and reopens DeckDrop. No built files need to be attached to the release.

Windows and Mac share one version number.

## Steps

1. Raise the version in all three places (for example 3.5 to 3.6):
   - `windows/app.py`: `VERSION = "3.6"`
   - `mac/app.py`: `VERSION = "3.6"`
   - `mac/Set up DeckDrop.command`: `CFBundleVersion` and `CFBundleShortVersionString`
2. Commit and push to `main`.
3. On GitHub, open **Releases > Draft a new release**. Create the tag `v3.6` on `main`, give it a title, and write the notes. The notes appear under "What's new" in the update card, so keep them short and written for people using the app (plain text reads best; Markdown symbols are shown as typed).
4. Click **Publish release**. Open copies pick it up within a few hours, or right away with **Updates > Check now**.

Do not mark it as a pre-release or draft: the app only reads the release GitHub calls "latest". Until the first release is published, GitHub answers "no release" and DeckDrop simply says it is up to date.

## Notes

- A release for one system still updates both, because both read the same tag. If only the Mac changed, Windows simply reinstalls the same code, which is harmless.
- The update keeps `.venv` (setup only installs what changed in `requirements.txt`) and never touches your decks.
- Before installing, the updater copies the current files aside. If copying or setup fails, it puts them back and opens the old version again.
- `update.log` in the DeckDrop folder records every failed check and every install step. `updates.json` holds the **Check for updates automatically** switch.
- Versions before 3.5 have no updater. Update those once by hand: download the repository, copy the `windows/` or `mac/` files over the old ones and run setup again.
