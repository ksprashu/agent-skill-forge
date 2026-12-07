"""Checks that the H2O config is valid and that SKILL.md agrees with it."""

import json
import re
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIG = json.loads((SKILL_DIR / "swarm.config.json").read_text())
SKILL = (SKILL_DIR / "SKILL.md").read_text()


def _first_code_span(cell):
    match = re.search(r"`([^`]+)`", cell or "")
    return match.group(1) if match else None


def _expected_models():
    return {name: role["model"] for name, role in CONFIG["roles"].items()}


def _table_rows():
    rows = {}
    for line in SKILL.splitlines():
        match = re.match(r"\|\s*`([a-z-]+)`\s*\|\s*(.+?)\s*\|", line)
        if match:
            rows[match.group(1)] = match.group(2)
    return rows


def test_skill_name_matches_config():
    assert re.search(r"^name: h2o$", SKILL, re.MULTILINE)
    assert CONFIG["name"] == "h2o"


def test_authors_are_hydrogen_high_or_xhigh():
    for name, role in CONFIG["roles"].items():
        if role["kind"] == "author":
            assert role["model"] in {"gemini-4-hydrogen-high", "gemini-4-hydrogen-xhigh"}, name
            assert role.get("escalate_to", role["model"]).startswith("gemini-4-hydrogen-")


def test_reviewers_are_opus_medium_except_security_high():
    policy = CONFIG["model_policy"]
    reviewers = {
        name: role for name, role in CONFIG["roles"].items()
        if role["kind"] == "adversarial_reviewer"
    }
    assert set(reviewers) == {
        "intent-reviewer", "plan-reviewer", "functional-reviewer", "code-reviewer", "security-reviewer",
    }
    for name, role in reviewers.items():
        expected = policy["reviewer_exceptions"].get(name, policy["reviewer_default"])
        assert role["model"] == expected, name
    assert reviewers["security-reviewer"]["model"] == "claude-opus-5-5-high"
    assert policy["reviewer_default"] == "claude-opus-5-5-medium"


def test_code_reviews_run_in_order_and_rework_reruns_all():
    stages = {stage["id"]: stage for stage in CONFIG["stages"]}
    assert stages["functional_review"]["on_good"] == "code_review"
    assert stages["code_review"]["on_good"] == "security_review"
    assert stages["security_review"]["on_good"] == "summary"
    assert CONFIG["loop_policy"]["implement_rework_reruns"] == [
        "functional_review", "code_review", "security_review",
    ]


def test_skill_table_matches_config_models():
    rows = _table_rows()
    documented = {name: _first_code_span(rows.get(name)) for name in CONFIG["roles"]}
    assert documented == _expected_models()


def test_stage_transitions_point_at_known_stages():
    ids = {stage["id"] for stage in CONFIG["stages"]} | {"output"}
    dangling = [
        (stage["id"], key, stage[key])
        for stage in CONFIG["stages"]
        for key in ("next", "on_good", "on_not_good", "on_design_defect", "on_fail")
        if key in stage and stage[key] not in ids
    ]
    unknown_owners = [
        (stage["id"], stage["owner"])
        for stage in CONFIG["stages"]
        if stage["owner"] != "coordinator" and stage["owner"] not in CONFIG["roles"]
    ]
    assert dangling == []
    assert unknown_owners == []


def test_loop_is_capped():
    assert CONFIG["loop_policy"]["max_not_good_per_gate"] == 3
    assert CONFIG["loop_policy"]["on_cap"] == "ask_user_stop_or_continue"


def test_skill_md_fits_the_context_budget():
    assert len(SKILL.splitlines()) <= 200


def test_every_reference_is_explicitly_read():
    """K2: a references/ file nobody is told to read is dead weight."""
    for ref in sorted((SKILL_DIR / "references").glob("*.md")):
        assert re.search(rf"Read `references/{ref.name}`", SKILL), ref.name


