from providers import Provider, TEXT
import os, requests, media, json, re
from contextvars import ContextVar

on_token = ContextVar("on_token", default=None)
from PIL import Image
from pathlib import Path


def ollama_url():
    return os.getenv("POLYGEN_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def chat(model, prompt, schema=None):
    if model.startswith("qwen3"):
        prompt += "\n/no_think"
    body = dict(
        model=model,
        messages=[dict(role="user", content=prompt)],
        think=False,
        stream=False,
        options=dict(
            num_predict=840, num_ctx=4096, num_gpu=0, num_thread=5, temperature=0.35
        ),
    )
    target = re.search(r"in (\d+) words, within 10 percent", prompt)
    if target:
        body["options"]["num_predict"] = max(
            110, min(1100, 2 * int(target.group(1)) + 45)
        )
    structured = model.startswith("qwen3") and not schema
    if structured:
        body["messages"][0]["content"] = (
            "Reply ONLY with JSON. Put your final answer in the answer string. "
            + prompt
        )
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
        }
    if schema:
        body.update(format=schema)
    sink = on_token.get()
    if sink and not schema and model.startswith(("gemma3:", "llama3.2:")):
        body["stream"] = True
        chunks = []
        with requests.post(
            ollama_url() + "/api/chat", json=body, stream=True, timeout=(4, 210)
        ) as r:
            r.raise_for_status()
            for raw in r.iter_lines(chunk_size=128):
                if not raw:
                    continue
                event = json.loads(raw)
                if "error" in event:
                    raise RuntimeError("Generation failed")
                token = event.get("message", {}).get("content", "")
                if token:
                    chunks.append(token)
                    sink(token)
                if event.get("done"):
                    return "".join(chunks).strip(), event.get(
                        "prompt_eval_count", 0
                    ) + event.get("eval_count", 0)
        raise RuntimeError("Interrupted generation")
    r = requests.post(ollama_url() + "/api/chat", json=body, timeout=(4, 210))
    r.raise_for_status()
    data = r.json()
    text = data["message"]["content"].split("</think>")[-1].strip()
    if structured:
        text = json.loads(text)["answer"]
    return text, data.get("prompt_eval_count", 0) + data.get("eval_count", 0)


class Adapter(Provider):
    def models(self):
        if self.name == "Ollama":
            records = requests.get(self.url + "/api/tags", timeout=3).json()["models"]
            return {
                r["name"]: TEXT
                + (["Inspect image"] if "vision" in r.get("capabilities", []) else [])
                for r in records
                if "completion" in r.get("capabilities", ["completion"])
                and not r["name"].endswith((":latest", ":cloud", "-cloud"))
            }
        d = {"Printmaker": ["Generate image"], "Motion Press": ["Generate video"]}
        for v in media.voices():
            d[v] = ["Text to speech"]
        if media.voices():
            d["Story Press"] = ["Narrated short"]
        if Path("models/speech/model.safetensors").exists():
            d["Whisper Tiny EN"] = ["Speech to text"]
        if Path("models/vision/model.safetensors").exists():
            d["SmolVLM 256M"] = ["Inspect image"]
            if "Whisper Tiny EN" in d:
                d["SmolVLM + Whisper"] = ["Summarise video"]
        return d

    def run(self, task, model, prompt, src, out):
        if task in TEXT:
            msg, n = chat(model, prompt)
            return msg, n, "tokens", None
        if task == "Text to speech":
            media.speak(prompt, out.with_suffix(".wav"), model, progress=on_token.get())
            return prompt, len(prompt), "characters", ".wav"
        if task == "Speech to text":
            text, secs = media.transcribe(src)
            return text, secs, "seconds", None
        if task == "Inspect image":
            if self.name == "Ollama":
                import base64

                r = requests.post(
                    self.url + "/api/generate",
                    json=dict(
                        model=model,
                        prompt=prompt,
                        images=[base64.b64encode(src.read_bytes()).decode()],
                        stream=False,
                    ),
                    timeout=150,
                )
                r.raise_for_status()
                return r.json()["response"], 1, "image", None
            with Image.open(src) as img:
                return media.see(img, prompt), 1, "image", None
        if task == "Summarise video":
            notes, secs = media.inspect_clip(src)
            return notes, secs, "seconds", None
        if task == "Narrated short":
            from story import make

            script, secs, scene = make(prompt, out.with_suffix(".mp4"))
            return script, secs, "seconds", ".mp4"
        from press import render

        video = task == "Generate video"
        ext = ".mp4" if video else ".png"
        description = render(prompt, out.with_suffix(ext), video)
        return description, 5 if video else 1, "seconds" if video else "image", ext
