from app.models import Section

ORDER = [
    Section.OPENING,
    Section.DEPARTMENT_INTRO,
    Section.FACILITIES,
    Section.LABS,
    Section.FACULTY,
    Section.ACHIEVEMENTS,
    Section.STUDENT_ACTIVITIES,
]

TITLES = {
    Section.OPENING: "Welcome",
    Section.DEPARTMENT_INTRO: "About the Department",
    Section.FACILITIES: "Our Facilities",
    Section.LABS: "Our Laboratories",
    Section.FACULTY: "Our Faculty",
    Section.ACHIEVEMENTS: "Our Achievements",
    Section.STUDENT_ACTIVITIES: "Student Life",
}

INTROS = {
    Section.OPENING: "Welcome to the Department of {dept}.",
    Section.DEPARTMENT_INTRO: "The Department of {dept} is committed to academic excellence and innovation.",
    Section.FACILITIES: "Our campus offers modern classrooms, a well stocked library and excellent amenities.",
    Section.LABS: "Students learn hands on in our well equipped laboratories.",
    Section.FACULTY: "Our experienced faculty guide students at every step.",
    Section.ACHIEVEMENTS: "Our students and faculty continue to achieve remarkable success.",
    Section.STUDENT_ACTIVITIES: "Beyond the classroom, students enjoy clubs, events and competitions.",
}


def build_script(department: str, texts_by_section: dict) -> list[dict]:
    """Har section ke liye narration banata hai. texts_by_section: {Section: [text, ...]}"""
    segments = []
    for section in ORDER:
        parts = [INTROS[section].format(dept=department)]
        parts += texts_by_section.get(section, [])
        segments.append({
            "section": section.value,
            "title": TITLES[section],
            "text": " ".join(parts),
        })
    return segments