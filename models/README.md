# Local models

The NumPy inverse-response model is trained on demand from verified synthetic traces. Use the learned generator described in docs/scenario-models.md. The trained model is saved inside the experiment directory.

The separate language policy uses [Ai2 Olmo 3 7B Instruct](https://huggingface.co/allenai/Olmo-3-7B-Instruct), [training artifacts](https://github.com/allenai/OLMo-core) and [bartowski's Q4_K_M conversion](https://huggingface.co/bartowski/allenai_Olmo-3-7B-Instruct-GGUF). See manifest.json for the exact GGUF and CPU binary archive pins. The tokenizer is embedded in the GGUF. The pin identifies a third-party quantization. No local rebuild of the upstream checkpoint or audit of every pretraining record was performed.

Provision outside an experiment with python scripts/fetch_models.py for a dry run, then add --apply to download and check hashes. For interrupted large weight transfers, python scripts/resume.py olmo 1200 uses byte ranges and a 1,200 second budget. Repeating the command resumes saved parts. After weights are present, --apply checks them and extracts the verified Windows x64 CPU archive to outputs/llama. No external server is needed. Only the pinned llama-completion executable is currently supported. Keep the unpacked DLL directory trusted. No Linux model binary has been qualified.

The subprocess runs offline with temperature 0, seed 42, 8 threads, context 2048 and maximum 140 generated tokens. The prompt is constrained by a JSON schema with local validation. Prompt v2 receives only the maximum per-channel absolute deviations from reference bands, their maximum and a missingness flag. The inputs come from delivered observations. Logs retain those observations and the previous task. Raw camera input is unsupported. No tools, shell, property writes or model-supplied code. Timeout defaults to 30 seconds per decision. The controller stays deterministic during inference and the observer uses a logged rule fallback. Proposal generation has no synthetic substitute. The compiler and deterministic executor limit proposals to catalog choices and monitoring tasks.

```sh
aerotwin scenarios generate --config configs/batch.yaml --generator local-llm --count 1 --out outputs/proposal
aerotwin run --config configs/agent.yaml --out outputs/agent
aerotwin replay outputs/agent
```

Run `python scripts/accept_olmo.py outputs/qualified` with a fresh directory for a combined local proposal, execution and replay test. This test fails on fallback. Check agents/decisions.jsonl for the full requests, prompt version, hash, accepted outputs and execution. The run ID hashes configuration, so use the manifest and log hashes to distinguish repeated attempts.

The first test with raw values produced a false alarm and arithmetic errors. Prompt v2 divides altitude, speed, pressure and vertical acceleration residuals by 5 m, 2 m/s, 55 Pa and 0.23 m/s? respectively. Missing includes an empty inbox, invalid samples or ages over one second. These are synthetic monitoring bands. On one two-decision trial the model chose maintain then cross_check in 16.14 and 16.53 seconds of wall time. The second response reported zero confidence and mentioned missing context even though the input was complete. Explanations and scores are unverified metadata. This small test establishes integration only. See [results](../docs/olmo-v2.json).
