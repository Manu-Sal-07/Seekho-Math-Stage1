import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_secrets.py"
spec = importlib.util.spec_from_file_location("check_secrets", SCRIPT)
check_secrets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_secrets)

FAKE_GOOGLE = "AIza" + "x" * 35
FAKE_ANTHROPIC = "sk-ant-" + "a1" * 20


def test_blocks_google_and_anthropic_keys(tmp_path):
    f = tmp_path / "leak.py"
    f.write_text(f'KEY = "{FAKE_GOOGLE}"\nOTHER = "{FAKE_ANTHROPIC}"\n')
    hits = check_secrets.scan(f)
    assert any("Google" in h for h in hits)
    assert any("Anthropic" in h for h in hits)


def test_blocks_env_file_by_name(tmp_path):
    assert check_secrets.main([str(tmp_path / ".env")]) == 1


def test_env_example_with_a_real_key_is_blocked(tmp_path):
    f = tmp_path / ".env.example"
    f.write_text("GEMINI_API_KEY=AQ." + "Ab8RN6" * 8 + "\n")
    hits = check_secrets.scan(f)
    assert any("Google" in h for h in hits)
    assert any("Env API key" in h for h in hits)


def test_env_example_with_empty_values_passes(tmp_path):
    f = tmp_path / ".env.example"
    f.write_text("GEMINI_API_KEY=\nANTHROPIC_API_KEY=\n")
    assert check_secrets.scan(f) == []