def test_full_documentation_exists():
    headings = {
        name: (SKILL_DIR / name).read_text().splitlines()[0]
        for name in ("README.md", "DESIGN.md")
    }
    assert headings == {"README.md": "# H2O", "DESIGN.md": "# H2O: design notes"}
    script_lines = (SKILL_DIR / "scripts" / "h2o_gate.py").read_text().splitlines()
    assert script_lines[0] == "#!/usr/bin/env python3"


def test_readme_and_models_reference_match_config():
    for doc in ("README.md", "references/models.md"):
        text = (SKILL_DIR / doc).read_text()
        documented = {}
        for name in CONFIG["roles"]:
            row = next((l for l in text.splitlines() if l.startswith(f"| `{name}` |")), None)
            model_cell = row.split("|")[2] if row else None
            documented[name] = _first_code_span(model_cell)
        assert documented == _expected_models(), doc


def test_gate_commands_named_in_skill_exist_in_script():
    script = (SKILL_DIR / "scripts" / "h2o_gate.py").read_text()
    defined = set(re.findall(r'add_parser\("([\w-]+)"', script))
    named = set(re.findall(r"h2o_gate\.py (\w[\w-]*)", SKILL))
    assert named - defined == set()


# Split so this file never matches itself.
_CORP_PATTERNS = [re.compile("".join(p), re.I) for p in (
    ("-l", "-tf-"), ("launch", "-candidate"), ("team", "food"), ("3p", "-wtu"),
    ("gemini-pro", "-coordinator"), ("jet", "ski"), (r"(?<![\w-])opus-5", r"\.5"),
)]


def test_no_corp_catalogue_identifiers_in_skill():
    """The repo is public: only public catalogue IDs may appear."""
    for path in sorted(SKILL_DIR.rglob("*")):
        if path.is_file() and path.suffix in {".md", ".json", ".py"} and "__pycache__" not in path.parts:
            text = path.read_text()
            for pattern in _CORP_PATTERNS:
                assert not pattern.search(text), (path.name, pattern.pattern)


def test_skill_declares_its_own_model_ruleset():
    models_ref = (SKILL_DIR / "references" / "models.md").read_text()
    counts = {
        "SKILL.md": len(re.findall(r"\*\*H2O has its own model ruleset", SKILL)),
        "references/models.md": len(re.findall(r"\*\*H2O has its own model ruleset", models_ref)),
    }
    assert counts == {"SKILL.md": 1, "references/models.md": 1}


def _documented_escalation(row):
    """Escalation target a doc row names, e.g. "`gemini-4-hydrogen-high` -> `-xhigh`".

    The target is written as a suffix span (`-xhigh`) that replaces the base
    model's last segment, or as a full model id.
    """
    cells = (row or "").split("|")[2:]  # skip the role-name cell
    spans = re.findall(r"`([^`]+)`", "|".join(cells))
    if len(spans) < 2:
        return None
    base, target = spans[0], spans[1]
    if target.startswith("-"):
        return base.rsplit("-", 1)[0] + target
    return target


def _escalating_roles():
    return {name: role["escalate_to"] for name, role in CONFIG["roles"].items() if "escalate_to" in role}


def test_documented_escalation_targets_match_config():
    docs = {
        "SKILL.md": SKILL,
        "README.md": (SKILL_DIR / "README.md").read_text(),
        "references/models.md": (SKILL_DIR / "references" / "models.md").read_text(),
    }
    assert _escalating_roles(), "config should declare at least one escalation"
    for doc, text in docs.items():
        for name, target in _escalating_roles().items():
            row = next((l for l in text.splitlines() if l.startswith(f"| `{name}` |")), None)
            assert row is not None, (doc, name)
            assert _documented_escalation(row) == target, (doc, name)


def test_escalation_parity_catches_a_mismatched_target():
    row = "| `implementer` | `gemini-4-hydrogen-high` -> `-high` | Gemini 4 Hydrogen |"
    assert _documented_escalation(row) == "gemini-4-hydrogen-high"
    assert _documented_escalation(row) != CONFIG["roles"]["implementer"]["escalate_to"]
