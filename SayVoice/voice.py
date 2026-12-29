"""Local two-language voice profiles. No reference or script is sent to a service."""
import gc
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "120")
import imageio_ffmpeg
import numpy as np
import soundfile as sf

HOME = Path(os.getenv("SAYVOICE_HOME") or Path(os.getenv("LOCALAPPDATA", Path.home())) / "SayVoice")
BASE = "ResembleAI/chatterbox"
PERSIAN = "ramin-mahmoodi/Chatterbox-Persian-Expressive"
VERSIONS = {BASE: "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18",
            PERSIAN: "db2ce3243b6e93af0b3e44bda1287cb530731a24"}
T3 = {"fa": "t3_fa_expressive.safetensors", "ru": "t3_mtl23ls_v2.safetensors"}
CHECKS = {
    T3["fa"]: "6afe503b1b1202633ecaa3bc931358c26769d3532775cd4df1020ff014e53847",
    T3["ru"]: "b1237586127ce98e7800a68e49938eb5092846862aabcb6e17b2fda7889a6c75",
    "s3gen.pt": "9b9ff07e60b20c136e2b1b3d7563a24604e8d2c4c267888d1ee929dd0151d2a3",
    "ve.pt": "4b16d836bc598509860f6fa068165a8bb5e9ac84f05582dfcf278a5a372879f1",
    "grapheme_mtl_merged_expanded_v1.json": "69632f47220a788a52ce2661d096453c5655e9bf25289d89a8d832c46ee07dbf",
}
RATE = 24000
LOCK = threading.Lock()
status = "Ready"
model = None
current = None
device = "cpu"


def profile(lang):
    if lang not in T3:
        raise ValueError("Invalid language")
    return HOME / ("speaker-" + lang + ".pt")


def ffmpeg(data, before, after):
    proc = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
                           "-nostdin", "-protocol_whitelist", "pipe", *before, "-i", "pipe:0",
                           "-vn", *after, "pipe:1"], input=data, capture_output=True, timeout=60)
    if proc.returncode or not proc.stdout:
        raise ValueError("فایل قابل خواندن نیست. از WAV، MP3، M4A یا OGG استفاده کن.")
    return proc.stdout


def reference(data):
    raw = ffmpeg(data, [], ["-t", "16", "-ac", "1", "-ar", str(RATE), "-f", "f32le"])
    w = np.frombuffer(raw, dtype="<f4")
    if len(w) >= 16*RATE:
        raise ValueError("ضبط طولانی است. یک جمله کوتاه‌تر ضبط کن.")
    if not np.isfinite(w).all() or np.max(np.abs(w)) < 0.015:
        raise ValueError("صدا خیلی ضعیف است یا ضبط خالی است.")
    if np.mean(np.abs(w) >= 0.999) > 0.003:
        raise ValueError("صدا اشباع شده. کمی از میکروفون فاصله بگیر.")
    active = np.flatnonzero(np.abs(w) > max(0.008, np.max(np.abs(w)) * 0.03))
    w = w[max(0, active[0]-2400):active[-1]+3600]
    if not 5 <= len(w)/RATE <= 10.1:
        raise ValueError(f"زمان صدا پس از حذف سکوت {len(w)/RATE:.1f} ثانیه است. بین ۵ تا ۱۰ ثانیه ضبط کن.")
    return w * (0.86 / np.max(np.abs(w)))


def parts(text, lang):
    text = text.strip()
    if not text or len(text) > 1500 or not any(c.isalpha() for c in text):
        raise ValueError("متن باید بین ۱ تا ۱۵۰۰ نویسه باشد و شامل کلمه باشد.")
    if re.search(r"\d", text):
        raise ValueError("عددها را با حروف بنویس. Напишите числа словами.")
    if lang == "fa":
        text = text.translate(str.maketrans("يكة؟\u200c", "یکه? "))
    chunks = []
    for line in re.split(r"\n+|(?<=[.!?…])\s+", text):
        line = " ".join(line.split())
        while len(line) > 105:
            k = max(line.rfind(c, 35, 105) for c in "،,؛;:")
            k = k+1 if k >= 0 else line.rfind(" ", 0, 105)
            if k < 1:
                raise ValueError("یک کلمه بیش از حد طولانی است.")
            chunks.append(line[:k].strip())
            line = line[k:].strip()
        if line:
            chunks.append(line)
    return [s for s in chunks if any(c.isalpha() for c in s)]


