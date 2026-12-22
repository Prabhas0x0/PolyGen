# Dependencies and assets

## Bundled client assets

- [Lucide](https://github.com/lucide-icons/lucide), version 0.468.0, ISC and MIT.
- [Marked](https://github.com/markedjs/marked), version 15.0.12, MIT.
- [DOMPurify](https://github.com/cure53/DOMPurify), version 3.3.1, Apache-2.0 or MPL-2.0.
- [Manrope](https://github.com/google/fonts/tree/main/ofl/manrope) and [IBM Plex Mono](https://github.com/google/fonts/tree/main/ofl/ibmplexmono), Latin WOFF2 from Fontsource, SIL OFL.

- [Microsoft Fluent Emoji Flat](https://github.com/microsoft/fluentui-emoji), MIT. SVG bodies from @iconify-json/fluent-emoji-flat 1.2.6 in artwork/objects.json.gz. See licenses/fluent-emoji.txt.

See licenses/ for the bundled notices. The mountain print was generated specifically for PolyGen. No Awwwards imagery is shipped.

## Model sources

Small tokenizer, configuration and vocabulary files accompany the code. Setup downloads neural model weights separately. Review upstream licenses for any redistribution.

- [OpenAI Whisper Tiny English](https://huggingface.co/openai/whisper-tiny.en)
- [SmolVLM 256M Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct)
- [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) and [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0)
- [Ollama library](https://ollama.com/library) for the optional local language models
- [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) provides a local FFmpeg executable during installation. The archive does not include FFmpeg or eSpeak NG binaries.
