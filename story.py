"""Turn text into a short, narrated motion print using only local inference."""

import tempfile, wave
from pathlib import Path
from media import speak, run, ffmpeg
from press import render
from providers.local import chat


def make(prompt, out):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        voice, clip = root / "voice.wav", root / "motion.mp4"
        brief = prompt.strip()
        # A written script can be read verbatim. A longer source gets a short voiceover.
        if len(brief.split()) > 38:
            script, _ = chat(
                "gemma3:1b",
                "Write one 22-word documentary narration based on this. No directions, no title, no labels.\n"
                + brief[:5200],
            )
            script = " ".join(script.strip('" ').split()[:38]).rstrip(".,;:") + "."
        else:
            script = brief
        speak(script, voice, "af_heart")
        with wave.open(str(voice)) as f:
            duration = f.getnframes() / f.getframerate()
        scene = render(brief[:1200], clip, True, story=True)
        # Retime the camera move so the last frame lands as narration ends.
        run(
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                str(clip),
                "-i",
                str(voice),
                "-vf",
                f"setpts={max(0.22, duration / 5):.6f}*PTS,fps=24,tpad=stop_mode=clone:stop_duration=1",
                "-c:v",
                "libx264",
                "-threads",
                "3",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(out),
            ]
        )
        return script, round(duration, 1), scene.split(" — ")[0]
