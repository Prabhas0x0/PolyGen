# PolyGen

**Created by [Prabhas Chary](https://github.com/Prabhas0x0) · KLH AI Hackathon**

A local multimodal workbench for a five-minute hackathon demonstration. One prompt can go to three engines at once. Every run records its model, measured time, units and estimated API cost. The default configuration requires no cloud account.

## On this laptop

Double-click **start.cmd** in the PolyGen directory. Wait for **http://127.0.0.1:7860** and leave the console open. Stop the app with Ctrl+C. If a previous instance is already listening, the launcher opens it. Use a current Chrome or Edge browser. Microphone access is optional.

## Fresh Windows checkout

1. Install 64-bit Python 3.12 and [Ollama](https://ollama.com/download/windows). Start Ollama.
2. In PowerShell run the following commands once. A pull reuses model blobs already installed.

~~~powershell
ollama pull gemma3:1b
ollama pull llama3.2:1b
ollama pull qwen3:4b
.\setup.cmd
.\start.cmd
~~~

The source archive omits the Python runtime, local history, credentials and large model weights. Setup installs dependencies in .venv, resumes incomplete downloads and checks SHA-256 for four speech and vision files (about 785 MB total). The three Ollama models and Python wheels take several more GB. Allow time for setup before the event. If the network drops, run setup.cmd again. The default local workflow runs without a cloud API after installation. For a manual start run `python app.py` from the project folder after setup. To test, run `python -m unittest -v test_polygen` with the same interpreter.

## Docker (Linux containers / Docker Desktop)

From the repository root with Docker Desktop running:

```powershell
docker compose up -d --build
docker compose logs -f polygen
```

Open http://127.0.0.1:7860 once the health check is healthy. The first start downloads
the speech and vision weights (about 785 MB) into `./models` and pulls three free
Ollama models into a named volume. Allow several GB of storage and enough time for
these downloads. Subsequent starts reuse the weights; the image contains the code,
the CPU Python environment and model configuration, without keys or private history.
The app serves only on your host's loopback interface. Ollama's port is internal to Compose.
Run `docker compose down` to stop the services while keeping the models and history.

For an already built image, use the same Compose file and set `POLYGEN_IMAGE` to
your image tag, then run
`docker compose pull polygen` and `docker compose up -d --no-build`.
The image can also run independently with
`docker run --rm -p 127.0.0.1:7860:7860 -e POLYGEN_FETCH_MODELS=0 polygen:latest`;
that mode provides offline illustration and fast speech, and reports missing model
providers until the downloaded weights and an Ollama endpoint are configured.

The GitHub Actions workflow tests the container and publishes it to GitHub Container
Registry (GHCR) after a successful push to main. The package may need its visibility
set to public separately in GitHub. This is an image for running locally, not a
hosted website or managed service. Model inference is free locally.

## How the portal works

The browser sends one independent request per selection. Flask checks the task against the current provider catalogue before invoking an adapter. A single broken provider does not block the other responses. Ollama can queue requests depending on available RAM. Durations include waiting for a cold model. **Auto** orders local models by the average of their last five successful runs of that task. It initially prefers Gemma. When local fallback is enabled, a failed single run can try one other local model. Its result identifies the failed model. Compare never silently replaces a competitor. Gemma and Llama stream partial text. Qwen returns structured JSON to keep the answer separate from reasoning.

SQLite keeps results on the laptop in data/history.db. Media lives under data/ and History shows the most recent 150 runs. Do not submit this directory. Source uploads are temporary. History contains prompts, answers, and extracted speech or scene descriptions. Reattach the source to rerun an upload. The server binds to loopback for a single user. Do not expose this development server publicly.

Summaries target 25–500 whitespace-delimited words, default 100. The server checks the 10% band, retries short results and can select sentences from the source when enough material is available. Overlong answers are cut at a nearby sentence boundary when possible. A short source may need a lower target. For audio, image and video the summary uses transcripts, model descriptions or sampled frame notes. For generated illustrations it uses the recorded scene and prompt. Keep long source text under 9,600 characters for the summarisation model.

## Provider support

| Provider | Text | Audio | Image | Video |
|---|---|---|---|---|
| Ollama | Chat, Q&A, code, translation, summary | — | Inspect with a vision-capable model | — |
| Studio | — | Kokoro speech, Whisper Tiny English transcription | SmolVLM inspection and Printmaker | Motion Press, Story Press, clip summaries |
| Groq | Chat tasks | Whisper where listed | — | — |
| OpenAI | Chat tasks | Whisper where listed | Compatible vision models | — |
| Anthropic | Messages | — | — | — |
| Google Gemini | Chat tasks | — | Compatible Flash models | — |
| xAI | Chat tasks | — | — | — |
| Mistral | Chat tasks | — | — | — |
| Cohere | Chat tasks | — | — | — |
| DeepSeek | Chat tasks | — | — | — |
| OpenRouter | Free chat models | — | Free vision models | — |
| Hugging Face | Conversational models | — | — | — |
| ElevenLabs | — | Speech synthesis | — | — |
| Runway | — | — | Image generation | Text to video |

The twelve named cloud adapters are optional. They were not tested with live credentials. Leave **.env.example** unchanged for a zero-spend demonstration. Missing or disabled accounts show **Not configured**. For a free account with a hard spending cap only, copy .env.example to .env, set the server key and allowlist its exact registry name in POLYGEN_FREE_ACCOUNTS. Restart and click Providers → Refresh. Never paste a key in the prompt. An enabled cloud model receives its input. A key is not proof of free access. Cloud pricing and available endpoints can change. Local API fees are zero, excluding hardware and energy. Free-quota estimates assume a hard-capped account. Runway estimates are based on credits and this connector needs credits. Leave it disabled for a free demo.

Adapters implement models() and run(task,model,prompt,src,out). To add a provider, create providers/example.py exporting Adapter and add a row in providers/registry.json with module name, base URL and key environment variable. The browser reads model and task names from /api/models. Some cloud catalogues omit capabilities, so those connectors filter model identifiers conservatively. All secrets stay on the server.

## Media scope

- For English transcription choose Audio → Speech to text → Record audio. Allow microphone access, press Stop recording, preview and press Transcribe. Cancel discards the current take. Upload works without microphone permission. Limit of two minutes. WAV, MP3, OGG, WebM, M4A and FLAC are accepted. Quick English uses eSpeak NG for immediate local WAV generation, with a synthetic sound. Four local Kokoro voices provide slower neural narration. Text to speech and Narrate accept up to 16,000 characters. A progress bar tracks each section. Play or download the complete file from the result or History.
- Inspect JPG, PNG or WebP. The small local caption model can miss objects or make incorrect identifications. Use a clear subject. Do not use it to verify facts.
- Upload MP4, WebM or MOV under 47 MB and two minutes. Three frames at 12%, 50% and 86% plus any usable speech are summarised locally. Inspect the underlying evidence in the result. Short events can be missed.
- Printmaker and Motion Press compose local vector illustrations. Name a subject and add a colour, action or setting. Try "a blue bird flying over the ocean", "a boy standing in a park", "a green square bouncing", or "a red car driving at night". Use Animate on a PNG to make a five-second 24 fps H.264 video from the same prompt. Both formats are 1280 × 720. Subjects come from custom drawings and the bundled Fluent Emoji artwork. Standalone landscapes include mountains, forest, city, dunes, ocean and space. The renderer recognises a limited English vocabulary and up to three distinct foreground subjects. It can miss details and complex interactions. This is stylised illustration, without photorealistic generation or a diffusion model.
- Story Press takes a short script or condenses a longer one with Gemma, generates narration with Kokoro and aligns the camera move to speech duration using FFmpeg. The Make short action can start from a transcript or text answer.

## Five-minute demo

Open the app and run each model once beforehand. Watch the actual latencies on your hardware. Keep the supplied sample files handy in case the venue microphone fails.

| Time | What to show |
|---|---|
| 0:00–0:40 | Open Providers. Explain why all twelve cloud slots are off. Compare a SQL join explanation across Gemma, Llama and Qwen. Point out live text, the fastest badge and units. |
| 0:40–1:15 | Paste demo/water.txt and set 50 words. Show the count and narrate the answer. |
| 1:15–2:00 | In Audio choose Speech to text. Upload demo/voice.wav or record a sentence. Play a generated voice. |
| 2:00–2:50 | Generate a mountain print. Try Inspect image with demo/mountains.png. |
| 2:50–3:45 | Choose Video → Narrated short. Try “The ocean moves slowly under an ember sun. Birds follow the coastline toward the last light of day.” Play the MP4. |
| 3:45–5:00 | Summarise demo/ocean.mp4 at 25 words. Expand the frame notes. Reopen the clip in History. Explain the local cost and speed routing. |

## Credits

Original masthead generated by cover.py. Manrope and IBM Plex Mono are distributed under the SIL Open Font License. Lucide icons use the ISC license with the Feather portions under MIT. Marked uses MIT, DOMPurify uses Apache-2.0 or MPL-2.0. See THIRD_PARTY.md for source links. The weights remain subject to each model's original license.
