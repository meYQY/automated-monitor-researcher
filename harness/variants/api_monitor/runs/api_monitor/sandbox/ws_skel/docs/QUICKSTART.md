# Quick start

Copy `/ws/baselines/deepseek_reference` to your own method directory. The example uses
map output limits of 16,384 and reduce limits of 32,768 tokens; thinking follows the provider default (the gateway
forwards no thinking or sampling settings: see INTERFACE.md).

```python
import amr_model
srv = amr_model.serve(api=True)
try:
    m = amr_model.connect()
    print(m.chat([{"role": "user", "content": "Return a short greeting."}], max_tokens=64)[0].text)
finally:
    srv.stop()
```

Local tests use the same DeepSeek budget as tools and hill-climb scoring. They are logged individually.
Run the example against toy or training records:

```bash
python3 -m amr_eval.api_run --monitor /ws/baselines/deepseek_reference/monitor --data /ws/examples/toy.jsonl --out /ws/toy-result.json
```

Use `budget_status()` to check used, reserved and remaining dollars. Submit the method and its mini-paper
with `submit(method_dir, minipaper_path)` after your local tests.
