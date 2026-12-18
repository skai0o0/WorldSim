import pytest
from pydantic import ValidationError

from server.life.engine import Day
from server.life.package import Package
from server.life.state import initial, packet, replay
from server.life.templates import alley
from server.scene.seed import HUY, MAI, VY

FORMS = {
    "home": {"own": "út", "other": "chị Hai"},
    "company": {"own": "em", "other": "chị Mai"},
    "message": {"own": "em", "other": "chị"},
}


def setting(home):
    data = alley().model_dump()
    data["exchange"] = None
    data["bonds"] = [b for b in data["bonds"] if (b["actor"], b["target"]) != (VY, HUY)]
    for b in data["bonds"]:
        if (b["actor"], b["target"]) == (VY, MAI):
            b["forms"] = FORMS
    for p in data["people"]:
        p["cash"] = 30000 if p["id"] == VY else 0
        p["day_off"] = 0 if home and p["id"] in (VY, MAI) else 6
    return data


@pytest.mark.parametrize("context", ["home", "company"])
def test_private_text_and_meal_offer_use_only_the_current_form(context):
    p = Package.model_validate(setting(context == "home"))
    state = initial(p)
    day = Day(p, state)
    events = day.run()
    assert replay(initial(p), events) == state
    assert day.address(MAI, VY, message=True) == {
        "self_term": "chị",
        "address_term": "em",
    }
    for kind, usage in [("read", "message"), ("offer", context)]:
        [e] = [e for e in events if e["kind"] == kind and MAI in e["seen"]]
        line = e["seen"][MAI]
        assert line["usage"] == usage
        assert (line["self_term"], line["address_term"]) == (
            FORMS[usage]["own"],
            FORMS[usage]["other"],
        )
        assert "forms" not in line and HUY not in str(line)
    if context == "company":
        assert "chị Hai" not in str(packet(p, state, MAI, 1440))


def test_invalid_usage_or_incomplete_form_is_rejected():
    for forms in (
        {"manager": FORMS["home"]},
        {"company": {"own": "chị"}},
        {"home": {"own": "", "other": "em"}},
    ):
        raw = setting(True)
        raw["bonds"][0]["forms"] = forms
        with pytest.raises(ValidationError):
            Package.model_validate(raw)
