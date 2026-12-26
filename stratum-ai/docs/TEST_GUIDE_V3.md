# Test the AI Intelligence upgrade
1. Stop the previous local server and extract v3 to a separate folder. Double-click START_STRATUM.bat. Keep its window open. Select AI Studio.
2. Click the example prompt “Increase prices by 5% and reduce unit costs by 10%”. Generate assumptions; verify price +5 and cost -10; Apply & simulate. With default demo data expected median ~$38,177.
3. Return to AI Studio and keep prices unchanged. Click Search strategies. Explore estimated medians and P10; Test strategy transfers the selected assumptions to the decision lab.
4. Open Forecasts, pick ML demand prediction, click Run forecast. On the seeded demo, expected ML one-step rolling MAE ~45.72 units vs 47.60 for the naïve baseline. If a different dataset is used, numbers differ. Check the error and baseline model selection.
5. Open Risk Intelligence. Inspect historical anomaly signals. They are not proof of mistakes or fraud.
6. Open Knowledge Base, Fill sample note, Save document. Ask “What is the supplier delivery lead time?” The retrieved fictional source says three business days.
7. For real local LLM: install and start Ollama, pull qwen2.5:3b, check local model in AI Studio. Enable each local AI checkbox. Try council: five role-specific requests and one synthesis; may be slow on CPU. Always review AI narrative against computed evidence.
8. Save a scenario only if desired. Confirm history persists after stopping and restarting.
