# Offline campus dialogue

The service answers free-form Mandarin questions with a local retrieval and generation pipeline. It requires no cloud account. Model inference uses CPU only. Source links are for readers who want to check a fact. Opening one requires internet access.

## From a question to a reply

1. `guide.py` normalizes campus names and common Mandarin speech recognition errors. The original deterministic router handles named locations and exact follow-ups. `brain.py` associates the latest 100 generated utterances with their evidence IDs in memory to support follow-ups such as “那国际校区呢？”.
2. `data/scut.json` holds 50 sourced passages and four dialogue responses. `data/phrases.json` adds 114 query paraphrases. During startup, BGE embeds each question, each passage and the paraphrases into 214 vectors of 512 dimensions. It rebuilds this index from the local files, so data edits take effect on restart.
3. Normalized dot products measure cosine similarity. The highest-scoring representation of each passage competes against the next passage. Thresholds on similarity and the margin between the top two candidates reduce false positives. Strong matches can resolve vague wording or refine a broad campus topic. Named entities, missing-data safeguards, exact card selections and explicit follow-ups take precedence.
4. Qwen receives one source-linked passage and, when needed, the previous topic. It generates a short answer in non-thinking mode. Checks include numeric support, required terms, source overlap in each sentence, output length and format. If a check fails, the original passage is used. When a visual clue identifies a library, the answer can also include its verified campus name.
5. Directions, access policies, dated enrolment guidance and other precision-sensitive topics use reviewed text. Unsupported questions receive a clear limitation and suggested topics. Preselected tour cards can bypass generation. If model loading fails, `brain.state()` reports the affected component and the lexical guide remains available.

The safeguards are heuristic. A match may miss the user's intent, and a fluent generated paraphrase can omit details or make a mistake. Check the linked source for consequential decisions. The data is a curated snapshot. There is no live campus database connection.

Broad introductions use focused questions about the chosen landmark, campus or history. This reduces verbatim repetition from the small model. For 17 commonly revisited topics, `data/second_visit.json` contains an alternative explanation grounded in the same source. An explicit replay request repeats the last wording, while asking for a new angle uses the alternative when available.

## Reproduce locally

From the project root on 64-bit Windows, use the bundled CPython 3.12 interpreter.

```bat
runtime\python.exe tests\test_brain.py -v
runtime\python.exe tests\test_brain.py --eval
```

The second command overwrites `data/brain_eval.json`. It compares the original `guide.answer` with `brain.ask` on the same 27 development turns. Each engine has its own rolling history for the three dialogues. Six paraphrases and five unsupported prompts run independently. The first V2 run is archived in `data/brain_eval_initial.json`. Tests count expected evidence IDs, including correct abstentions. This small in-development regression set does not measure unseen-question performance or guarantee factual correctness. Elapsed time excludes startup, speech recognition, audio synthesis, transport and rendering. Processor load and numerical libraries can affect timing and generated text.

## Included model files and attribution

| Bundled file | Source | License |
| --- | --- | --- |
| `brain/qwen.gguf` | [Qwen3-0.6B Q8_0](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/tree/23749fefcc72300e3a2ad315e1317431b06b590a) | Apache 2.0, see `brain/QWEN-LICENSE.txt` |
| `brain/bge.gguf` | [CompendiumLabs BGE small Chinese v1.5 Q8_0](https://huggingface.co/CompendiumLabs/bge-small-zh-v1.5-gguf/tree/5bf683e6a1bd454bbb60ba051088c50731d63fcb), from [BAAI](https://huggingface.co/BAAI/bge-small-zh-v1.5) | MIT, see `brain/BGE-LICENSE.txt` |
| `brain/lib/llama_cpp` | [llama-cpp-python 0.3.19 CPU release](https://github.com/abetlen/llama-cpp-python/releases/tag/v0.3.19) with [llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT, see the wheel metadata and `brain/LLAMACPP-LICENSE.txt` |

The Python dependencies Jinja2, MarkupSafe, diskcache and typing-extensions include their package metadata under `brain/lib`. The dialogue and speech components share NumPy from `voice/lib`. No installation step is needed.

Model file SHA-256 values verified against their repository metadata

```text
9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031  qwen.gguf
5a88d266870fbd27c6f329df60de80e2d4cf3bbd5e6f080bd5c1b2e5abb12039  bge.gguf
```
