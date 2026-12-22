"""Comparing a saved profile with a job description's skills. Plain code, no AI."""

from app.schemas.analysis import JobAnalysis, KeywordMatch, SkillChoice
from app.schemas.jobs import Job
from app.schemas.profile import Experience, Profile
from app.services.keywords import extract_job_keywords, find_skills, lookup_skill

# A required skill counts twice as much as a preferred one.
WEIGHTS = {"required": 2, "preferred": 1}
MAX_EVIDENCE = 3


def profile_skill_evidence(profile: Profile) -> dict[str, list[str]]:
    """Every known skill the profile shows, with where it shows (up to a few places each)."""
    evidence: dict[str, list[str]] = {}

    def add(skill: str, where: str) -> None:
        places = evidence.setdefault(skill, [])
        if where not in places:
            places.append(where)

    def add_from_text(text: str, where: str) -> None:
        for skill in find_skills(text):
            add(skill, where)

    def add_from_item(item: str, where: str) -> None:
        # A whole item of a list ("Go", "Excel") means the skill; a longer one is read as text.
        skill = lookup_skill(item)
        if skill is not None:
            add(skill, where)
        else:
            add_from_text(item, where)

    for group in profile.skill_groups:
        for skill in group.skills:
            add_from_item(skill.name, f"Skills: {group.category}")

    for project in profile.projects:
        where = f"Project: {project.name}"
        for tech in project.tech:
            add_from_item(tech, where)
        add_from_text(project.name, where)
        for bullet in project.bullets:
            add_from_text(bullet.text, where)

    roles: list[Experience] = [
        *profile.experience,
        *profile.additional_experience,
        *profile.leadership,
    ]
    for role in roles:
        where = f"Experience: {role.role} at {role.company}"
        add_from_text(role.role, where)
        for bullet in role.bullets:
            add_from_text(bullet.text, where)

    for certification in profile.certifications:
        add_from_text(f"{certification.name} {certification.issuer}", f"Certification: {certification.name}")

    for achievement in profile.achievements:
        add_from_text(achievement.text, "Achievements")

    return {skill: places[:MAX_EVIDENCE] for skill, places in evidence.items()}


def _covered(keyword: KeywordMatch) -> bool:
    """The resume for this job may use the skill: the profile shows it, or the user added it for this job."""
    return keyword.in_profile or keyword.choice == "this_job"


def analyze_job(profile: Profile, job: Job, choices: dict[str, SkillChoice] | None = None) -> JobAnalysis:
    """How well the profile covers the skills the job description asks for.

    `choices` are the user's decisions for this job. A skill added "for this job only" counts as covered;
    an ignored skill stays uncovered (ignoring a gap does not make the match better).
    """
    choices = choices or {}
    evidence = profile_skill_evidence(profile)
    keywords = []
    for keyword in extract_job_keywords(job.text):
        in_profile = keyword.name in evidence
        keywords.append(
            KeywordMatch(
                name=keyword.name,
                importance=keyword.importance,
                mentions=keyword.mentions,
                in_profile=in_profile,
                evidence=evidence.get(keyword.name, []),
                # A decision only means something for a skill the profile lacks.
                choice=None if in_profile else choices.get(keyword.name),
            )
        )

    total = sum(WEIGHTS[k.importance] for k in keywords)
    matched = sum(WEIGHTS[k.importance] for k in keywords if _covered(k))
    return JobAnalysis(
        job_id=job.id,
        score=round(100 * matched / total) if total else None,
        keywords=keywords,
        matched_count=sum(1 for k in keywords if _covered(k)),
        total_count=len(keywords),
    )