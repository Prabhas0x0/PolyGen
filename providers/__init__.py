import json, os, importlib
from pathlib import Path

TEXT = ["Chat", "Question answering", "Translate", "Code", "Summarise"]


def load():
    registry = json.loads(Path("providers/registry.json").read_text())
    return {
        name: importlib.import_module("providers." + mod).Adapter(
            name, os.getenv("POLYGEN_OLLAMA_URL", url).rstrip("/") if name == "Ollama" else url, os.getenv(keys[0]) if keys else "local"
        )
        for name, (mod, url, *keys) in registry.items()
    }


class Provider:
    def __init__(self, name, url, key):
        self.name, self.url, self.key = name, url, key

    def models(self):
        raise NotImplementedError

    def run(self, task, model, prompt, src, out):
        raise NotImplementedError
