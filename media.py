"""Offline perception, speech, and a bounded FFmpeg bridge."""

import functools, threading, subprocess, os, sys
from pathlib import Path
from PIL import Image, ImageOps
import numpy as np

sys.path.insert(0, str(Path(__file__).parent / "runtime"))
from imageio_ffmpeg import get_ffmpeg_exe

ffmpeg = get_ffmpeg_exe()
lock = threading.RLock()
voice_lock = threading.RLock()
Image.MAX_IMAGE_PIXELS = 30_000_000


def run(args, **kw):
    return subprocess.run(
        args,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=100,
        **kw,
    ).stdout


def convert(src, *opts):
    return run(
        [
            ffmpeg,
            "-loglevel",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(src),
            *opts,
            "pipe:1",
        ]
    )


@functools.lru_cache()
def voice_engine():
    import onnxruntime as ort, ctypes as ct, espeakng_loader, json

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    session = ort.InferenceSession(
        "models/kokoro-v1.0.int8.onnx", opts, providers=["CPUExecutionProvider"]
    )
    engine = ct.CDLL(str(espeakng_loader.get_library_path()))
    engine.espeak_Initialize(
        2, 0, os.fsencode(Path(espeakng_loader.get_data_path()).parent), 0
    )
    engine.espeak_SetVoiceByName(b"en-us")
    engine.espeak_TextToPhonemes.restype = ct.c_char_p
    return (
        session,
        engine,
        json.loads(Path("models/vocab.json").read_text(encoding="utf8"))["vocab"],
    )


def speech_sections(text, limit=205):
    """Group narration at sentence boundaries, splitting long sentences at spaces."""
    import re, textwrap

    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}\s+|[-*+]\s+|>{1,3}\s*)", "", text)
    text = text.replace("**", "").replace("`", "").replace("\x00", " ")
    sections = []
    for sentence in re.split(r"(?<=[.!?])\s+|[\r\n]+", text):
        for part in textwrap.wrap(sentence, limit, break_on_hyphens=False):
            if not any(c.isalnum() for c in part):
                continue
            if sections and len(sections[-1]) + len(part) + 1 <= limit:
                sections[-1] += " " + part
            else:
                sections.append(part)
    return sections


def speak(text, out, voice, progress=None):
    import wave, ctypes as ct

    lines = speech_sections(text)
    if not lines:
        raise ValueError("Enter pronounceable English text.")
    if progress:
        progress({"part": 0, "total": len(lines)})
    tmp = out.with_suffix(".partial")
    if voice == "Quick English":
        import json

        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("quick_voice.py")),
                    str(tmp),
                ],
                input=json.dumps(lines).encode(),
                creationflags=flags,
            )
            tmp.replace(out)
            if progress:
                progress({"part": len(lines), "total": len(lines)})
            return
        finally:
            tmp.unlink(missing_ok=True)
    try:
        with voice_lock:
            net, engine, vocab = voice_engine()
            with np.load("models/voices-v1.0.bin") as voices_file:
                style = voices_file[voice]
            with wave.open(str(tmp), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", ""))
                for i, line in enumerate(lines, 1):
                    ptr = ct.c_char_p(line.encode())
                    chunks = []
                    while ptr.value:
                        before = ptr.value
                        ipa = engine.espeak_TextToPhonemes(ct.byref(ptr), 1, 2)
                        if ipa:
                            chunks.append(ipa.decode())
                        if ptr.value == before:
                            raise RuntimeError("Phonemiser stalled")
                    phonemes = (
                        ", ".join(chunks)
                        .replace("t\u0283", "\u02a7")
                        .replace("d\u0292", "\u02a4")
                    )
                    seq = [vocab[c] for c in phonemes if c in vocab]
                    if not seq:
                        raise ValueError("Enter pronounceable English text.")
                    for offset in range(0, len(seq), 500):
                        block = seq[offset : offset + 500]
                        samples = net.run(
                            None,
                            dict(
                                tokens=np.array([[0, *block, 0]], np.int64),
                                style=style[len(block)].reshape(1, 256),
                                speed=np.array([1.0], np.float32),
                            ),
                        )[0]
                        if not samples.size or not np.isfinite(samples).all():
                            raise RuntimeError("Speech engine returned invalid samples")
                        wav.writeframes(
                            (samples.clip(-1, 1) * 32767).astype("<i2").tobytes()
                        )
                    if progress:
                        progress({"part": i, "total": len(lines)})
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)


