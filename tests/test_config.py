from pagerbbs import config


def test_defaults():
    cfg = config.load("/nonexistent/config.toml")
    assert cfg.telnet.port == 2323
    assert cfg.ssh.port == 2222
    assert cfg.bbs.max_sessions > 0


def test_toml_and_env_override(tmp_path, monkeypatch):
    p = tmp_path / "config.toml"
    p.write_text(
        "[bbs]\nname = 'My BBS'\n[telnet]\nport = 9999\n", encoding="utf-8"
    )
    cfg = config.load(p)
    assert cfg.bbs.name == "My BBS"
    assert cfg.telnet.port == 9999
    # env overrides file
    monkeypatch.setenv("PAGERBBS_TELNET_PORT", "1234")
    cfg2 = config.load(p)
    assert cfg2.telnet.port == 1234
    # base_dir tracks the config file location
    assert cfg.db_path.parent.parent == tmp_path
