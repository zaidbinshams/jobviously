from datetime import datetime, timezone

from app.schemas.jobs import Job
from app.schemas.profile import (
    Achievement,
    Bullet,
    Certification,
    Experience,
    Profile,
    Project,
    Skill,
    SkillGroup,
)
from app.services.matching import analyze_job, profile_skill_evidence

NOW = datetime(2026, 12, 21, tzinfo=timezone.utc)


def job(text: str) -> Job:
    return Job(id="job000000001", title="Engineer", company="Acme", text=text, created_at=NOW, updated_at=NOW)


def profile() -> Profile:
    return Profile(
        skill_groups=[
            SkillGroup(
                category="Languages",
                skills=[Skill(name="Python"), Skill(name="Go"), Skill(name="node js")],
            )
        ],
        projects=[
            Project(
                name="Jobviously",
                tech=["FastAPI", "React", "SQLite"],
                bullets=[Bullet(text="Deployed the API with Docker on a free tier.")],
            )
        ],
        experience=[
            Experience(
                company="Vectr",
                role="Full Stack Intern",
                bullets=[Bullet(text="Built screens in React Native.")],
            )
        ],
        certifications=[Certification(name="AWS Cloud Practitioner", issuer="Amazon")],
        achievements=[Achievement(text="Won a hackathon using LangChain.")],
    )


# --- where the profile shows a skill ---------------------------------------


def test_evidence_comes_from_skills_projects_experience_and_certifications():
    evidence = profile_skill_evidence(profile())

    assert evidence["Python"] == ["Skills: Languages"]
    assert evidence["Go"] == ["Skills: Languages"]  # "Go" as a whole list item counts
    assert evidence["Node.js"] == ["Skills: Languages"]
    assert evidence["FastAPI"] == ["Project: Jobviously"]
    assert evidence["Docker"] == ["Project: Jobviously"]  # found in a bullet
    assert evidence["React Native"] == ["Experience: Full Stack Intern at Vectr"]
    assert evidence["AWS"] == ["Certification: AWS Cloud Practitioner"]
    assert evidence["LangChain"] == ["Achievements"]


def test_react_native_experience_does_not_count_as_react():
    # React shows only because the project lists it; the bullet's "React Native" is its own skill.
    evidence = profile_skill_evidence(profile())

    assert evidence["React"] == ["Project: Jobviously"]


def test_a_skill_shown_in_several_places_lists_each_once_up_to_three():
    p = Profile(
        skill_groups=[SkillGroup(category="Languages", skills=[Skill(name="Python")])],
        projects=[
            Project(name=f"P{n}", bullets=[Bullet(text="Wrote Python. More Python.")]) for n in range(4)
        ],
    )

    places = profile_skill_evidence(p)["Python"]

    assert places == ["Skills: Languages", "Project: P0", "Project: P1"]


def test_a_skill_the_profile_never_mentions_has_no_evidence():
    assert "Kubernetes" not in profile_skill_evidence(profile())


def test_an_empty_profile_has_no_evidence():
    assert profile_skill_evidence(Profile()) == {}


# --- the analysis -----------------------------------------------------------


def test_marks_each_job_skill_as_found_or_missing():
    analysis = analyze_job(profile(), job("Requirements:\n- Python, Docker, Kubernetes"))

    by_name = {k.name: k for k in analysis.keywords}
    assert by_name["Python"].in_profile and by_name["Python"].evidence
    assert by_name["Docker"].in_profile
    assert not by_name["Kubernetes"].in_profile
    assert by_name["Kubernetes"].evidence == []
    assert (analysis.matched_count, analysis.total_count) == (2, 3)


def test_required_skills_count_double_in_the_score():
    # Required Python (2) found, required Kubernetes (2) missing, preferred Docker (1) found: 3 of 5.
    text = "Requirements:\n- Python\n- Kubernetes\n\nNice to have:\n- Docker\n"

    assert analyze_job(profile(), job(text)).score == 60


def test_full_and_zero_matches():
    assert analyze_job(profile(), job("We use Python and FastAPI.")).score == 100
    assert analyze_job(profile(), job("We use Kubernetes and Terraform.")).score == 0


def test_no_known_skills_means_no_score_rather_than_zero():
    analysis = analyze_job(profile(), job("A friendly team that likes cake and long walks."))

    assert analysis.score is None
    assert analysis.keywords == []
    assert analysis.total_count == 0


def test_the_score_does_not_depend_on_how_often_a_skill_is_mentioned():
    once = analyze_job(profile(), job("Python and Kubernetes"))
    often = analyze_job(profile(), job("Python and Kubernetes. Kubernetes! Kubernetes? Kubernetes."))

    assert once.score == often.score == 50


def test_the_same_input_always_gives_the_same_answer():
    text = "Requirements:\n- Python, Docker, Kubernetes, SQL, Redis\nNice to have:\n- Terraform"

    assert analyze_job(profile(), job(text)) == analyze_job(profile(), job(text))