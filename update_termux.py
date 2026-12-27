"""Update an existing Termux backend without replacing WhatsApp or memory."""
import getpass
import os
from pathlib import Path
import re
import shutil
import tempfile

SOURCE = Path(__file__).resolve().parent
FILES = ["unified_memory.py", "webhook_xeno.py", "text_failover.py", "guest_topics.py", "link_analyzer.py",
         "requirements.txt", ".env.termux.example", "start_termux.sh", "update_termux.py",
         "static/index.html", "static/icon.svg", "static/service-worker.js", "static/manifest.webmanifest"]


def find_install():
    override = os.getenv("XENO_DIR")
    candidates = [Path(override).expanduser()] if override else [
        Path.home() / name for name in ("XenoverseAI", "xenoai", "XenoAi", "Project-XenoAi")]
    valid = [p for p in candidates if (p / ".env.termux").is_file() and (p / "webhook_xeno.py").is_file()]
    if len(valid) != 1:
        raise SystemExit("Tentukan satu folder instalasi lama dengan export XENO_DIR=~/nama_folder")
    return valid[0].resolve()


def configure(env):
    if not re.search(r"""(?m)^\s*(?:export\s+)?XENO_AI_PROVIDER\s*=\s*['"]?gemini['"]?\s*(?:#.*)?$""", env):
        print("Konfigurasi provider lama dipertahankan. Fallback memerlukan Gemini.")
        return env
    print("Saat Gemini gagal, Groq dapat menerima pesan, riwayat, dan memori dalam konteks chat.")
    key = getpass.getpass("API key Groq (Enter untuk mempertahankan konfigurasi lama) ").strip()
    if not key:
        return env
    if not re.fullmatch(r"gsk_[A-Za-z0-9_-]+", key):
        raise SystemExit("Format kunci Groq tidak dikenali. File belum diubah.")
    model = input("Model Groq [openai/gpt-oss-120b] ").strip() or "openai/gpt-oss-120b"
    if not re.fullmatch(r"[a-zA-Z0-9./:_-]+", model):
        raise SystemExit("ID model tidak valid.")
    env = re.sub(r"(?m)^[ \t]*(?:export[ \t]+)?XENO_(?:FALLBACK_ENABLED|GROQ_MODEL|GROQ_API_KEY)=.*\n?", "", env)
    return env.rstrip("\n") + f"\nXENO_FALLBACK_ENABLED=true\nXENO_GROQ_MODEL={model}\nXENO_GROQ_API_KEY={key}\n"


def install(target, env):
    backup = Path(tempfile.mkdtemp(prefix=".xeno-backup-", dir=target.parent))
    print("Cadangan lokal", backup)
    files = FILES + [".env.termux"]
    for name in files:
        dest = target / name
        if dest.is_symlink() or dest.resolve().parent not in (target, target / "static"):
            raise SystemExit("Periksa jalur " + name)
        if dest.exists():
            (backup / name).parent.mkdir(exist_ok=True)
            shutil.copy2(dest, backup / name)
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        stage = Path(tmp)
        (stage / "static").mkdir()
        for name in FILES:
            shutil.copyfile(SOURCE / name, stage / name)
        (stage / ".env.termux").write_text(env)
        (stage / ".env.termux").chmod(0o600)
        (target / "static").mkdir(exist_ok=True)
        changed = []
        try:
            for name in files:
                os.replace(stage / name, target / name)
                changed.append(name)
        except OSError:
            for name in reversed(changed):
                if (backup / name).exists():
                    shutil.copy2(backup / name, target / name)
                else:
                    (target / name).unlink()
            raise


if __name__ == "__main__":
    os.umask(0o077)
    target = find_install()
    print("Update backend XenoverseAI V1.9.3.2 di", target)
    install(target, configure((target / ".env.termux").read_text()))
    os.chdir(target)
    os.execlp("bash", "bash", "start_termux.sh")
