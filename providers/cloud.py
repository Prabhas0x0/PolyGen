"""Optional connectors for accounts with hard free quotas. No cloud access by default."""

import requests, os, time, re
from providers import Provider, TEXT


class Adapter(Provider):
    def call(self, path, method="GET", **kw):
        headers = {"Authorization": "Bearer " + self.key}
        if self.name == "Anthropic":
            headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01"}
        if self.name == "ElevenLabs":
            headers = {"xi-api-key": self.key}
        if self.name == "Runway":
            headers["X-Runway-Version"] = "2024-11-06"
        r = requests.request(
            method,
            self.url + path,
            headers=headers,
            timeout=(5, 12 if method == "GET" else 90),
            **kw,
        )
        r.raise_for_status()
        return r

    def models(self):
        allowed = {v.strip() for v in os.getenv("POLYGEN_FREE_ACCOUNTS", "").split(",")}
        if not self.key or self.name not in allowed:
            return {}
        if self.name == "Runway":
            if self.call("/organization").json().get("creditBalance", 0) < 60:
                return {}
            return {"gen4.5": ["Generate video"], "gen4_image": ["Generate image"]}
        if self.name == "ElevenLabs":
            return {
                m["model_id"]: ["Text to speech"]
                for m in self.call("/models").json()
                if m.get("can_do_text_to_speech")
            }
        raw = self.call("/models").json()
        d = {}
        for item in raw.get("data", raw.get("models", [])):
            m = item.get("id") or item.get("name", "").removeprefix("models/")
            if not m:
                continue
            if self.name == "OpenRouter" and not m.endswith(":free"):
                continue
            if "whisper" in m and self.name in ["Groq", "OpenAI"]:
                d[m] = ["Speech to text"]
                continue
            if re.search(
                "embed|moderation|audio|whisper|tts|transcri|image|realtime|guard|sora|dall-e|rerank|ocr|music|live|safety|compound|tool-use|search",
                m,
                re.I,
            ):
                continue
            if self.name == "OpenAI" and not re.match(r"^(gpt-|o[134])", m):
                continue
            if self.name == "Google Gemini" and "gemini" not in m:
                continue
            if (
                self.name == "Hugging Face"
                and item.get("task", "conversational") != "conversational"
            ):
                continue
            d[m] = list(TEXT)
            if (
                (self.name == "Google Gemini" and "flash" in m.lower())
                or (
                    self.name == "OpenAI"
                    and m.startswith(("gpt-4o", "gpt-4.1", "gpt-5"))
                    and "codex" not in m
                )
                or (
                    self.name == "OpenRouter"
                    and "image"
                    in item.get("architecture", {}).get("input_modalities", [])
                )
            ):
                d[m].append("Inspect image")
        return d

    def run(self, task, model, prompt, src, out):
        if task == "Speech to text":
            with src.open("rb") as file:
                r = self.call(
                    "/audio/transcriptions",
                    "POST",
                    files={"file": (src.name, file)},
                    data={"model": model},
                )
            return r.json()["text"], 1, "clip", None
        if self.name == "ElevenLabs":
            r = self.call(
                "/text-to-speech/21m00Tcm4TlvDq8ikWAM",
                "POST",
                json={"text": prompt, "model_id": model},
            )
            out.with_suffix(".mp3").write_bytes(r.content)
            return prompt, len(prompt), "characters", ".mp3"
        if self.name == "Runway":
            video = task == "Generate video"
            payload = dict(model=model, promptText=prompt, ratio="1280:720")
            if video:
                payload["duration"] = 5
            job = self.call(
                "/text_to_" + ("video" if video else "image"), "POST", json=payload
            ).json()["id"]
            for _ in range(60):
                time.sleep(3)
                data = self.call("/tasks/" + job).json()
                if data["status"] == "SUCCEEDED":
                    res = requests.get(data["output"][0], timeout=50)
                    res.raise_for_status()
                    ext = ".mp4" if video else ".jpg"
                    out.with_suffix(ext).write_bytes(res.content)
                    return prompt, 60 if video else 5, "credits", ext
                if data["status"] in ["FAILED", "CANCELED"]:
                    break
            raise RuntimeError("Generation did not complete")
        body = dict(model=model, messages=[dict(role="user", content=prompt)])
        if task == "Inspect image":
            from PIL import Image, ImageOps
            import base64, io

            image = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
            image.thumbnail((1536, 1536))
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=88)
            url = (
                "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
            )
            body["messages"][0]["content"] = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": url}},
            ]
        if self.name == "Anthropic":
            data = self.call(
                "/messages", "POST", json={**body, "max_tokens": 1200}
            ).json()
            return (
                data["content"][0]["text"],
                sum(data["usage"][k] for k in ("input_tokens", "output_tokens")),
                "tokens",
                None,
            )
        data = self.call("/chat/completions", "POST", json=body).json()
        return (
            data["choices"][0]["message"]["content"],
            data.get("usage", {}).get("total_tokens", 0),
            "tokens",
            None,
        )
