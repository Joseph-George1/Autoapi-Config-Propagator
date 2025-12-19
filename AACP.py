import argparse
import os
import re
import shutil
import logging
import zipfile
import datetime
import requests as rq
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(message)s")

# optional color support
try:
    import colorama
    from colorama import Fore, Style

    colorama.init()
except Exception:
    class _NoColor:
        RESET = ''
    Fore = Style = _NoColor()


def fetch_ip() -> str:
    response = rq.get("https://api.ipify.org?format=text", timeout=10)
    response.raise_for_status()
    return response.text.strip()


def store_ip(ip_address: str, filename: str = "ip_address.txt") -> None:
    p = Path(filename)
    existing_ip = ""
    if p.exists():
        existing_ip = p.read_text(encoding="utf-8").strip()
    if existing_ip != ip_address:
        p.write_text(ip_address, encoding="utf-8")


_ipv4_re = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")


def _valid_ipv4(ip: str) -> bool:
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        try:
            n = int(part)
        except ValueError:
            return False
        if not (0 <= n <= 255):
            return False
    return True


def find_ipv4s(text: str):
    found = set(m.group(0) for m in _ipv4_re.finditer(text))
    return {ip for ip in found if _valid_ipv4(ip)}


def is_binary_file(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            chunk = f.read(1024)
            if b"\0" in chunk:
                return True
    except Exception:
        return True
    return False


def replace_ips_in_text(text: str, new_ip: str):
    ips = find_ipv4s(text)
    replaced = {}
    if not ips:
        return text, replaced
    # Replace only IPs that differ from new_ip
    def _repl(match):
        ip = match.group(0)
        if not _valid_ipv4(ip):
            return ip
        if ip == new_ip:
            return ip
        replaced[ip] = replaced.get(ip, 0) + 1
        return new_ip

    new_text = _ipv4_re.sub(_repl, text)
    return new_text, replaced


def replace_selected_ips_in_text(text: str, new_ip: str, selected_ips: set):
    replaced = {}

    def _repl(match):
        ip = match.group(0)
        if ip in selected_ips and ip != new_ip:
            replaced[ip] = replaced.get(ip, 0) + 1
            return new_ip
        return ip

    new_text = _ipv4_re.sub(_repl, text)
    return new_text, replaced


def process_file(path: Path, new_ip: str, dry_run: bool = True, backup_zip: zipfile.ZipFile = None, root: Path = None, safe_mode: bool = False):
    if not path.is_file():
        return {}
    if is_binary_file(path):
        logging.debug(f"Skipping binary file: {path}")
        return {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        logging.debug(f"Could not read file as text: {path}")
        return {}
    # detect IPs present in file (excluding the new_ip)
    ips_in_file = {ip for ip in find_ipv4s(text) if ip != new_ip}
    if not ips_in_file:
        return {}

    # build counts for dry-run display
    counts = {}
    for ip in ips_in_file:
        counts[ip] = sum(1 for m in _ipv4_re.finditer(text) if m.group(0) == ip)

    if dry_run:
        logging.info(f"[DRY RUN] Would replace in {path}: {', '.join(sorted(ips_in_file))}")
        return counts

    # if safe_mode, ask per-IP
    selected = set()
    if safe_mode:
        for ip in sorted(ips_in_file):
            try:
                prompt = (
                    f"{Fore.CYAN}{Style.BRIGHT}Replace {ip}{Style.RESET_ALL} with "
                    f"{Fore.GREEN}{new_ip}{Style.RESET_ALL} in {Fore.YELLOW}{path}{Style.RESET_ALL}? (y/n): "
                )
                ans = input(prompt).strip().lower()
            except (KeyboardInterrupt, EOFError):
                logging.info(f"Skipping {path} (no input)")
                return {}
            if ans in ("y", "yes"):
                selected.add(ip)
            else:
                logging.info(f"Skipped replacing {ip} in {path}")
    else:
        selected = ips_in_file

    if not selected:
        return {}

    new_text, replaced = replace_selected_ips_in_text(text, new_ip, selected)

    # perform backup into single archive if provided
    if backup_zip is not None and root is not None:
        try:
            arcname = path.relative_to(root).as_posix()
            backup_zip.write(path, arcname=arcname)
        except Exception as e:
            logging.warning(f"Could not add {path} to backup archive: {e}")

    try:
        path.write_text(new_text, encoding="utf-8")
        logging.info(f"{Fore.GREEN}Updated{Style.RESET_ALL} {path}: replaced {sum(replaced.values())} IP(s)")
    except Exception as e:
        logging.error(f"Failed to write file {path}: {e}")
    return replaced


def walk_and_replace(root: Path, new_ip: str, dry_run: bool = True, backup: bool = True, safe_mode: bool = False):
    summary = {"files_scanned": 0, "files_changed": 0, "replacements": {}}

    backup_zip = None
    backup_path = None
    if backup:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = root / f"aacp_backup_{ts}.zip"
        try:
            backup_zip = zipfile.ZipFile(backup_path, mode="w", compression=zipfile.ZIP_DEFLATED)
        except Exception as e:
            logging.warning(f"Could not create backup archive {backup_path}: {e}")
            backup_zip = None

    try:
        for dirpath, dirnames, filenames in os.walk(root):
            # skip any previous backup folders
            if ".aacp_backups" in Path(dirpath).parts:
                continue
            for fname in filenames:
                fpath = Path(dirpath) / fname
                # skip the backup archive itself
                if backup_path is not None and fpath == backup_path:
                    continue
                # skip common backup files
                if fpath.suffix == ".bak":
                    continue
                summary["files_scanned"] += 1
                replaced = process_file(fpath, new_ip, dry_run=dry_run, backup_zip=backup_zip, root=root, safe_mode=safe_mode)
                if replaced:
                    summary["files_changed"] += 1
                    for ip, count in replaced.items():
                        summary["replacements"][ip] = summary["replacements"].get(ip, 0) + count
    finally:
        if backup_zip is not None:
            namelist = backup_zip.namelist()
            backup_zip.close()
            if not namelist:
                try:
                    backup_path.unlink()
                except Exception:
                    pass

    return summary


def main():
    parser = argparse.ArgumentParser(description="Recursively replace IP addresses in files with current external IP.")
    parser.add_argument("directory", nargs="?", default=".", help="Root directory to scan")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without writing files")
    parser.add_argument("--no-backup", action="store_true", help="Do not create backup files")
    parser.add_argument("--safe-mode", action="store_true", help="Prompt per-file before applying changes (y/n)")
    parser.add_argument("-i", "--ip", dest="custom_ip", help="Use this IP instead of fetching external IP")
    parser.add_argument("--save-ip", action="store_true", help="Store fetched IP to ip_address.txt")
    args = parser.parse_args()

    root = Path(args.directory).resolve()
    if not root.exists():
        logging.error(f"Directory does not exist: {root}")
        return

    new_ip = None
    if args.custom_ip:
        if not _valid_ipv4(args.custom_ip):
            logging.error(f"Provided IP is not a valid IPv4 address: {args.custom_ip}")
            return
        new_ip = args.custom_ip
        logging.info(f"Using custom IP: {new_ip}")
    else:
        try:
            new_ip = fetch_ip()
        except Exception as e:
            logging.error(f"Failed to fetch external IP: {e}")
            return
        logging.info(f"Fetched external IP: {new_ip}")
    summary = walk_and_replace(root, new_ip, dry_run=args.dry_run, backup=not args.no_backup, safe_mode=args.safe_mode)

    if args.save_ip:
        try:
            store_ip(new_ip)
            logging.info("Saved IP to ip_address.txt")
        except Exception as e:
            logging.warning(f"Failed to save IP: {e}")

    logging.info(f"Scanned {summary['files_scanned']} files; changed {summary['files_changed']} files.")
    if summary["replacements"]:
        for old_ip, cnt in summary["replacements"].items():
            logging.info(f"Replaced {old_ip}: {cnt} occurrence(s)")


if __name__ == "__main__":
    main()




