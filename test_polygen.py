"""Local regression suite. Does not call paid accounts, change history or require model weights."""

from unittest.mock import patch
from unittest import TestCase, main
import json, tempfile, os
from pathlib import Path
import requests
from PIL import Image

sandbox = tempfile.TemporaryDirectory()
os.environ["POLYGEN_DATA"] = sandbox.name
os.environ["POLYGEN_FREE_ACCOUNTS"] = ""
import app, press


class Tests(TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        self.headers = {"X-PolyGen": "studio"}
        fake = patch.object(
            app.adapters["Ollama"],
            "models",
            return_value={
                "gemma3:1b": app.TEXT,
                "llama3.2:1b": app.TEXT,
                "qwen3:4b": app.TEXT,
            },
        )
        fake.start()
        self.addCleanup(fake.stop)
        app.catalog = {}

    def request(self, **kwargs):
        data = {
            "prompt": "Test",
            "provider": "Ollama",
            "model": "gemma3:1b",
            "task": "Chat",
        }
        return self.client.post(
            "/api/run", headers=self.headers, data={**data, **kwargs}
        )

    def test_narration_of_long_reply(self):
        import media

        source = "Every answer has a beginning and an end. " * 110
        parts = media.speech_sections(source)
        self.assertGreater(len(source), 4200)
        self.assertEqual(" ".join(parts), source.strip())
        self.assertTrue(all(len(part) <= 205 for part in parts))
        with patch("media.speak") as synth:

            def render(text, path, voice, progress):
                self.assertEqual(text, source.strip())
                progress({"part": 1, "total": 1})

            synth.side_effect = render
            with patch("media.voices", return_value=["af_heart"]):
                response = self.request(
                    task="Text to speech",
                    provider="Studio",
                    model="af_heart",
                    prompt=source,
                    stream="true",
                )
                events = [json.loads(line) for line in response.data.splitlines()]
                self.assertEqual(events[0]["part"], 1)
                self.assertTrue(events[-1]["result"]["media"].endswith(".wav"))
                synth.assert_called_once()
        self.assertEqual(
            self.request(task="Text to speech", prompt="x" * 16001).status_code, 400
        )

    def test_narration_cleanup(self):
        import media

        self.assertEqual(
            media.speech_sections(
                "## Topic" + "\n" + "**Hello** [there](https://example.org)!"
            ),
            ["Topic Hello there!"],
        )
        self.assertEqual(media.speech_sections("***"), [])

    def test_catalog(self):
        listing = self.client.get("/api/models").json
        for p in (
            "Groq",
            "OpenAI",
            "Anthropic",
            "Google Gemini",
            "xAI",
            "Mistral",
            "Cohere",
            "DeepSeek",
            "OpenRouter",
            "Hugging Face",
            "ElevenLabs",
            "Runway",
        ):
            self.assertEqual(listing[p]["status"], "Not configured")
        self.assertNotIn("Speech to text", listing["Ollama"]["models"]["gemma3:1b"])
        self.assertNotIn("API_KEY", json.dumps(listing))

    def test_invalid(self):
        self.assertEqual(self.client.post("/api/run").status_code, 403)
        self.assertEqual(self.client.get("/media/history.db").status_code, 404)
        self.assertEqual(self.request(provider="OpenAI").status_code, 400)
        self.assertEqual(self.request(task="Generate video").status_code, 400)
        self.assertEqual(self.request(prompt="").status_code, 400)

    def test_summary(self):
        for n in (25, 50, 100, 200, 500):
            source = "Sentence about history. " * 600
            for text in ("short", source):
                answer = app.bound(text, n, lambda prefix: "tiny", source)
                self.assertLessEqual(abs(len(answer.split()) - n), n * 0.10)
        with self.assertRaises(ValueError):
            app.bound("tiny", 500, lambda prefix: "tiny", "short")

    def test_fallback(self):
        for err in (
            requests.Timeout(),
            requests.ConnectionError(),
            requests.HTTPError(response=self.rate_limit()),
        ):
            with patch.object(
                app.adapters["Ollama"],
                "run",
                side_effect=[err, ("hello", 4, "tokens", None)],
            ):
                result = self.request(fallback="true").json
                self.assertTrue(result["fallback"])
                self.assertNotEqual(result["model"], "gemma3:1b")
                self.assertEqual(result["cost"], 0)
                self.assertEqual(
                    self.client.get("/api/history").json[0]["text"], "hello"
                )

    def rate_limit(self):
        response = requests.Response()
        response.status_code = 429
        return response

    def test_stream(self):
        with patch.object(
            app.adapters["Ollama"], "run", return_value=("test", 4, "tokens", None)
        ):
            result = self.request(stream="true")
            self.assertEqual(json.loads(result.data)["result"]["text"], "test")

    def test_prompt_subjects_and_motion(self):
        import illustrator

        for prompt, name in [
            ("a bird flying", "bird"),
            ("make a video oif a boy standing", "boy"),
            ("video of a square", "square"),
            ("a red car driving at night", "automobile"),
            ("a blue rocket in space", "rocket"),
        ]:
            with self.subTest(prompt=prompt):
                plan = illustrator.plan(prompt)
                self.assertEqual(plan[0][0][0], name)
                draw = illustrator.compose(*plan, 42)
                self.assertNotEqual(draw(0.07).tobytes(), draw(0.37).tobytes())

    def test_image_download(self):
        from io import BytesIO

        for color in ("red", "blue"):
            result = self.request(
                task="Generate image",
                provider="Studio",
                model="Printmaker",
                prompt=f"a {color} square on a white background",
            )
            self.assertEqual(result.status_code, 200, result.json)
            with self.client.get(result.json["media"]) as response:
                self.assertEqual(response.mimetype, "image/png")
                with Image.open(BytesIO(response.data)) as im:
                    self.assertEqual(im.size, (1280, 720))
                    r, g, b = im.getpixel((640, 360))
                    self.assertEqual(r > b, color == "red")

    def test_unknown_subject(self):
        with self.assertRaisesRegex(ValueError, "No supported subject"):
            press.render("klxzq", Path(sandbox.name) / "unknown.png", False)

    def test_health_and_creator(self):
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})
        with self.client.get("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"Prabhas Chary", response.data)
            self.assertIn(b"https://github.com/Prabhas0x0", response.data)

    def test_container_ollama_url(self):
        import providers
        from providers.local import ollama_url

        with patch.dict(os.environ, {"POLYGEN_OLLAMA_URL": "http://ollama:11434/"}):
            self.assertEqual(ollama_url(), "http://ollama:11434")
            self.assertEqual(providers.load()["Ollama"].url, ollama_url())

    def test_all_scenes(self):
        with patch("press.chat", side_effect=requests.ConnectionError()):
            for scene in press.scenes:
                file = Path(sandbox.name) / (scene + ".png")
                press.render(scene + " midnight rain", file, False)
                with Image.open(file) as img:
                    self.assertEqual(img.size, (1280, 720))

    def test_ocean_mp4(self):
        import cv2

        path = Path(sandbox.name) / "ocean.mp4"
        with patch("press.chat", side_effect=requests.ConnectionError()):
            press.render("Ocean in the evening", path, True)
        movie = cv2.VideoCapture(str(path))
        try:
            self.assertEqual(int(movie.get(cv2.CAP_PROP_FRAME_COUNT)), 120)
            self.assertTrue(movie.read()[0])
        finally:
            movie.release()


if __name__ == "__main__":
    main()
