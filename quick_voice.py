"""Local, low-latency WAV rendering. Isolate eSpeak's global callback from Kokoro."""

import ctypes as ct
import os, sys, wave, json
from pathlib import Path


def render(lines, out):
    sys.path.insert(0, str(Path(__file__).parent / "runtime"))
    import espeakng_loader

    engine = ct.CDLL(str(espeakng_loader.get_library_path()))
    rate = engine.espeak_Initialize(
        2, 0, os.fsencode(Path(espeakng_loader.get_data_path()).parent), 0
    )
    if rate <= 0 or engine.espeak_SetVoiceByName(b"en-us") != 0:
        raise RuntimeError("Speech engine unavailable")
    engine.espeak_SetParameter(1, 160, 0)
    engine.espeak_Synth.argtypes = [
        ct.c_char_p,
        ct.c_size_t,
        ct.c_uint,
        ct.c_int,
        ct.c_uint,
        ct.c_uint,
        ct.c_void_p,
        ct.c_void_p,
    ]
    callback = ct.CFUNCTYPE(ct.c_int, ct.POINTER(ct.c_short), ct.c_int, ct.c_void_p)
    with wave.open(str(out), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))

        @callback
        def write(samples, count, _):
            if samples and count > 0:
                wav.writeframesraw(ct.string_at(samples, 2 * count))
            return 0

        engine.espeak_SetSynthCallback(write)
        for i, line in enumerate(lines, 1):
            raw = line.encode("utf8")
            if (
                engine.espeak_Synth(raw, len(raw) + 1, 0, 1, 0, 1 | 0x1000, None, None)
                != 0
            ):
                raise RuntimeError("Unable to synthesise speech")
            print(i, flush=True)
        if wav.getnframes() == 0:
            raise RuntimeError("No speech generated")
    engine.espeak_Terminate()


if __name__ == "__main__":
    render(json.loads(sys.stdin.buffer.read()), sys.argv[1])
