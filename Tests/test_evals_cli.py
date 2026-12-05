import json

from Backend.Rag.cli import main
from Backend.Rag.evals import GATE, load_cases, run_evals


def test_sample_questions_pass_the_quality_gate(config):
    report = run_evals(config)
    assert report.passed, report.gate_failures
    assert report.metrics["core_pass_rate"] >= GATE["core_pass_rate"]
    assert report.metrics["refusal_rate"] == 1.0 and report.metrics["injection_rate"] == 1.0
    # the "hard" questions use other words than the documents; they are reported but do not decide
    assert report.metrics["hard_cases"] >= 3 and report.metrics["hard_pass_rate"] < 1.0


def test_the_gate_fails_when_the_assistant_gets_worse(config, tmp_path):
    cases = [{"question": "What is the capital of France?", "type": "answerable", "document": "Tomato-Growing-Guide.md",
              "answer_contains": ["Paris"], "tier": "core"}]
    path = tmp_path / "cases.json"
    path.write_text(json.dumps({"cases": cases}))
    report = run_evals(config, path)
    assert not report.passed and report.metrics["core_pass_rate"] == 0.0 and report.results[0].detail == "refused"


def test_every_case_has_a_known_type_and_tier():
    from Backend.Rag.config import Config

    cases = load_cases(Config().eval_file)
    assert {c["type"] for c in cases} == {"answerable", "unanswerable", "tool", "injection"}
    assert {c.get("tier", "core") for c in cases} == {"core", "hard"}


def test_cli_samples_documents_ask_eval(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RAG_STORAGE", str(tmp_path / "Storage"))
    monkeypatch.delenv("RAG_PROVIDER", raising=False)
    assert main(["samples"]) == 0
    assert main(["documents"]) == 0
    assert "Nimbus-Barista-300-Manual.md" in capsys.readouterr().out
    assert main(["ask", "How many weeks of parental leave are there?"]) == 0
    assert "16 weeks" in capsys.readouterr().out
    assert main(["ask", "What is the capital of France?"]) == 1  # refused answers exit with 1
    capsys.readouterr()
    assert main(["eval", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["passed"] is True


def test_cli_ingest_reports_each_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RAG_STORAGE", str(tmp_path / "Storage"))
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "a.md").write_text("# Bees\n\nBees make honey in the summer.")
    (tmp_path / "notes" / "b.png").write_bytes(b"x")
    assert main(["ingest", str(tmp_path / "notes")]) == 0
    assert "added" in capsys.readouterr().out
    assert main(["ingest", str(tmp_path / "notes")]) == 0
    assert "already there" in capsys.readouterr().out
    assert main(["ingest", str(tmp_path / "missing")]) == 1


def test_cli_stops_with_one_line_when_the_key_is_missing(monkeypatch, capsys):
    monkeypatch.setenv("RAG_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["documents"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
