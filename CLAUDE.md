# Notes for Claude (and any other agent) working in this repo

This public repo holds the official apps for MatrixBOX boards. Customers' boards install and
update apps from it, so a merge to `main` is a release. Never put keys, customer data or internal
notes here. (Team members: the company-wide rules are in the private repo `matrixbox/handbook`.)

- Follow `app-design.md` for the LED display and the app's web page.
- Every app says what it does and what its settings are, so the MatrixBOX phone app can read them:
  a `description` in the version file (one plain sentence about what the board shows) and a
  `settings.json` listing every setting (`{"file": "<app>_settings.json", "sections": []}` when there are none: the board needs a file name). An app without
  them is not finished.
- Every change to an app renames its version file (`v1.0NN`) and adds release notes in plain
  words, from the customer's side.
- Boards install from the `dist` branch, which a GitHub Action makes after every push to `main`.
  Check that the Action ran; a failed run leaves the boards on the old version.
- Test on a real board before merging, on the board sizes the app supports (XS 64x32, X 128x32,
  2X 128x64, XL 192x32). XS and 2X have little free flash: keep apps small.
- Never write a UTF-8 byte-order mark into a board file (the board stops booting), and keep a
  file's existing line endings.
- App names stay in English everywhere. An app is not named after a Python module, nor apps,
  fonts or lib.
- Departures: the operators under each country in `departures/operators.json` are in alphabetical
  order by their shown name (accents ignored, not case-sensitive). Put a new operator in its place,
  not at the end. The shop's live demo has a copy of the list (`demo/operators.py` in
  `matrixbox/departures-server`): copy it again in the same order.
