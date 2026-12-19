import pytest
from pydantic import ValidationError

from app.schemas.profile import Bullet, Contact, Profile, Project


def test_ids_are_generated_and_unique():
    a, b = Bullet(text="x"), Bullet(text="y")
    assert a.id != b.id
    assert len(a.id) == 8


def test_source_defaults_to_resume():
    assert Bullet(text="x").source == "resume"


def test_user_added_source_is_allowed():
    assert Bullet(text="x", source="user_added").source == "user_added"


def test_invalid_source_is_rejected():
    with pytest.raises(ValidationError):
        Bullet(text="x", source="made_up")


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        Bullet(text="x", surprise=1)


def test_profile_json_round_trip():
    profile = Profile(
        contact=Contact(name="Ada"),
        projects=[
            Project(name="Demo", tech=["Python"], bullets=[Bullet(text="Built X")])
        ],
    )
    restored = Profile.model_validate_json(profile.model_dump_json())
    assert restored == profile