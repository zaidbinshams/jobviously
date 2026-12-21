from app.services.keywords import extract_job_keywords, find_skills, lookup_skill


def names(text):
    return set(find_skills(text))


# --- finding skills ---------------------------------------------------------


def test_finds_skills_regardless_of_capitals_and_alias():
    assert names("We use python3, POSTGRES and node.js daily.") == {"Python", "PostgreSQL", "Node.js"}


def test_counts_every_mention():
    assert find_skills("Python here, python there, and Python again.") == {"Python": 3}


def test_a_skill_is_not_found_inside_a_longer_word():
    assert names("JavaScript and PostgreSQL") == {"JavaScript", "PostgreSQL"}  # not Java, not SQL
    assert names("Scripting in Typescripty ways") == set()


def test_c_is_not_found_in_c_plus_plus_or_c_sharp():
    assert names("C++ and C# experience") == {"C++", "C#"}
    assert "C" in names("Fluent in C, C++ and Rust")


def test_r_is_not_found_in_r_and_d():
    assert names("Join our R&D team") == set()
    assert names("Analysis in R and Python") == {"R", "Python"}


def test_words_that_are_also_skills_need_the_exact_capital():
    assert names("A swift response to the rest of the team, a rust-colored door") == set()
    assert names("We use Swift and Rust") == {"Swift", "Rust"}


def test_go_excel_and_express_are_not_found_in_ordinary_sentences():
    text = "Go beyond expectations, excel at your work and express interest."
    assert names(text) == set()


def test_go_excel_and_express_are_found_in_a_list_of_skills():
    assert names("Languages: Python, Go, SQL") == {"Python", "Go", "SQL"}
    assert names("- Excel") == {"Excel"}
    assert names("Backend: Express, MongoDB") == {"Express.js", "MongoDB"}


def test_golang_always_means_go():
    assert names("We write Golang services") == {"Go"}


def test_the_more_specific_skill_wins():
    assert names("Experience with React Native") == {"React Native"}
    assert names("React and React Native") == {"React", "React Native"}
    assert names("We use Spring Boot") == {"Spring Boot"}


def test_spaces_and_hyphens_are_interchangeable():
    assert names("machine-learning and Machine   Learning") == {"Machine Learning"}


def test_symbols_in_names_work():
    assert names("CI/CD pipelines in .NET and ASP.NET") == {"CI/CD", ".NET", "ASP.NET"}


def test_a_skill_at_the_end_of_a_sentence_is_found():
    assert names("We love Python.") == {"Python"}


def test_unknown_words_are_ignored():
    assert names("Excellent communication, ownership, and a sense of humour.") == set()


# --- naming a whole list item ----------------------------------------------


def test_lookup_skill_understands_spellings_of_a_whole_item():
    assert lookup_skill("Go") == "Go"
    assert lookup_skill("node js") == "Node.js"
    assert lookup_skill("React-Native") == "React Native"
    assert lookup_skill("C#") == "C#"
    assert lookup_skill("C++") == "C++"
    assert lookup_skill("Basket weaving") is None


# --- required or preferred --------------------------------------------------


def importance(text):
    return {k.name: k.importance for k in extract_job_keywords(text)}


def test_skills_are_required_by_default():
    assert importance("We use Python and Docker.") == {"Python": "required", "Docker": "required"}


def test_a_nice_to_have_section_makes_skills_preferred():
    text = """Requirements:
- Python
- SQL

Nice to have:
- Docker
- Kubernetes
"""
    assert importance(text) == {
        "Python": "required",
        "SQL": "required",
        "Docker": "preferred",
        "Kubernetes": "preferred",
    }


def test_a_requirements_heading_after_nice_to_have_switches_back():
    text = """Nice to have:
- Docker

Responsibilities:
- Build services in Python
"""
    assert importance(text) == {"Docker": "preferred", "Python": "required"}


def test_words_like_preferred_or_a_plus_mark_a_single_line():
    text = """Python is required.
Experience with Docker is a plus.
Kubernetes preferred.
"""
    assert importance(text) == {"Python": "required", "Docker": "preferred", "Kubernetes": "preferred"}


def test_one_required_mention_makes_the_skill_required():
    text = """Docker is a plus.
Requirements:
- Docker in production
"""
    assert importance(text) == {"Docker": "required"}


def test_a_bullet_that_mentions_a_plus_is_not_read_as_a_heading():
    # A short bullet is an item, not a heading, so it must not switch the section.
    text = """- Docker, a plus
- Python
"""
    assert importance(text) == {"Docker": "preferred", "Python": "required"}


def test_required_come_first_then_the_most_mentioned():
    text = """Docker. Docker. Docker.
Python, Python.
Kubernetes
Nice to have:
- Redis
- Redis
- Terraform
"""
    ordered = [(k.name, k.importance) for k in extract_job_keywords(text)]
    assert ordered == [
        ("Docker", "required"),
        ("Python", "required"),
        ("Kubernetes", "required"),
        ("Redis", "preferred"),
        ("Terraform", "preferred"),
    ]


def test_text_with_no_known_skills_gives_nothing():
    assert extract_job_keywords("We are a friendly team who likes cake.") == []