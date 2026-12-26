# Local Mandarin speech

The supplied Windows x64 build uses CPython 3.12 and CPU inference. No API key, system language pack, microphone driver extension or model download is required. The speech module processes each utterance in memory. It never connects to an external service. The optional dialogue model configured in the parent application is a separate feature.

## Pipeline

1. The browser sends a mono, 16 kHz, little-endian PCM16 WAV utterance. The recognizer runs Zipformer CTC. A short list of Mandarin homophone corrections accounts for campus names such as 五山 and 百步梯. Recognition can still fail with background noise or unfamiliar accents. Use text input to correct a question.
2. The local guide selects a response. MeloTTS uses the included single female voice. A pronunciation pass addresses polyphonic place names such as 番禺. This is a pretrained synthetic voice, with no cloning of a real SCUT student. The ONNX graph now exports its own phoneme durations. See [timing and articulation](../notes/voice2.md).
3. Each synthesized answer receives phrase leveling and is returned as 44.1 kHz, mono PCM16 WAV. The server can use precomputed 24 kHz narration files for known responses. The model instances are cached in memory. Each has a separate lock for concurrent HTTP requests.

## Verification

In the project root, run these commands in Windows PowerShell.

```powershell
.\runtime\python.exe -B -X utf8 tests\test_speech.py -v
.\runtime\python.exe -B -X utf8 tests\test_voice_v2.py -v
.\runtime\python.exe -B -X utf8 tests\test_speech.py --benchmark
```

The [benchmark log](benchmark.txt) records one development run on a Core i7-13650HX. The script generates 25 short questions, resamples to 16 kHz and sends each to the local recognizer. It compares the guide card ID for each transcript against the guide card ID for the typed question. Both models loaded in 8.752 s. Median clip duration was 1.962 s, median synthesis time was 0.721 s and median recognition time was 0.064 s. The machine was also generating cached narration in the background. These measurements exclude microphone capture, playback and network requests.

The saved run had 25 matching routes. Ignoring punctuation, 24 transcripts exactly matched the source text. These questions were used for development. Synthesis varies across runs. The metric measures consistency with a text query and does not establish factual accuracy, real microphone performance or recognition quality on unseen speech.

## Sources and redistribution notices

| Component | Version and source | License included |
|---|---|---|
| Mandarin ASR | [Zipformer CTC Small ZH int8, 2025-07-16](https://huggingface.co/csukuangfj/sherpa-onnx-zipformer-ctc-small-zh-int8-2025-07-16) | [Apache 2.0](lib/sherpa_onnx-2.0.4.dist-info/licenses/LICENSE) |
| Female TTS | [MeloTTS Chinese](https://huggingface.co/myshell-ai/MeloTTS-Chinese), converted by the [sherpa-onnx project](https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/vits.html) | [MIT, MyShell.ai](tts/LICENSE) |
| Inference bindings | [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) and sherpa-onnx-core 2.0.4 | [Apache 2.0](lib/sherpa_onnx-2.0.4.dist-info/licenses/LICENSE) |
| ONNX Runtime | [Microsoft v1.28.2](https://github.com/microsoft/onnxruntime/tree/v1.28.2) | [MIT](ONNX-LICENSE) and [third-party notices](ONNX-ThirdPartyNotices.txt) |
| ONNX Runtime Python for TTS | [Microsoft v1.28.0](https://github.com/microsoft/onnxruntime/tree/v1.28.0) | [MIT](lib/onnxruntime/LICENSE) and [third-party notices](lib/onnxruntime/ThirdPartyNotices.txt) |
| NumPy | [NumPy 2.5.5](https://pypi.org/project/numpy/2.5.5/) | [BSD and bundled libraries](lib/numpy-2.5.5.dist-info/licenses/LICENSE.txt) |

The ASR model is unmodified. To reconstruct the speech directory, install `numpy==2.5.5 sherpa-onnx==2.0.4 onnxruntime==1.28.0` into `voice/lib` with Python 3.12 x64 and pip using `--target`. The supplied bundle omits duplicate DLLs, optional ONNX tooling and unused console launchers. Copy the following files from the upstream release archives and apply the [TTS timing output modification](../notes/voice2.md).

- [ASR archive](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-zipformer-ctc-small-zh-int8-2025-07-16.tar.bz2) contains `model.int8.onnx` and `tokens.txt` for `voice/asr`. Archive SHA-256 is `6A71C0CC442BA85AC1455CA23E4561E2A1EF18E55269A184A649D54E9CD0524C`.
- [TTS archive](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-melo-tts-zh_en.tar.bz2) contains `model.onnx`, `lexicon.txt`, `tokens.txt`, `LICENSE` and `README.md` for `voice/tts`. Archive SHA-256 is `826530766943389DAD1512371DB97997F51676922039268178105D79B5DB8217`.