def voices():
    return ["Quick English"] + (
        ["af_heart", "am_michael", "af_bella", "am_fenrir"]
        if Path("models/voices-v1.0.bin").exists()
        and Path("models/kokoro-v1.0.int8.onnx").exists()
        else []
    )


@functools.lru_cache()
def model(kind):
    import torch

    torch.set_num_threads(4)
    from transformers import (
        AutoProcessor,
        WhisperForConditionalGeneration,
        AutoModelForImageTextToText,
    )

    folder = "models/" + kind
    cls = (
        WhisperForConditionalGeneration
        if kind == "speech"
        else AutoModelForImageTextToText
    )
    processor = AutoProcessor.from_pretrained(folder, local_files_only=True)
    if kind == "vision":
        # Input images are already bounded. Avoid upscaling to 2048 and running a grid of redundant crops.
        processor.image_processor.size = {"longest_edge": 512}
        processor.image_processor.do_image_splitting = False
    return processor, cls.from_pretrained(
        folder, local_files_only=True, dtype=torch.float32
    ).eval()


def transcribe(src):
    audio = np.frombuffer(
        convert(src, "-t", "120", "-ac", "1", "-ar", "16000", "-f", "f32le"),
        dtype="<f4",
    ).copy()
    with lock:
        proc, net = model("speech")
        parts = []
        for pos in range(0, len(audio), 480000):
            samples = audio[pos : pos + 480000]
            if np.max(abs(samples)) < 0.003:
                continue
            features = proc(
                samples, sampling_rate=16000, return_tensors="pt"
            ).input_features
            parts.append(
                proc.batch_decode(
                    net.generate(features, max_new_tokens=200), skip_special_tokens=True
                )[0].strip()
            )
        if not parts:
            raise ValueError("No speech detected.")
        return " ".join(parts), round(len(audio) / 16000, 1)


def see(image, prompt, clip=False):
    with lock:
        proc, net = model("vision")
        image = ImageOps.exif_transpose(image).convert("RGB")
        width, height = image.size
        image.thumbnail((512, 512))
        messages = [
            {
                "role": "user",
                "content": [{"type": "image"}, {"type": "text", "text": prompt}],
            }
        ]
        q = proc.apply_chat_template(
            messages, add_generation_prompt=True, tokenize=False
        )
        inputs = proc(text=q, images=[image], return_tensors="pt")
        ids = net.generate(
            **inputs,
            max_new_tokens=36 if clip else 80,
            do_sample=False,
            repetition_penalty=1.12,
        )
        caption = proc.batch_decode(
            ids[:, inputs.input_ids.shape[1] :], skip_special_tokens=True
        )[0].strip()
        if not caption.endswith((".", "!", "?")) and ". " in caption:
            caption = caption.rsplit(". ", 1)[0] + "."
        if clip:
            return caption
        quant = image.resize((96, 96)).quantize(colors=5)
        rgb = quant.getpalette()
        colours = [
            "#%02X%02X%02X" % tuple(rgb[i * 3 : i * 3 + 3])
            for _, i in sorted(quant.getcolors(), reverse=True)[:4]
        ]
        return (
            caption
            + f"\n\n**Image data**  {width} x {height} px. Dominant colours: "
            + ", ".join(colours)
            + "."
        )


def inspect_clip(src):
    import cv2

    cap = cv2.VideoCapture(str(src))
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    if count < 1 or count / fps > 120:
        cap.release()
        raise ValueError("Choose a playable clip up to two minutes long.")
    notes = []
    try:
        for f in [0.12, 0.5, 0.86]:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(count * f))
            ok, bgr = cap.read()
            if ok:
                desc = see(
                    Image.fromarray(bgr[:, :, ::-1]),
                    "Describe the main scene in one short sentence.",
                    clip=True,
                )
                notes.append(f"{count * f / fps:.1f}s: {desc}")
    finally:
        cap.release()
    if not notes:
        raise ValueError("Could not read frames. Try an MP4.")
    try:
        notes.append("Transcript: " + transcribe(src)[0])
    except (ValueError, subprocess.CalledProcessError):
        pass
    return "\n".join(notes), round(count / fps, 1)
