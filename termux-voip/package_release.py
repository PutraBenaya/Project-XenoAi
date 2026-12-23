"""Create a reproducible bridge-only archive. Run from the repository root."""
import hashlib
from pathlib import Path
import zipfile

archive = Path("../xeno-voip-193.zip")
files = ["XenoAi.js", "whatsapp_calls.js", "family_nickname.js", "group_mentions.js",
         "package.json", "package-lock.json", "tests/test_whatsapp_calls.js",
         "termux-voip/start.sh", "termux-voip/supervise.py"]
with zipfile.ZipFile(archive, "w") as z:
    for file in files:
        dest = file.removeprefix("termux-voip/")
        z.writestr(zipfile.ZipInfo(dest), Path(file).read_bytes().replace(b"\r\n", b"\n"),
                   compress_type=zipfile.ZIP_DEFLATED)
print(hashlib.sha256(archive.read_bytes()).hexdigest())
