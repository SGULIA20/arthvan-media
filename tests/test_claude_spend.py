import json
from datetime import date

from engine import linkedin_live


def test_each_writer_request_adds_its_cost_with_searches(tmp_path):
    usage = {"input_tokens": 100_000, "output_tokens": 10_000, "server_tool_use": {"web_search_requests": 5}}
    linkedin_live.record_spend(usage, "claude-opus-5-5", root=tmp_path, today=date(2026, 12, 12))
    linkedin_live.record_spend(usage, "claude-sonnet-5-5", root=tmp_path, today=date(2026, 12, 12))
    day = json.loads((tmp_path / "logs" / "claude-spend.json").read_text())["2026-12-12"]
    assert day["requests"] == 2 and abs(day["usd"] - (0.4 + 0.2 + 0.05 + 0.2 + 0.1 + 0.05)) < 1e-6
