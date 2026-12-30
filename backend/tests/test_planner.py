import json
from app import agents
from test_agents import setup

class StandIn:
    def generate(self, system, prompt):
        assert set(json.loads(prompt)) == {"request"}  # no patient data is sent
        return json.dumps({"analysts": ["functional", "delete_everything"]})

def test_llm_plan_is_restricted_to_known_analysts(monkeypatch):
    pid, _ = setup("plan1")
    monkeypatch.setattr(agents, "get_provider", StandIn)
    out = agents.run_workflow(pid, "auto", "anything")
    assert out["result"]["planner"] == "llm"
    assert [e["agent"] for e in out["events"]] == ["supervisor", "timeline", "functional"]

def test_falls_back_to_rules_without_a_key(monkeypatch):
    for name in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert agents.plan_from_goal("How is memory?") == (["cognitive"], "rules")
