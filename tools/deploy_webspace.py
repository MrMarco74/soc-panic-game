#!/usr/bin/env python3
"""Deployment der PHP-Site auf den Hetzner-Webspace.

Quelle ist `php-site/` — es gibt keinen Build-Schritt, die Dateien gehen 1:1
auf den Server. Auf dem Server liegt der Baum so:

    <remote-path>/public/   <- Docroot der Subdomain (game.soc-panic.de)
    <remote-path>/src/ config/ data/ bin/ sql/   <- per .htaccess gesperrt

Uebertragungswege:
- rsync ueber SSH (Port 222, Standard, schnell und atomar)
- SFTP ueber SSH (Port 222)
- FTPS (Port 21) — noetig fuer einen eigenen FTP-User ohne SSH-Zugang

Angelehnt an tools/deploy_to_hetzner.py aus stresserbse-the-game.
"""

import argparse
import fnmatch
import ftplib
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "php-site"

DEFAULT_SSH_HOST = os.environ.get("HETZNER_HOST", "www209.your-server.de")
DEFAULT_SSH_USER = os.environ.get("HETZNER_USER", "securie")
DEFAULT_SSH_PORT = int(os.environ.get("HETZNER_PORT", "222"))
DEFAULT_SSH_KEY = Path(os.environ.get("HETZNER_KEY", os.path.expanduser("~/.ssh/hetzner")))
DEFAULT_REMOTE_PATH = os.environ.get(
    "SOCPANIC_REMOTE_PATH", "public_html/soc-panic/game/"
)
LIVE_BASE_URL = os.environ.get("SOCPANIC_LIVE_URL", "https://game.soc-panic.de/")

# Diese Pfade duerfen NIE hochgeladen werden.
# config/config.php traegt die produktiven DB-Zugangsdaten und liegt
# ausschliesslich auf dem Server — ein Upload wuerde sie ueberschreiben.
EXCLUDES = [
    "config/config.php",
    "config/config.test.php",
    "public/dev-router.php",
    "tests/",
    "testmanager/",
    ".git/",
    "__pycache__/",
    "*.pyc",
    ".DS_Store",
]


def log(msg: str, color: str = "32"):
    print(f"\033[{color}m=== {msg} ===\033[0m")


def is_excluded(rel_path: str) -> bool:
    """rel_path ist POSIX-relativ zu php-site/, z. B. 'public/js/game.js'."""
    for pattern in EXCLUDES:
        if pattern.endswith("/"):
            prefix = pattern.rstrip("/")
            if rel_path == prefix or rel_path.startswith(prefix + "/"):
                return True
            # Verzeichnisnamen auch tiefer im Baum treffen (__pycache__/)
            if f"/{prefix}/" in f"/{rel_path}":
                return True
        elif fnmatch.fnmatch(rel_path, pattern) or fnmatch.fnmatch(
            os.path.basename(rel_path), pattern
        ):
            return True
    return False


def collect_files() -> list[tuple[Path, str]]:
    """(lokale Datei, POSIX-Pfad relativ zu php-site/) fuer alles Erlaubte."""
    out = []
    for root, dirs, files in os.walk(SRC_DIR):
        rel_root = Path(root).relative_to(SRC_DIR)
        dirs[:] = [
            d
            for d in dirs
            if not is_excluded((rel_root / d).as_posix().lstrip("./"))
        ]
        for f in sorted(files):
            rel = (rel_root / f).as_posix()
            if rel.startswith("./"):
                rel = rel[2:]
            if not is_excluded(rel):
                out.append((Path(root) / f, rel))
    return sorted(out, key=lambda x: x[1])


def run_cmd(cmd: list[str], cwd: Path = ROOT_DIR):
    print(f"-> {' '.join(str(c) for c in cmd)}")
    import subprocess

    subprocess.run(cmd, cwd=cwd, check=True)


def deploy_rsync(remote_path: str, dry_run: bool, delete: bool):
    log(f"Deploy via rsync (SSH Port {DEFAULT_SSH_PORT})")
    if not DEFAULT_SSH_KEY.exists():
        print(f"Warnung: SSH-Key {DEFAULT_SSH_KEY} nicht gefunden.")

    cmd = [
        "rsync",
        "-avz",
        "--progress",
        "--itemize-changes",
        # Inhaltsvergleich statt Zeitstempel: lokale mtimes weichen nach jedem
        # Checkout ab, ohne -c wuerde jeder Lauf alle 104 Dateien neu schicken.
        "--checksum",
        # Lokale Dateien sind oft 0600; ohne chmod landen sie unlesbar auf
        # dem Server und der Webserver antwortet mit 403.
        "--chmod=D755,F644",
        "-e",
        f"ssh -p {DEFAULT_SSH_PORT} -i {DEFAULT_SSH_KEY} -o StrictHostKeyChecking=accept-new",
    ]
    for pattern in EXCLUDES:
        cmd += ["--exclude", pattern]
    if dry_run:
        cmd.append("--dry-run")
    if delete:
        cmd.append("--delete")

    cmd += [str(SRC_DIR) + "/", f"{DEFAULT_SSH_USER}@{DEFAULT_SSH_HOST}:{remote_path}"]
    run_cmd(cmd)


