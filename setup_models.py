"""Install only the missing weights, verify digests and reuse interrupted downloads."""

from pathlib import Path
import hashlib, os, requests, time
from concurrent.futures import ThreadPoolExecutor

os.chdir(Path(__file__).resolve().parent)
K = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
files = {
    "kokoro-v1.0.int8.onnx": (
        K + "kokoro-v1.0.int8.onnx",
        92361271,
        "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    ),
    "voices-v1.0.bin": (
        K + "voices-v1.0.bin",
        28214398,
        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    ),
    "speech/model.safetensors": (
        "https://huggingface.co/openai/whisper-tiny.en/resolve/main/model.safetensors",
        151060136,
        "db59695928ded6043adaef491a53ef4e12da9611184d77c53baa691a60b958ad",
    ),
    "vision/model.safetensors": (
        "https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct/resolve/main/model.safetensors",
        513028808,
        "74dea5904032e5ae99a2e0eef5179e6ac0f1dedc3ab0c7c2a5d4d387c843203e",
    ),
}


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(name):
    url, size, expected = files[name]
    dest = Path("models") / name
    dest.parent.mkdir(exist_ok=True, parents=True)
    if dest.exists() and digest(dest) == expected:
        print("Verified", name, flush=True)
        return
    tmp = dest.with_suffix(".download")
    for attempt in range(5):
        try:
            start = tmp.stat().st_size if tmp.exists() else 0
            if start < size:
                with requests.get(
                    url,
                    headers={"Range": f"bytes={start}-"} if start else {},
                    stream=True,
                    timeout=120,
                ) as r:
                    r.raise_for_status()
                    if r.status_code == 206 and not r.headers.get(
                        "Content-Range", ""
                    ).startswith("bytes " + str(start) + "-"):
                        raise IOError("Unexpected download range")
                    with tmp.open("ab" if r.status_code == 206 else "wb") as out:
                        for chunk in r.iter_content(1024 * 1024):
                            out.write(chunk)
                            if out.tell() // 1048576 % 25 == 0:
                                print(
                                    name,
                                    round(100 * out.tell() / size),
                                    "%",
                                    flush=True,
                                )
            if tmp.stat().st_size != size:
                raise IOError("Incomplete download")
            if digest(tmp) != expected:
                tmp.unlink()
                raise IOError("Weight checksum did not match")
            tmp.replace(dest)
            print("Installed", name, flush=True)
            return
        except (IOError, requests.RequestException) as exc:
            print(name, type(exc).__name__, "retry", attempt + 1, flush=True)
            time.sleep(2 + attempt)
    raise RuntimeError("Could not install " + name + ". Rerun setup to resume.")


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(fetch, files))
