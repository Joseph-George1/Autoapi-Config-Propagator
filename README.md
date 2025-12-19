# AutoAPI Config Propagator (AACP)

![Python](https://img.shields.io/badge/python-3.7%2B-blue)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

AutoAPI Config Propagator (AACP) helps locate IPv4 addresses across a project and replace them with a target IP. The target IP can be fetched from the internet (default) or supplied by you. AACP is useful for updating hard-coded API endpoints, local dev hosts, and configuration files when moving or synchronizing environments.

Maintainer: `Joseph-George1`

## Repository & Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/Joseph-George1/autoapi-config-propagator.git
cd autoapi-config-propagator
```

Install runtime dependencies (optional):

```powershell
pip install -r requirements.txt
# or
pip install requests colorama
```

## Why use AACP?
- Replace many hard-coded IPs quickly and consistently.
- Preview changes safely with `--dry-run`.
- Approve changes interactively per IP with `--safe-mode`.
- Keep a single timestamped ZIP backup of all originals.

## Requirements
- Python 3.7+
- `requests` (install with `pip install requests`)
- Optional: `colorama` for colored prompts (`pip install colorama`)

## Quick Start

1. Install dependencies:

```powershell
pip install requests colorama
```

2. Run a dry-run to preview replacements:

```powershell
python AACP.py "<project-root>" --dry-run
```

3. Apply changes with a single backup ZIP (created at the scan root):

```powershell
python AACP.py "<project-root>"
```

## CLI Reference
- `directory` — root path to scan (default: `.`)
- `--dry-run` — show planned replacements without writing files.
- `--no-backup` — do not create a backup archive.
- `-i, --ip <IP>` — supply a custom IPv4 address (validated) instead of fetching.
- `--safe-mode` — prompt interactively per IP (y/n) before replacing.
- `--save-ip` — save fetched IP to `ip_address.txt`.

## Examples

Dry-run with per-IP interactive choices (no writes):

```powershell
python AACP.py "<project-root>" --dry-run --safe-mode
```

Use a custom IP and approve replacements per-IP:

```powershell
python AACP.py "<project-root>" --ip 203.0.113.5 --safe-mode
```

Apply replacements non-interactively and create a backup archive at the scan root:

```powershell
python AACP.py "<project-root>"
```

## Backups
- AACP creates a single ZIP archive at the scan root named `aacp_backup_YYYYMMDD_HHMMSS.zip` containing the original files prior to modification.
- The tool skips scanning common backup folders and `.bak` files to avoid re-processing backups. Remove old backup folders if you want them included in scans.

## Behavior & Notes
- Binary files are skipped (detected by a null byte in the first 1KB).
- The scanner uses a conservative IPv4 regex and numeric validation.
- `--dry-run` previews changes; `--safe-mode` prompts per IP group per file.

## Contributing
- Fork the repo, create a feature branch, and submit a pull request.
- Keep changes focused and add tests when applicable.

## Troubleshooting
- If unexpected files appear in dry-run results, remove old backup folders (for example `.aacp_backups`) from the scan root.
- If fetching the external IP fails, provide a value with `--ip`.

## License

MIT — use at your own risk. Contributions welcome.

## Contact & Support
- Repository: https://github.com/Joseph-George1/autoapi-config-propagator
- Issues: https://github.com/Joseph-George1/autoapi-config-propagator/issues
- Pull requests: submit PRs to the `main` branch; include tests and a short description.
- Maintainer: `Joseph-George1` — reach out via GitHub profile for questions.
