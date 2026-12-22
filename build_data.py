# -*- coding: utf-8 -*-
"""Match approved CS courses to partner universities from the options export."""
import json
import re
import unicodedata
from datetime import datetime, date
from pathlib import Path
from openpyxl import load_workbook

XLSX = r"c:\Users\User\AppData\Local\Cursor\AgentStores\cursor_agent_stores\bc-95489668-3427-430a-938f-40fd53a66ccb\files\docs\exchange-approved-courses.xlsx"
OUT = r"c:\Users\User\Exchange program\data.js"

# Partner universities, in the order they appear in the options PDF.
# Courses are attached only when the host university is one of these.
PARTNERS = [
    ("Argentina", "Universidad Torcuato Di Tella"),
    ("Austria", "Lauder Business School"),
    ("Austria", "MCI Management Center Innsbruck"),
    ("Austria", "University of Innsbruck"),
    ("Brazil", "PUCRS"),
    ("Brazil", "University of Fortaleza"),
    ("Canada", "McGill University"),
    ("Canada", "Queen's University"),
    ("Canada", "Huron University"),
    ("Czech Republic", "Charles University Prague"),
    ("Czech Republic", "Czech University of Life Sciences Prague"),  # added on request
    ("Czech Republic", "Masaryk University"),
    ("France", "Sciences Po Paris"),
    ("Georgia", "Georgian Institute of Public Affairs"),
    ("Germany", "Catholic University of Eichstaett-Ingolstadt"),
    ("Germany", "Chemnitz University of Technology"),
    ("Germany", "DHBW Mosbach"),
    ("Germany", "Eberhard Karls University of Tübingen"),  # added on request
    ("Germany", "Europa-University Flensburg"),
    ("Germany", "Free University of Berlin"),
    ("Germany", "Friedrich Alexander Universitat Erlangen-Nurnberg"),
    ("Germany", "Friedrich-Schiller University Jena"),
    ("Germany", "Georg-August-University Göttingen"),
    ("Germany", "Hamburg University of Technology"),
    ("Germany", "Leipzig University"),
    ("Germany", "Ludwig Maximilians University Munich (LMU)"),
    ("Germany", "Munich University of Applied Sciences"),
    ("Germany", "Regensburg University of Applied Sciences (OTH)"),
    ("Germany", "Technical University of Berlin (TUB)"),
    ("Germany", "Technical University of Darmstadt"),
    ("Germany", "TU Dortmund University"),
    ("Germany", "University of Cologne"),
    ("Germany", "University of Duisburg-Essen"),
    ("Germany", "University of Konstanz"),
    ("Germany", "University of Oldenburg"),
    ("Germany", "University of Regensburg"),
    ("Germany", "University of Wuppertal"),
    ("Germany", "Zeppelin University"),
    ("Hungary", "University of Pécs"),
    ("India", "Indian Institute of Science"),
    ("India", "Indian Institute of Technology"),
    ("India", "Madras Christian College"),
    ("India", "Thiagarajar College of Engineering"),
    ("Italy", "Politecnico di Torino"),
    ("Italy", "Sapienza University of Rome"),
    ("Italy", "University of Genova"),
    ("Italy", "University of Siena"),  # added on request
    ("Italy", "University of Trento"),
    ("Korea", "University of Seoul"),
    ("Lithuania", "Mykolas Romeris University"),
    ("Mexico", "Tecnologico de Monterrey"),
    ("Netherlands", "University of Groningen"),
    ("Poland", "University of Warsaw"),
    ("Poland", "University of Wroclaw"),
    ("Taiwan", "National Cheng Kung University (NCKU)"),
    ("Taiwan", "National Tsing Hua University"),
    ("United Kingdom", "University of Essex"),
    ("United States", "Temple University"),
    ("United States", "University of Connecticut"),
    ("Uruguay", "Universidad ORT Uruguay"),
]

POLITO_JSON = Path(__file__).with_name("polito_programs.json")


def load_polito_programs():
    """Degree programmes found on polito.it by fetch_polito_programs.py, keyed by course ID."""
    if not POLITO_JSON.exists():
        return {}
    return json.loads(POLITO_JSON.read_text(encoding="utf-8"))


def attach_programs(course, entry):
    if not entry or not entry.get("code") or not entry.get("programmes"):
        return
    course["programs"] = entry["programmes"]
    course["programsUrl"] = entry["url"]
    course["programsYear"] = entry.get("academicYear", "")
    notes = []
    if entry.get("note"):
        notes.append(entry["note"])
    if entry.get("titleMatch") is False:
        notes.append(
            f"PoliTo's code {entry['code']} is \"{entry['polito_title']}\", not this course name. "
            "Check the code with BGU before relying on this list."
        )
    if notes:
        course["programsNote"] = " ".join(notes)


