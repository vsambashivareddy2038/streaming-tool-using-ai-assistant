import json 
from datetime import datetime, timezone
from pathlib import Path

LOG_FILE = Path("usage_log.jsonl")

INPUT_COST_PER_MILLION = 0.0
OUTPUT_COST_PER_MILLION = 0.0

def record_usage(
        model,
        usage,
        latency,
        retries,
        tool_calls
):
    usage = usage or {}

    input_tokens = usage.get("input_tokens",0)
    output_tokens = usage.get("output_tokens",0)

    estimated_cost = (
        input_tokens * INPUT_COST_PER_MILLION
        + output_tokens * OUTPUT_COST_PER_MILLION
    )/1_000_000

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "latency_seconds": round(latency, 3),
        "retries": retries,
        "tool_calls": tool_calls,
        "estimated_cost_usd": round(estimated_cost,8),

    }

    with LOG_FILE.open("a",encoding="utf-8") as file:
        file.write(json.dumps(record) + "\n")

    print("\n\n--- Request metrics ---")
    print(f"Input tokens:  {input_tokens}")
    print(f"Output tokens: {output_tokens}")
    print(f"Latency:       {latency:.2f} seconds")
    print(f"Retries:       {retries}")
    print(f"Tool calls:    {tool_calls}")
    print(f"Estimated cost: ${estimated_cost:.8f}")
    print("-----------------------")