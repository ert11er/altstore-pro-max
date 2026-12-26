# AltStore Pro Max

Aggregates multiple AltStore / SideStore / ESign source feeds into a single merged `list.json`, plus per-category JSON files.

## What it does

- Reads source feed URLs from `list.txt`
- Fetches each source and collects apps (direct fetch, with FlekStore `repo/get-json` fallback)
- Skips PAL, paywalled, closed-source, and PAL-only entries
- Removes duplicate apps by `bundleIdentifier` (keeps newest version)
- Writes `list.json` and `categories/<category>.json`

## Repo layout

```text
.
├── .github/workflows/ua.yml   # Scheduled build + auto-commit
├── scripts/
│   ├── build_source.py        # Merge/generate script
│   └── flekstore_api.py       # FlekStore API client (HAR-derived)
├── categories/                # Generated per-category sources
├── list.txt                   # Source feed URLs (one per line)
└── README.md
```

## Usage

1. Add or remove source URLs in `list.txt` (one URL per line, `#` for comments).
2. Install dependency and run the generator:

```bash
pip install requests
python scripts/build_source.py
```

3. Outputs: `list.json` and `categories/*.json`.

## GitHub Actions

The workflow in `.github/workflows/ua.yml` runs on a schedule and on manual dispatch, regenerates outputs, and commits them.
