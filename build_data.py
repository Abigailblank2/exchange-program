# -*- coding: utf-8 -*-
"""Match approved CS courses to partner universities from the options export."""
import json
import unicodedata
from datetime import datetime, date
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
    ("Czech Republic", "Charles University Prague"),
    ("Czech Republic", "Masaryk University"),
    ("Georgia", "Georgian Institute of Public Affairs"),
    ("Germany", "Catholic University of Eichstaett-Ingolstadt"),
    ("Germany", "Chemnitz University of Technology"),
    ("Germany", "DHBW Mosbach"),
    ("Germany", "Europa-University Flensburg"),
    ("Germany", "Free University of Berlin"),
    ("Germany", "Friedrich Alexander Universitat Erlangen-Nurnberg"),
    ("Germany", "Friedrich-Schiller University Jena"),
    ("Germany", "Georg-August-University Göttingen"),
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
]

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
    for uni in by_name.values():
        uni["courses"].sort(key=lambda c: (semester_order.get(c["semester"], 9), c["title"].lower(), c["code"]))
        uni["listedAs"].sort()

    universities = []
    for country, name in PARTNERS:
        universities.append(by_name[name])

    payload = {
        "generatedFrom": {
            "courses": "exchange-approved-courses.xlsx",
            "universities": "STAStudiesAbroadSearchUniversity.pdf",
        },
        "note": "The university PDF is a printout that ends on page 12 of 13, in the middle of the Temple University row. Schools that appeared only on the missing last page are not included.",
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
    if unknown and set(unknown) - set(excluded):
        print("UNMAPPED", sorted(set(unknown)))
    for uni in universities:
        if uni["courses"]:
            print(f"{len(uni['courses']):4}  {uni['country']}  |  {uni['name']}  |  {', '.join(uni['listedAs'])}")


if __name__ == "__main__":
    main()
