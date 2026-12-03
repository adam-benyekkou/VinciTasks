"""Non-régression de la règle R2 : revue par un tiers sur main et en production."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTECTIONS = ROOT / ".github" / "protections"


def _ruleset():
    return json.loads((PROTECTIONS / "ruleset-main.json").read_text(encoding="utf-8"))


def _regle(type_regle):
    regles = [r for r in _ruleset()["rules"] if r["type"] == type_regle]
    assert len(regles) == 1, f"règle {type_regle} absente ou en double"
    return regles[0]["parameters"]


def test_ruleset_requires_at_least_one_approval():
    assert _regle("pull_request")["required_approving_review_count"] >= 1


def test_ruleset_requires_fresh_approval_by_a_third_party():
    pull_request = _regle("pull_request")
    assert pull_request["require_last_push_approval"] is True
    assert pull_request["dismiss_stale_reviews_on_push"] is True


def test_ruleset_has_no_bypass_and_is_active():
    ruleset = _ruleset()
    assert ruleset["bypass_actors"] == []
    assert ruleset["enforcement"] == "active"


def test_ruleset_requires_governance_check():
    checks = _regle("required_status_checks")["required_status_checks"]
    assert "Gouvernance (R2)" in [c["context"] for c in checks]


def test_production_prevents_self_review():
    production = json.loads(
        (PROTECTIONS / "environnement-production.json").read_text(encoding="utf-8")
    )
    assert production["prevent_self_review"] is True
