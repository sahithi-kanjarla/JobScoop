from pipeline.asks import musts, read_asks

POST = """About us
We love Kafka and Go.

What you will do
- Build services with Kubernetes

Requirements:
- Strong Python, and experience with AWS or GCP
- One of: React, Vue, Angular
- Comfortable with SQL and Git
- Docker is a plus

Nice to have
- Terraform

Perks
- Free lunch and a Java island trip
"""


def test_only_must_haves_count_and_a_choice_is_one():
    assert musts(POST) == ["Python", "AWS|GCP", "React|Vue|Angular", "SQL", "Git"]


def test_a_heading_can_carry_its_content():
    assert musts("Skills: Python, SQL\nLocation: Pune\nGood to have: Kafka") == ["Python", "SQL"]
    assert musts("We use Python and Kafka every day.") == []  # no requirements part: not known


def test_asked_for_alone_beats_a_choice():
    text = "Requirements\n- Python or Java\n- 2 years of Python\n- Python, Java or Go"
    assert musts(text) == ["Python"]


def test_students_and_graduation_years():
    a = read_asks("Eligibility: Currently pursuing a B.Tech. Year of graduation 2028.", True)
    assert a.students and a.batch == [2028]
    assert read_asks("Open to the 2025-2027 batch", True).batch == [2025, 2026, 2027]
    assert read_asks("2026/2027 pass outs can apply", True).batch == [2026, 2027]
    both = read_asks("Currently pursuing, or recently completed, a B.Tech", True)
    assert not both.students
    # Somebody's story in a job for anyone.
    assert read_asks("Founded by the class of 2021", False).as_row() == {}