def weights(lang):
    global status
    from huggingface_hub import hf_hub_download
    folder = HOME / "weights"
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in CHECKS.items():
        if name in T3.values() and name != T3[lang]:
            continue
        path = folder / name
        if not path.exists():
            status = "Download · " + name
            repo = PERSIAN if name == T3["fa"] else BASE
            hf_hub_download(repo, name, revision=VERSIONS[repo], local_dir=folder)
        status = "Verify · " + name
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Invalid model file. Remove and retry: " + name)
    return folder


def engine(lang):
    global model, current, device, status
    if current == lang and model is not None:
        return model
    root = weights(lang)
    status = "Loading · " + lang
    import torch
    from chatterbox import mtl_tts as m
    from safetensors.torch import load_file
    device = "cuda" if torch.cuda.is_available() and not os.getenv("SAYVOICE_CPU") else "cpu"
    torch.set_num_threads(min(6, os.cpu_count() or 2))
    if model is not None:
        model = current = None
        gc.collect()
        if device == "cuda":
            torch.cuda.empty_cache()
    # Use the appropriate T3 directly, with no default speaker and no external Python model code.
    t3 = m.T3(m.T3Config.multilingual())
    t3.load_state_dict(load_file(str(root / T3[lang])), strict=True)
    t3.to(device).eval()
    ve = m.VoiceEncoder()
    gen = m.S3Gen()
    for module, name in [(ve, "ve.pt"), (gen, "s3gen.pt")]:
        module.load_state_dict(torch.load(root / name, map_location="cpu", weights_only=True))
        module.to(device).eval()
    # Only fa/ru are used. Avoid the unrelated Chinese segmenter network download.
    from tokenizers import Tokenizer
    class LocalTokenizer(m.MTLTokenizer):
        def __init__(self, path):
            self.tokenizer = Tokenizer.from_file(str(path))
            self.check_vocabset_sot_eot()
    tok = LocalTokenizer(root / "grapheme_mtl_merged_expanded_v1.json")
    model = m.ChatterboxMultilingualTTS(t3, gen, ve, tok, device)
    current = lang
    return model


def enroll(lang, data):
    global status
    w = reference(data)
    obj = engine(lang)
    status = "Encoding · " + lang
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        wav = Path(tmp) / "ref.wav"
        sf.write(wav, w, RATE)
        try:
            obj.prepare_conditionals(str(wav), exaggeration=0.5)
            prompt = Path(tmp) / "voice.pt"
            obj.conds.to("cpu").save(prompt)
            prompt.replace(profile(lang))
        finally:
            obj.conds = None
    return round(len(w)/RATE, 2)


def synth(lang, text, speed=1.0, style=0.5, fmt="wav"):
    global status
    chunks = parts(text, lang)
    if not profile(lang).exists():
        raise ValueError("اول برای این زبان پروفایل صدا بساز.")
    if not (0.8 <= speed <= 1.2 and 0.3 <= style <= 0.75 and fmt in ("wav", "mp3")):
        raise ValueError("Invalid output settings")
    obj = engine(lang)
    from chatterbox.mtl_tts import Conditionals
    obj.conds = Conditionals.load(profile(lang), map_location="cpu").to(device)
    waves = []
    try:
        for i, sentence in enumerate(chunks):
            status = f"{device.upper()} · {i+1} / {len(chunks)}"
            audio = obj.generate(sentence, language_id="ru" if lang == "ru" else None,
                                 exaggeration=style, cfg_weight=0.5,
                                 temperature=0.58 if lang == "fa" else 0.72)
            w = audio.detach().cpu().numpy().reshape(-1).copy()
            if not np.isfinite(w).all() or len(w) < 2400 or np.max(np.abs(w)) < 0.002:
                raise ValueError(f"Empty audio in part {i+1}. Retry with a shorter sentence.")
            w[:120] *= np.linspace(0, 1, 120)
            w[-120:] *= np.linspace(1, 0, 120)
            if i:
                waves.append(np.zeros(int(RATE * 0.18), dtype="float32"))
            waves.append(w)
    finally:
        obj.conds = None
    wav = np.concatenate(waves)
    wav *= min(3, 0.93 / np.max(np.abs(wav)))
    params = ["-af", f"atempo={speed}"]
    if fmt == "mp3":
        params += ["-codec:a", "libmp3lame", "-b:a", "160k", "-f", "mp3"]
    else:
        params += ["-f", "f32le"]
    out = ffmpeg(wav.astype("<f4").tobytes(), ["-f", "f32le", "-ar", str(RATE), "-ac", "1"], params)
    if fmt == "mp3":
        return out
    buf = io.BytesIO()
    sf.write(buf, np.frombuffer(out, dtype="<f4"), RATE, format="WAV", subtype="PCM_16")
    return buf.getvalue()
