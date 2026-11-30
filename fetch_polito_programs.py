# -*- coding: utf-8 -*-
"""Look up, on polito.it, the degree programmes that teach each Politecnico di Torino course.

Reads the Torino courses from data.js, queries the official course guide by course code
(newest academic year first) and writes polito_programs.json, keyed by course ID.
"""
import html as htmllib
import json
import re
import sys
import time
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data.js"
OUT = ROOT / "polito_programs.json"
YEARS = [2027, 2026, 2025, 2024, 2023]  # p_a_acc is the END year: 2027 = A.A. 2026/27
URL = "https://didattica.polito.it/pls/portal30/gap.pkg_guide.viewGap?p_cod_ins={code}&p_a_acc={year}&p_header=S&p_lang=EN"
FIRST_TWO = {"O": "0", "I": "1", "B": "8", "S": "5"}


# BGU's code is not a current PoliTo code, so these were matched by title and credits instead.
CODE_OVERRIDES = {
    "4588": {
        "codes": ["02LTHWW"],
        "note": "BGU's code 36113681 is not a current PoliTo code. Matched by title and credits (6): Electronic devices, 02LTHWW.",
    },
}


def words(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def titles_agree(bgu_title, polito_title):
    """True when the PoliTo course behind a code is plausibly the course BGU approved."""
    a, b = words(bgu_title), words(polito_title)
    if not a or not b:
        return False
    if set(a) <= set(b) or set(b) <= set(a):
        return True
    return SequenceMatcher(None, " ".join(a), " ".join(b)).ratio() >= 0.7


def load_torino_courses():
    text = DATA.read_text(encoding="utf-8")
    payload = json.loads(text.split("=", 1)[1].strip().rstrip(";"))
    uni = next(u for u in payload["universities"] if u["name"] == "Politecnico di Torino")
    return uni["courses"]


def candidate_codes(raw):
    """A code field can hold several codes and typos (letter O for zero, and so on)."""
    seen = []
    for part in re.split(r"[/,\s]+|(?<=[A-Za-z0-9])-(?=[0-9OIB]{2}[A-Za-z0-9]{3,})", raw or ""):
        part = part.strip().upper()
        if not part:
            continue
        variants = [part]
        if re.fullmatch(r"[0-9OIBS]{2}[0-9A-Z]{5}", part):
            fixed = "".join(FIRST_TWO.get(ch, ch) for ch in part[:2]) + part[2:].replace("0", "O")
            variants.insert(0, fixed)
        for variant in variants:
            if variant not in seen:
                seen.append(variant)
    return seen


def fetch(code, year):
    url = URL.format(code=code, year=year)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return url, response.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return url, ""


def strip_tags(fragment):
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def parse(page):
    title_match = re.search(r'<h3[^>]*class="text-primary[^"]*"[^>]*>(.*?)</h3>', page, re.S)
    title = strip_tags(title_match.group(1)) if title_match else ""
    year_match = re.search(r"A\.A\. (\d{4}/\d{2})", page)
    block = re.search(r"Degree programme\(s\)\s*</div>\s*<div[^>]*>(.*?)</div>", page, re.S)
    programmes = []
    if block:
        for item in re.findall(r"<p[^>]*>(.*?)</p>", block.group(1), re.S):
            for line in re.split(r"<br\s*/?>", item):
                text = strip_tags(line)
                if text:
                    programmes.append(text)
    return title, (year_match.group(1) if year_match else ""), programmes


LEVELS = [
    (re.compile(r"^(?:1st degree and )?Bachelor-level of the Bologna process in ", re.I), "BSc"),
    (re.compile(r"^Master of science-level of the Bologna process in ", re.I), "MSc"),
    (re.compile(r"^Master of science-level of the Bologna process \(single cycle\) in ", re.I), "MSc"),
    (re.compile(r"^Doctorate[^ ]* in ", re.I), "PhD"),
]


def tidy_programmes(entries):
    """Merge the Italian and English forms of the same programme and shorten the degree level."""
    best = {}
    order = []
    for entry in entries:
        text = entry.strip()
        level = ""
        for pattern, label in LEVELS:
            if pattern.search(text):
                level = label
                text = pattern.sub("", text)
                break
        place = ""
        place_match = re.search(r"\s+-\s+([^-()]+)$", text)
        if place_match:
            place = place_match.group(1).strip()
            text = text[: place_match.start()].strip()
        base = re.sub(r"\s*\([^)]*\)", "", text).strip().lower()
        key = (level, base)
        label = f"{level} {text}".strip()
        if place and place.lower() != "torino":
            label += f" ({place})"
        if key not in best:
            best[key] = label
            order.append(key)
        elif len(label) > len(best[key]):
            best[key] = label
    return [best[key] for key in order]


def main():
    refresh_all = "--all" in sys.argv
    results = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() and not refresh_all else {}
    courses = load_torino_courses()
    for course in courses:
        if results.get(course["id"], {}).get("code") and "rawProgrammes" in results[course["id"]]:
            continue  # already looked up; run with --all to refresh everything
        found = None
        tried = []
        override = CODE_OVERRIDES.get(course["id"], {})
        for code in override.get("codes") or candidate_codes(course["code"]):
            for year in YEARS:
                url, page = fetch(code, year)
                time.sleep(0.25)
                title, academic_year, programmes = parse(page)
                tried.append(f"{code}/{year}")
                if title and programmes:
                    found = {
                        "code": code,
                        "academicYear": academic_year,
                        "polito_title": title,
                        "programmes": tidy_programmes(programmes),
                        "rawProgrammes": programmes,
                        "url": URL.format(code=code, year=year).replace("&p_header=S", ""),
                    }
                    if override.get("note"):
                        found["note"] = override["note"]
                    break
            if found:
                break
        results[course["id"]] = found or {"code": None, "tried": tried}
        status = f"{found['code']} {found['academicYear']} ({len(found['programmes'])} entries)" if found else "NOT FOUND"
        print(f"{course['id']:>5} {course['code']!r:28} {course['title'][:42]:42} -> {status}", flush=True)
    # Flag rows where the code leads to a differently named PoliTo course.
    titles = {course["id"]: course["title"] for course in courses}
    for cid, entry in results.items():
        if entry.get("code") and cid in titles:
            entry["titleMatch"] = titles_agree(titles[cid], entry["polito_title"]) or bool(entry.get("note"))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("found", sum(1 for v in results.values() if v.get("code")), "of", len(results))
    for cid, entry in results.items():
        if entry.get("code") and not entry["titleMatch"]:
            print(f"CHECK {cid}: BGU says {titles[cid]!r}, PoliTo code {entry['code']} is {entry['polito_title']!r}")


if __name__ == "__main__":
    main()
