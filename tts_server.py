import io
import os
import re
import threading

import numpy as np
import soundfile as sf
import torch
from flask import Flask, Response, jsonify, request
from omnivoice import OmniVoice

# ---------- Konfigurasi ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REF_AUDIO = os.path.join(BASE_DIR, "ref.wav")

# Isi persis dengan kalimat yang diucapkan di ref.wav
REF_TEXT = "halo aku lagi siap bantu kamu hari ini, jadi bilang aja kalo ada yang perlu dikerjakan"

PORT = 5001
MAX_CHARS = 500
SAMPLE_RATE = 24000

app = Flask(__name__)
gen_lock = threading.Lock()


def load_model():
    if torch.cuda.is_available():
        device, dtype = "cuda:0", torch.float16
    elif torch.backends.mps.is_available():
        device, dtype = "mps", torch.float16
    else:
        device, dtype = "cpu", torch.float32

    print(f"Memuat OmniVoice di {device} ...")
    model = OmniVoice.from_pretrained(
        "k2-fsa/OmniVoice",
        device_map=device,
        dtype=dtype,
    )
    print("OmniVoice siap.")
    return model


model = None


def clean_text(text):
    text = text.split("Sumber:")[0]
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*_`#>]", "", text)
    text = re.sub(r"\s+", " ", text).strip()

    if len(text) > MAX_CHARS:
        cut = text[:MAX_CHARS]
        end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
        text = cut[: end + 1] if end > 80 else cut
    return text


@app.post("/tts")
def tts():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")

    if not isinstance(text, str) or not clean_text(text):
        return jsonify({"error": "teks kosong"}), 400

    text = clean_text(text)

    try:
        with gen_lock:
            audio = model.generate(
                text=text,
                ref_audio=REF_AUDIO,
                ref_text=REF_TEXT,
            )

        wav = audio[0]
        if hasattr(wav, "detach"):
            wav = wav.detach().cpu().float().numpy()
        wav = np.squeeze(wav)

        buf = io.BytesIO()
        sf.write(buf, wav, SAMPLE_RATE, format="WAV")
        return Response(buf.getvalue(), mimetype="audio/wav")

    except Exception as error:
        print("TTS error:", error)
        return jsonify({"error": "gagal membuat suara"}), 500


if __name__ == "__main__":
    if not os.path.exists(REF_AUDIO):
        raise SystemExit(f"File referensi tidak ditemukan: {REF_AUDIO}")

    model = load_model()
    print(f"\nXeno TTS berjalan di http://127.0.0.1:{PORT}\n")
    app.run(host="127.0.0.1", port=PORT, debug=False)