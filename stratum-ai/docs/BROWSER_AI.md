# STRATUM browser AI

## Try it
1. Extract the release and start STRATUM using START_STRATUM.bat (Python 3.12 recommended). The worker is already bundled, so Node.js is not needed to run this archive.
2. Import actual business data. You can also ask about missing records in an empty workspace. Open Intelligence → Business Copilot.
3. Use Calculated evidence for immediately available answers without a downloaded model. Select the browser model and click Enable browser AI to download the weights.
4. Wait for Ready, then select Browser AI and ask a question. Stop model releases the worker and GPU memory; model artifacts can remain in browser cache. The model may need to download again after storage eviction. Use browser site settings to clear cached model data (clearing site data can also sign the user out).

Supported models are Qwen2.5 0.5B (Lite, about 1.1 GB estimated VRAM) and 1.5B (Enhanced, about 1.9 GB estimated VRAM), in their WebLLM q4f32 variants. Actual disk and memory usage varies; browser overhead requires additional memory. The initial download needs internet and can be large. Use a recent WebGPU-enabled Chrome or Edge, HTTPS or localhost, and a supported GPU/driver. Unsupported devices, failures, invalid responses and missing evidence use calculated output instead. No inference API key is needed. Do not promise always-available generation, zero bandwidth cost or accurate model advice.

## How it works
- The bundled browser module starts a dedicated worker only on explicit activation. WebLLM from npm is pinned at 0.2.89. The worker loads the selected upstream Qwen artifact revisions defined in browser-ai/model-artifacts.json. Config, executable WASM and tokenizer JSON hashes were calculated from the pinned source downloads and are enforced by WebLLM; model weights are pinned by repository revision, not individually hash-verified by STRATUM.
- The worker receives the question, optionally selects up to three allowed read-only tools, and returns JSON. The main UI accepts only valid tool names and the backend adds its rule-based routing. The backend never runs generated SQL, Python or external actions.
- Seven tools compute financial figures and period comparisons, product performance, forecasts, risk signals, scenario estimates and TF-IDF retrieval of workspace documents. API access obeys workspace isolation. Use YYYY-MM for a requested recorded month. Latest/previous periods refer to recorded months, not the system calendar.
- Inference stays on the visitor's device. The question is also sent to STRATUM's own backend so it can query the correct records. The runtime downloads artifacts from the configured upstream hosts. Host-side access logs, caching and trusted dependencies still matter.
- The response displays exact source cards and limitations independently from AI commentary. The model may generate up to four short qualitative interpretations. The client rejects invalid JSON, unknown/duplicate citations and raw numeric assertions. Exact figures are always supplied by the deterministic backend. A valid citation does not prove semantic correctness; users must check interpretations against evidence. This is not a general-purpose autonomous agent.
- Forecasts and simulations are conditional estimates, not guaranteed outcomes. Source records are user-supplied and may themselves be inaccurate. Models do not make or execute business decisions.
- Optional Ollama mode remains available as a separate unverified narrative. When deployed on a cloud backend, local Ollama on the developer's computer is not automatically reachable. The browser AI needs no Ollama server.

## Developer rebuild
Inside backend:
```
npm ci
npm run build:ai
npm run test:ai
python -m unittest discover -s tests -v
```
The resulting app/static/webllm-worker.js is tracked so local and Render installations can serve it immediately. Use the lockfile and preserve upstream package notices. Model files are not bundled. The main page CSP allows only same-origin scripts; the dedicated model worker permits the fixed artifact domains and WebAssembly execution, without same-origin API connections.

## Verification status
The bundled dependency and exact supported model records were checked; model config, WASM and tokenizer files were fetched for integrity hashes. The previous live cloud preview has WebGPU APIs but no compatible adapter, so actual weight loading and generative inference were not performed. Checked the model initialization failure, empty-data behavior, exact profit bridge and ML demand forecast fallback in the browser. Validate on a compatible Windows device using a controlled test workspace before sharing confidential records. Verify a successful download, model-ready state, valid source-grounded narrative, stop/restart and repeated cached loading. PostgreSQL live deployment and production security testing also remain pending.
