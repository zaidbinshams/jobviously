"""Adding a skill to the profile for good, when the user says they really have it."""

from app.schemas.profile import Profile, Skill, SkillGroup

# Skills added from a job analysis go in their own group, marked as added by the user.
# The user can rename the group or move the skills in the profile editor.
ADDED_GROUP = "Other skills"


def add_skill(profile: Profile, name: str) -> Profile:
    """A copy of the profile with the skill added, tagged `user_added`. Nothing else changes."""
    updated = profile.model_copy(deep=True)
    group = next(
        (g for g in updated.skill_groups if g.source == "user_added" and g.category == ADDED_GROUP),
        None,
    )
    if group is None:
        group = SkillGroup(category=ADDED_GROUP, source="user_added")
        updated.skill_groups.append(group)
    if not any(skill.name.lower() == name.lower() for skill in group.skills):
        group.skills.append(Skill(name=name, source="user_added"))
    return updated