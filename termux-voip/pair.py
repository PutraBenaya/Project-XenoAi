"""Install the verified backend payload and configure the local coordinator."""
from pathlib import Path
from getpass import getpass
import os
import re

from update_termux import install

def configure(old):
    existing = re.search(r"(?m)^XENO_PAIR_KEY=([a-f0-9]{32})$",old)
    key = getpass("Kode pasangan VM (32 karakter, tersembunyi, Enter untuk kode lama) ").lower().strip()
    if not key and existing:
        key = existing.group(1)
    if not re.fullmatch(r"[a-f0-9]{32}",key):
        raise SystemExit("Kode tidak valid. Gunakan kode pasangan dari laptop, bukan API key.")
    if existing and existing.group(1) != key:
        raise SystemExit("Kode lama berbeda. Periksa pengaturan VM sebelum mengganti pasangan.")
    previous = re.search(r"(?m)^XENO_ALERT_JID=(\d+)@s\.whatsapp\.net$",old)
    alert = input("Nomor WhatsApp owner untuk notifikasi perpindahan (628..., Enter pertahankan) ").strip()
    if not alert and previous:
        alert = previous.group(1)
    if alert and not re.fullmatch(r"[1-9][0-9]{7,14}",alert):
        raise SystemExit("Nomor harus dalam format internasional tanpa +.")
    result = re.sub(r"(?m)^(?:export )?XENO_(?:ROLE|PAIR_KEY|ALERT_JID)=.*\n?", "", old)
    result = result.rstrip("\n") + f"\nXENO_ROLE=phone\nXENO_PAIR_KEY={key}\n"
    if alert:
        result += f"XENO_ALERT_JID={alert}@s.whatsapp.net\n"
    if not re.search(r"(?m)^(?:export )?TAVILY_API_KEY=.+",result):
        search_key = getpass("Kunci Tavily untuk pencarian web (Enter untuk Wikipedia saja) ").strip()
        if search_key:
            if not re.fullmatch(r"[a-zA-Z0-9_-]+",search_key):
                raise SystemExit("Format kunci Tavily tidak valid.")
            result += f"TAVILY_API_KEY={search_key}\n"
    return result

if __name__ == "__main__":
    os.umask(0o077)
    target=Path.cwd()
    config=configure((target/".env.termux").read_text())
    install(target,config)
