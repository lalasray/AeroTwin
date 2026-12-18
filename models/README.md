# Local models

The NumPy inverse-response model is trained on demand from verified synthetic traces. Use the learned generator described in docs/scenario-models.md. The trained model is saved inside the experiment directory.

The separate language policy uses [Ai2 Olmo 3 7B Instruct](https://huggingface.co/allenai/Olmo-3-7B-Instruct), [training artifacts](https://github.com/allenai/OLMo-core) and [bartowski's Q4_K_M conversion](https://huggingface.co/bartowski/allenai_Olmo-3-7B-Instruct-GGUF). See manifest.json for the exact GGUF and CPU binary archive pins. The tokenizer is embedded in the GGUF. The pin identifies a third-party quantization. No local rebuild of the upstream checkpoint or audit of every pretraining record was performed.

Provision outside an experiment with python scripts/fetch_models.py for a dry run, then add --apply to download and check hashes. For interrupted large weight transfers, python scripts/resume.py olmo 1200 uses byte ranges and a 1,200 second budget. Repeating the command resumes saved parts. After weights are present, --apply checks them and extracts the verified Windows x64 CPU archive to outputs/llama. No external server is needed. Only the pinned llama-completion executable is currently supported. Keep the unpacked DLL directory trusted. No Linux model binary has been qualified.

The subprocess runs offline with temperature 0, seed 42, 8 threads, context 2048 and maximum 140 generated tokens. The prompt is constrained by a JSON schema with local validation. The pilot receives numerical readings, freshness, quality and previous task only. Raw camera input is unsupported. No tools, shell, property writes or model-supplied code. Timeout defaults to 30 seconds per decision. The controller stays deterministic during inference and the observer uses a logged rule fallback. Proposal generation has no synthetic substitute. Check the implementation status before treating either path as validated.

```sh
aerotwin scenarios generate --config configs/batch.yaml --generator local-llm --count 1 --out outputs/proposal
aerotwin run --config configs/agent.yaml --out outputs/agent
aerotwin replay outputs/agent
```

Check agents/decisions.jsonl for fallback and requested fields. A completed run alone cannot prove successful model inference.
