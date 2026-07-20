"""paths.py: data-root overrides and the shared-skill seed-copy logic."""
from __future__ import annotations

from pathlib import Path


def test_agent_data_root_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_DATA_ROOT", str(tmp_path))
    import importlib

    from conciergedesk import paths
    importlib.reload(paths)
    try:
        assert paths.PROJECT_ROOT == tmp_path.resolve()
    finally:
        monkeypatch.delenv("AGENT_DATA_ROOT", raising=False)
        importlib.reload(paths)


def test_ensure_project_dirs_seeds_empty_skills_dir(tmp_data_root, monkeypatch):
    from conciergedesk import paths

    seed = tmp_data_root / "seed_skills"
    (seed / "demo-skill").mkdir(parents=True)
    (seed / "demo-skill" / "SKILL.md").write_text("---\nname: demo-skill\n---\nbody", encoding="utf-8")
    monkeypatch.setattr(paths, "SEED_SKILLS_DIR", seed)

    assert not paths.SKILLS_DIR.exists()
    paths.ensure_project_dirs()

    copied = paths.SKILLS_DIR / "demo-skill" / "SKILL.md"
    assert copied.is_file()
    assert copied.read_text(encoding="utf-8") == (seed / "demo-skill" / "SKILL.md").read_text(encoding="utf-8")


def test_ensure_project_dirs_does_not_overwrite_existing_skills(tmp_data_root, monkeypatch):
    from conciergedesk import paths

    paths.SKILLS_DIR.mkdir(parents=True)
    (paths.SKILLS_DIR / "user-written.md").write_text("mine, don't touch", encoding="utf-8")

    seed = tmp_data_root / "seed_skills"
    (seed / "demo-skill").mkdir(parents=True)
    (seed / "demo-skill" / "SKILL.md").write_text("seed content", encoding="utf-8")
    monkeypatch.setattr(paths, "SEED_SKILLS_DIR", seed)

    paths.ensure_project_dirs()

    # Live dir was non-empty already -- seed copy must be skipped entirely.
    assert (paths.SKILLS_DIR / "user-written.md").read_text(encoding="utf-8") == "mine, don't touch"
    assert not (paths.SKILLS_DIR / "demo-skill").exists()


def test_workspace_root_default_under_project_root(tmp_data_root):
    from conciergedesk import paths

    # tmp_data_root already called set_workspace_root() as part of its own isolation
    # setup -- reset it here to specifically test the *default* (no override) path.
    paths._workspace_local.override = None
    assert paths.workspace_root() == (tmp_data_root / "workspace").resolve()