SAPIENZA_JSON = Path(__file__).with_name("sapienza_codes.json")


def load_sapienza_codes():
    """Current course codes found in Sapienza's catalogue by fetch_sapienza_codes.py, keyed by course ID."""
    if not SAPIENZA_JSON.exists():
        return {}
    return json.loads(SAPIENZA_JSON.read_text(encoding="utf-8"))


def attach_sapienza_code(course, entry):
    """Replace an outdated Sapienza code with the current one, keeping the old one for reference."""
    if not entry:
        return
    if not entry.get("found"):
        course["codeNote"] = (
            "This course is not in Sapienza's 2026/27 catalogue, so the code below is the one "
            "from the approved list and may be outdated."
        )
        return
    if re.match(r"^\d+\s*-\s*.*Catalogo", course["title"]):
        course["title"] = entry["title"]  # the approved list holds a pasted catalogue page title
    notes = []
    if entry["code"] != course["code"]:
        course["previousCode"] = course["code"]
        course["code"] = entry["code"]
    course["codeUrl"] = entry["url"]
    course["codeProgramme"] = entry["programme"]
    if entry.get("basis") == "title match only":
        notes.append(
            "Matched to the Sapienza catalogue by course title only; check it is the same course."
        )
    if notes:
        course["codeNote"] = " ".join(notes)


# Corrections from newer exports of the approved-courses table, keyed by course ID.
# They are applied on top of the spreadsheet so the original file stays untouched.
OVERRIDES = {
    "7525": {"approved": "23/03/2026"},  # Regensburg OTH, Analog circuit technology
}

# Course-file spellings that are the same institution as a partner above.
ALIASES = {
    "Universidad Torcuato Di Tella": "Universidad Torcuato Di Tella",
    "MCI Management Center Innsbruck The Entrepreneurial School": "MCI Management Center Innsbruck",
    "University of Innsbruck": "University of Innsbruck",
    "University of Fortaleza (Unifor)": "University of Fortaleza",
    "McGill University": "McGill University",
    "Queen's University": "Queen's University",
    "Charles University Prague": "Charles University Prague",
    "Charles University Prague (Univerzita Karlova v Praze)": "Charles University Prague",
    "Free University of Berlin (Freie Universitaet)": "Free University of Berlin",
    "Georg-August-University Göttingen": "Georg-August-University Göttingen",
    "Ludwig Maximilians University Munich (LMU)": "Ludwig Maximilians University Munich (LMU)",
    "Regensburg University of Applied Sciences (OTH)": "Regensburg University of Applied Sciences (OTH)",
    "Technical University Berlin (TUB)": "Technical University of Berlin (TUB)",
    "TU Berlin": "Technical University of Berlin (TUB)",
    "Technical University of Darmstadt": "Technical University of Darmstadt",
    "TU Dortmund University": "TU Dortmund University",
    "University of Konstanz": "University of Konstanz",
    "POLITECNICO DI TORINO": "Politecnico di Torino",
    "Politecnico di Torino (PoliTo)": "Politecnico di Torino",
    "Sapienza University of Rome": "Sapienza University of Rome",
    "University of Genova": "University of Genova",
    "University of Trento": "University of Trento",
    "University of Seoul": "University of Seoul",
    "University of Seoul (UOS)": "University of Seoul",
    "Univeristy of Seoul": "University of Seoul",
    "Tecnologico de Monterrey": "Tecnologico de Monterrey",
    "University of Groningen": "University of Groningen",
    "University of Essex": "University of Essex",
    "Temple University": "Temple University",
    "University of Connecticut": "University of Connecticut",
    "Universidad ORT Uruguay": "Universidad ORT Uruguay",
    "Huron University": "Huron University",
    "Sciences Po Paris": "Sciences Po Paris",
    "Hamburg University of Technology": "Hamburg University of Technology",
    "Sienna University": "University of Siena",
    "Siena University": "University of Siena",
    "University of Siena": "University of Siena",
    "Czech University of Life Sciences Prague": "Czech University of Life Sciences Prague",
    "Czech University of Life Sciences": "Czech University of Life Sciences Prague",
    "Eberhard Karls University of Tübingen": "Eberhard Karls University of Tübingen",
    "University of Tübingen": "Eberhard Karls University of Tübingen",
    "Tubingen University": "Eberhard Karls University of Tübingen",
}


def norm(value):
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("universitaet", "universitat")
    text = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(text.split())


