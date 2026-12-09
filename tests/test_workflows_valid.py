from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")


@pytest.mark.parametrize("workflow", sorted(Path(".github/workflows").glob("*.yml")), ids=lambda p: p.name)
def test_workflow_yaml_is_valid_and_actions_are_pinned(workflow):
    data = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    assert "jobs" in data
    for job in data["jobs"].values():
        for step in job.get("steps", []):
            uses = step.get("uses")
            if uses:
                ref = uses.split("@", 1)[1]
                assert len(ref) == 40 and all(c in "0123456789abcdef" for c in ref), uses
