"""Create a reproducible Termux archive. Run from the repository root."""
import hashlib
from pathlib import Path
import zipfile

archive = Path("../xeno-1932.zip")
files = ["replica.js", "unified_memory.py", "XenoAi.js", "failover.js", "termux-voip/pair.py", "webhook_xeno.py",
         "text_failover.py", "guest_topics.py", "link_analyzer.py", "requirements.txt",
         ".env.termux.example", "start_termux.sh", "update_termux.py", "static/index.html",
         "static/icon.svg", "static/service-worker.js", "static/manifest.webmanifest", "whatsapp_calls.js", "family_nickname.js", "group_mentions.js",
         "package.json", "package-lock.json", "tests/test_whatsapp_calls.js",
         "termux-voip/start.sh", "termux-voip/supervise.py"]
with zipfile.ZipFile(archive, "w") as z:
    for file in files:
        dest = file.removeprefix("termux-voip/")
        z.writestr(zipfile.ZipInfo(dest), Path(file).read_bytes().replace(b"\r\n", b"\n"),
                   compress_type=zipfile.ZIP_DEFLATED)
print(hashlib.sha256(archive.read_bytes()).hexdigest())
