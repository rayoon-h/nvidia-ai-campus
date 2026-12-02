from app import config


def test_read_env(tmp_path):
    p = tmp_path / ".env"
    p.write_text('# 주석\n\nOPENAI_API_KEY = "dummy-key"\nOTHER=1\n', encoding="utf-8")
    assert config.get_openai_key(p) == "dummy-key"
    assert config.read_env(p)["OTHER"] == "1"


def test_empty_or_missing(tmp_path):
    p = tmp_path / ".env"
    p.write_text("OPENAI_API_KEY=\n", encoding="utf-8")
    assert config.get_openai_key(p) == ""
    assert config.get_openai_key(tmp_path / "none") == "" and config.mtime(tmp_path / "none") is None
