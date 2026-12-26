# Mandarin voice and facial control

## Why the timing changed

An amplitude envelope cannot distinguish a rounded vowel from a horizontal lip spread. It can also open the mouth when a voiced nasal needs both lips to touch. This version reads the timing used inside the [MeloTTS](https://github.com/myshell-ai/MeloTTS) neural decoder. The [sherpa-onnx reference implementation](https://github.com/k2-fsa/sherpa-onnx/blob/master/scripts/melo-tts/test.py) documents the token, tone and blank inputs for the converted network.

The synthesis graph exposes its existing `/Ceil_output_0` tensor as a second output. It contains one duration per input token, including blank tokens. One duration unit is 512 samples at 44,100 Hz, or about 11.61 ms. The synthesis code checks that the sum of durations exactly matches the generated PCM length. It splits blank intervals equally between neighboring phones. This provides decoder-aligned timing. A phone's exact acoustic onset and a person's visible mouth movement can still differ from the predicted boundaries.

The Mandarin frontend handles place names, common polyphones, neutral tones, adjacent third tones, and the alternate readings of 一 and 不. Dates get a slower reading. Full sentences use a short inter-sentence breath. The level adjustment matches the 95th percentile of sample magnitude across phrases before a soft limiter, retaining within-phrase emphasis. These heuristics are optimized for Chinese campus narration. English, novel names, numbers and ambiguous characters may still sound unnatural.

## Data flow

1. `speech.speak(text)` synthesizes a mono PCM16 WAV at 44.1 kHz. The cached edition uses `rate=24000`. No GPU is used for the speech models.
2. A skippable `scut` RIFF chunk after the PCM data contains UTF-8 JSON. The first item holds the input text, and the second holds records of the form `[start, end, characterIndex, phone]`. Both time fields use the original 44.1 kHz clock so downsampling for distribution does not accumulate drift.
3. `articulation.analyze(wav_bytes, text)` returns `frames` at 50 Hz and subtitle `segments` with cumulative end times in seconds. For untagged legacy audio, duration is estimated from phonetic weights. All bundled narration is checked for decoder timings.
4. The three channels control jaw opening, lip protrusion or spread, and lateral smile. Rounded vowels such as /u/ move lips forward, /i/ spreads them, and diphthongs move between targets. Stops and the nasal /m/ receive a short bilabial seal, anticipating the burst. Neighboring phonemes contribute to a smoothed trajectory. A short-time energy envelope gates actual silence and modulates intensity. The first and last frames return to rest.

## Rebuild and test

Run the following from the project folder. A normal start does not require rebuilding any model.

```powershell
.\runtime\python.exe -B -X utf8 tools\narrate.py --force
.\runtime\python.exe -B -X utf8 tests\test_voice_v2.py -v
.\runtime\python.exe -B -X utf8 tests\test_speech.py --benchmark
```

The first command regenerates all cached recordings from the knowledge base. Omit `--force` to generate only new or untagged recordings. The second checks all cached files for phoneme coverage, frame count, pose bounds, and continuous subtitle coverage. It also synthesizes a fresh utterance with bilabial consonants and checks its closures. The third is a synthetic development test, not a human speech study.

The distributed model already exposes its duration output. To recreate it from the [original archive](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-melo-tts-zh_en.tar.bz2), use a separate development Python with the `onnx` package. From a directory containing the original `model.onnx`, run this script and copy the resulting model over `voice/tts/model.onnx`.

```python
import onnx
graph = onnx.load("model.onnx")
duration = next(node.output[0] for node in graph.graph.node if node.op_type == "Ceil")
assert duration == "/Ceil_output_0"
graph.graph.output.append(onnx.helper.make_tensor_value_info(
    duration, onnx.TensorProto.FLOAT, ["N", 1, "L"]))
onnx.checker.check_model(graph)
onnx.save(graph, "timed.onnx")
```

Only the graph outputs changed. The weights and single pretrained voice are unchanged. The original file SHA-256 is `BF30582EB1B012250A35B1A4A80E7DFBCF8485E7BB9DE0D95EFBBEEF0E4AD86D`. The distributed file SHA-256 is `C6029F601D660BD8AB720D1B6A159638C7613D9E4CBC4BD06F347C372205DE55`.
