# NEPTUNE — Deployment guide

1. Extract the ZIP and upload the archive contents to the existing GitHub repository, preserving `.github`, `engine`, `data`, `assets` and `tests` folders.
2. Enable GitHub Actions and GitHub Pages. Run the workflow manually once; inspect its logs and generated `data/` files.
3. Open the Pages URL in Safari on iPhone and choose Share → Add to Home Screen.

The PWA refreshes live sources when foregrounded; iOS may suspend background tabs. The scheduled GitHub workflow is not a continuous real-time backend. Confirm ESPN and Polymarket access in the deployed environment before relying on live data.