def deploy_sftp(remote_path: str, dry_run: bool):
    log(f"Deploy via SFTP (Port {DEFAULT_SSH_PORT})")
    files = collect_files()
    dirs = sorted({str(Path(rel).parent) for _, rel in files if Path(rel).parent != Path(".")})

    commands = [f"-mkdir {remote_path}", f"cd {remote_path}"]
    for d in dirs:
        commands.append(f"-mkdir {d}")
    for local_file, rel in files:
        commands.append(f"put {local_file} {rel}")

    if dry_run:
        print(f"SFTP Dry-Run: {len(files)} Dateien, {len(dirs)} Verzeichnisse")
        for _, rel in files:
            print(f"  {rel}")
        return

    batch_file = ROOT_DIR / ".sftp_batch"
    batch_file.write_text("\n".join(commands) + "\nexit\n", encoding="utf-8")
    try:
        run_cmd(
            [
                "sftp",
                "-b",
                str(batch_file),
                "-P",
                str(DEFAULT_SSH_PORT),
                "-i",
                str(DEFAULT_SSH_KEY),
                "-o",
                "StrictHostKeyChecking=accept-new",
                f"{DEFAULT_SSH_USER}@{DEFAULT_SSH_HOST}",
            ]
        )
    finally:
        batch_file.unlink(missing_ok=True)


def deploy_ftps(remote_path: str, dry_run: bool):
    log("Deploy via FTPS (Port 21)")
    ftp_user = os.environ.get("HETZNER_FTP_USER", DEFAULT_SSH_USER)
    ftp_pass = os.environ.get("HETZNER_FTP_PASS")
    files = collect_files()

    if dry_run:
        print(f"FTP Dry-Run: {len(files)} Dateien nach {remote_path} als {ftp_user}")
        for _, rel in files:
            print(f"  {rel}")
        return

    if not ftp_pass:
        sys.exit("Fehler: HETZNER_FTP_PASS wird fuer den FTP-Weg benoetigt.")

    print(f"Verbinde zu {DEFAULT_SSH_HOST}:21 als {ftp_user} ...")
    ftp = ftplib.FTP_TLS(DEFAULT_SSH_HOST, timeout=30)
    ftp.login(user=ftp_user, passwd=ftp_pass)
    ftp.prot_p()

    made = set()

    def ensure_dir(path_str: str):
        parts = [p for p in path_str.split("/") if p and p != "."]
        curr = ""
        for part in parts:
            curr = f"{curr}/{part}" if curr else part
            if curr in made:
                continue
            try:
                ftp.mkd(curr)
            except ftplib.error_perm:
                pass
            made.add(curr)

    base = remote_path.rstrip("/")
    ensure_dir(base)
    for local_file, rel in files:
        remote_file = f"{base}/{rel}"
        ensure_dir(str(Path(remote_file).parent))
        with open(local_file, "rb") as fp:
            print(f"  FTP -> {rel}")
            ftp.storbinary(f"STOR {remote_file}", fp)

    ftp.quit()
    log("FTP-Upload fertig")


def verify_live_url() -> bool:
    log("Pruefe Live-Endpunkte", "35")
    ok = True
    for url in [LIVE_BASE_URL, f"{LIVE_BASE_URL}css/game.css", f"{LIVE_BASE_URL}js/game.js"]:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                print(f"  [OK]   {url} -> HTTP {resp.status}")
        except Exception as e:
            print(f"  [WARN] {url} -> {e}")
            ok = False

    # Der App-Baum darf nicht ausgeliefert werden.
    for url in [f"{LIVE_BASE_URL}../src/Config.php", f"{LIVE_BASE_URL}../config/config.php"]:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read(200)
                print(f"  [FEHLER] {url} ist erreichbar (HTTP {resp.status}, {len(body)} Bytes)")
                ok = False
        except urllib.error.HTTPError as e:
            print(f"  [OK]   {url} -> HTTP {e.code} (gesperrt)")
        except Exception as e:
            print(f"  [OK]   {url} -> {e}")
    return ok


def main():
    p = argparse.ArgumentParser(description="php-site/ auf den Hetzner-Webspace deployen.")
    p.add_argument("--method", choices=["rsync", "sftp", "ftp"], default="rsync")
    p.add_argument("--remote-path", default=DEFAULT_REMOTE_PATH)
    p.add_argument("--dry-run", action="store_true", help="Nur zeigen, nichts aendern.")
    p.add_argument(
        "--delete",
        action="store_true",
        help="Fremde Dateien auf dem Server entfernen (nur rsync, mit Bedacht).",
    )
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--list", action="store_true", help="Zu uebertragende Dateien auflisten.")
    args = p.parse_args()

    if args.verify_only:
        sys.exit(0 if verify_live_url() else 1)

    if args.list:
        files = collect_files()
        for _, rel in files:
            print(rel)
        print(f"\n{len(files)} Dateien")
        return

    if not SRC_DIR.is_dir():
        sys.exit(f"Fehler: {SRC_DIR} existiert nicht.")

    remote_path = args.remote_path.strip()
    if not remote_path.endswith("/"):
        remote_path += "/"

    t0 = time.time()
    if args.method == "rsync":
        deploy_rsync(remote_path, args.dry_run, args.delete)
    elif args.method == "sftp":
        deploy_sftp(remote_path, args.dry_run)
    else:
        deploy_ftps(remote_path, args.dry_run)

    if not args.dry_run:
        verify_live_url()

    log(f"Fertig in {time.time() - t0:.1f}s — {LIVE_BASE_URL}")


if __name__ == "__main__":
    main()