ALIAS_BY_NORM = {norm(source): target for source, target in ALIASES.items()}


def cell(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def slug(name):
    return norm(name).replace(" ", "-")


def approved_on(value):
    text = str(value or "").strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return datetime.min


TYPE_PREFIXES = {"vo", "vu", "ps", "ue", "se", "uv"}
STOPWORDS = {"a", "an", "the", "and", "of", "for", "to", "in", "on", "with", "de", "di", "dei", "del"}
BOILERPLATE = {"catalogo", "corsi", "corso", "insegnamento", "laurea", "magistrale", "triennale"}
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}


def edit_distance(left, right):
    if left == right:
        return 0
    if abs(len(left) - len(right)) > 3:
        return 99
    prev2 = None
    prev = list(range(len(right) + 1))
    for i, ca in enumerate(left, 1):
        curr = [i]
        for j, cb in enumerate(right, 1):
            cost = 0 if ca == cb else 1
            best = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
            if prev2 is not None and ca == right[j - 2] and left[i - 2] == cb:
                best = min(best, prev2[j - 2] + 1)
            curr.append(best)
        prev2 = prev
        prev = curr
    return prev[-1]


def close_token(left, right):
    if left == right:
        return True
    if left.isdigit() or right.isdigit():
        return False
    distance = edit_distance(left, right)
    if distance <= 1:
        return True
    if distance <= 2 and min(len(left), len(right)) >= 8:
        return True
    short, long = (left, right) if len(left) <= len(right) else (right, left)
    return len(short) >= 6 and long.startswith(short) and len(long) - len(short) <= 4


def course_tokens(title):
    text = norm(title)
    text = re.sub(r"([a-z])(\d)", r"\1 \2", text)
    text = re.sub(r"(\d)([a-z])", r"\1 \2", text)
    raw = []
    for token in text.split():
        token = ROMAN.get(token, token)
        if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        raw.append(token)
    prefix = raw[0] if raw and raw[0] in TYPE_PREFIXES else ""
    body = raw[1:] if prefix else raw
    numbers = []
    words = []
    for token in body:
        if token in STOPWORDS or token in BOILERPLATE:
            continue
        if token.isdigit():
            if len(token) <= 2:
                numbers.append(token)
        else:
            words.append(token)
    return prefix, tuple(numbers), words


def code_key(course):
    key = re.sub(r"[^a-z0-9]", "", norm(course.get("code")))
    return key if len(key) >= 4 else ""


def tokens_match(left, right):
    if len(left) != len(right) or not left:
        return False
    unused = right[:]
    for token in left:
        found = next((i for i, other in enumerate(unused) if close_token(token, other)), None)
        if found is None:
            return False
        unused.pop(found)
    return True


def subset_match(left, right):
    if not left or not right:
        return False
    short, long = (left, right) if len(left) <= len(right) else (right, left)
    if len(long) - len(short) > 2:
        return False
    unused = long[:]
    for token in short:
        found = next((i for i, other in enumerate(unused) if close_token(token, other)), None)
        if found is None:
            return False
        unused.pop(found)
    companions = {"exercise", "lab", "tutorial", "seminar", "uebung", "ubung"}
    return not any(token in companions for token in unused)


def same_course(left, right):
    prefix_a, numbers_a, words_a = course_tokens(left["title"])
    prefix_b, numbers_b, words_b = course_tokens(right["title"])
    if not words_a or not words_b:
        return False
    if numbers_a != numbers_b:
        return False
    if prefix_a != prefix_b:
        if prefix_a and prefix_b:
            return False
        if code_key(left) == "" or code_key(left) != code_key(right):
            return False
    if tokens_match(words_a, words_b):
        return True
    return code_key(left) != "" and code_key(left) == code_key(right) and subset_match(words_a, words_b)


def keep_latest(courses):
    """Within one university, collapse near-duplicate names and keep the newest approval."""
    parent = list(range(len(courses)))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def unite(left, right):
        left, right = find(left), find(right)
        if left != right:
            parent[right] = left

    for i in range(len(courses)):
        for j in range(i + 1, len(courses)):
            if same_course(courses[i], courses[j]):
                unite(i, j)

    groups = {}
    for index, course in enumerate(courses):
        groups.setdefault(find(index), []).append(course)

    kept = []
    dropped = 0
    grouped = []
    for group in groups.values():
        group.sort(key=lambda course: (approved_on(course["approved"]), int(course["id"] or 0)), reverse=True)
        chosen = dict(group[0])
        chosen["title"] = preferred_title(group, group[0])
        kept.append(chosen)
        grouped.append(group)
        dropped += len(group) - 1
    return kept, dropped, grouped


def preferred_title(group, chosen):
    """Keep the newest approval, but avoid a truncated or catalog title when a clearer one exists."""
    clean = [course for course in group if "catalogo" not in norm(course["title"])]
    pool = clean or [chosen]

    def truncated(title):
        words = course_tokens(title)[2]
        for other in pool:
            if other["title"] == title:
                continue
            other_words = course_tokens(other["title"])[2]
            for token in words:
                if any(len(token) >= 6 and word.startswith(token) and len(word) > len(token) for word in other_words):
                    return True
        return False

    intact = [course for course in pool if not truncated(course["title"])]
    options = intact or pool
    if chosen in options:
        return chosen["title"]
    return max(options, key=lambda course: len(course["title"]))["title"]


def main():
    wb = load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb["Approved Courses"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    by_name = {}
    for country, name in PARTNERS:
        by_name[name] = {
            "id": slug(name),
            "country": country,
            "name": name,
            "courses": [],
            "listedAs": [],
        }

    excluded = {}
    unknown = []
    for row in rows[1:]:
        if not any(c is not None and str(c).strip() for c in row):
            continue
        host = cell(row[2])
        canonical = ALIAS_BY_NORM.get(norm(host))
        course = {
            "id": cell(row[0]),
            "department": cell(row[1]),
            "listedAs": host,
            "country": cell(row[3]),
            "code": cell(row[4]),
            "title": cell(row[5]),
            "hostCredits": cell(row[6]),
            "bguCredits": cell(row[7]),
            "type": cell(row[8]),
            "instead": cell(row[9]),
            "semester": cell(row[10]),
            "approved": cell(row[11]),
            "approvedBy": cell(row[12]),
        }
        course.update(OVERRIDES.get(course["id"], {}))
        if canonical:
            bucket = by_name[canonical]
            bucket["courses"].append(course)
            if host not in bucket["listedAs"]:
                bucket["listedAs"].append(host)
        else:
            unknown.append(host)
            item = excluded.setdefault(host, {"name": host, "country": course["country"], "count": 0})
            item["count"] += 1

    semester_order = {"Fall": 0, "Spring": 1, "Other": 2}
    dropped_total = 0
    polito = load_polito_programs()
    sapienza = load_sapienza_codes()
    for uni in by_name.values():
        kept, dropped, _groups = keep_latest(uni["courses"])
        dropped_total += dropped
        uni["courses"] = kept
        if uni["name"] == "Politecnico di Torino":
            for course in uni["courses"]:
                attach_programs(course, polito.get(course["id"]))
            missing = [c["id"] for c in uni["courses"] if "programs" not in c]
            if missing:
                print("NO PROGRAMMES FOR Torino course ids (run fetch_polito_programs.py):", missing)
        if uni["name"] == "Sapienza University of Rome":
            for course in uni["courses"]:
                attach_sapienza_code(course, sapienza.get(course["id"]))
        uni["courses"].sort(key=lambda c: (semester_order.get(c["semester"], 9), c["title"].lower(), c["code"]))
        uni["listedAs"].sort()

    universities = []
    for country, name in PARTNERS:
        universities.append(by_name[name])

    payload = {
        "generatedFrom": {
            "courses": "exchange-approved-courses.xlsx",
            "universities": "STAStudiesAbroadSearchUniversity 27 November 2026",
        },
        "note": "Partner universities are the 27 November 2026 options list, plus University of Siena, Czech University of Life Sciences Prague and Eberhard Karls University of Tübingen, which were added by request. A course is listed only when its host university is one of these. When the same course appears more than once at one university, including small differences in spelling, only the latest approval is kept.",
        "universities": universities,
        "excluded": sorted(excluded.values(), key=lambda item: (-item["count"], item["name"].lower())),
    }

    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write("window.EXCHANGE_DATA = ")
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write(";\n")

    matched = sum(len(u["courses"]) for u in universities)
    print("partners", len(universities))
    print("matched courses", matched)
    print("with courses", sum(1 for u in universities if u["courses"]))
    print("excluded courses", sum(item["count"] for item in excluded.values()))
    print("excluded universities", len(excluded))
    print("duplicate titles removed", dropped_total)
    if unknown and set(unknown) - set(excluded):
        print("UNMAPPED", sorted(set(unknown)))
    for uni in universities:
        if uni["courses"]:
            print(f"{len(uni['courses']):4}  {uni['country']}  |  {uni['name']}  |  {', '.join(uni['listedAs'])}")


if __name__ == "__main__":
    main()
