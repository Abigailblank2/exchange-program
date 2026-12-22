"""Look up the current course codes of Sapienza courses in the official catalogue.

Sapienza renumbered its courses for the 2026/27 regulation. The catalogue at
corsidilaurea.uniroma1.it lists, for each degree programme, every course with
its code, SSD tag, year and a link to the course page. New-regulation codes are
tagged with the new SSD format (e.g. INFO-01/A); the previous regulation uses
the old format (e.g. INF/01).

Usage:  py -3 fetch_sapienza_codes.py            # resume, fill in missing
        py -3 fetch_sapienza_codes.py --all      # refresh everything
Writes sapienza_codes.json (keyed by site course ID), read by build_data.py.
"""
import json
import re
import sys
import time
import unicodedata
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "sapienza_codes.json"
SITE = "https://corsidilaurea.uniroma1.it"

# Degree programmes that teach the courses on the site (id, name).
PROGRAMMES = [
    (33508, "Computer Science (MSc)"),
    (33502, "Applied Computer Science and Artificial Intelligence (BSc)"),
    (33503, "Computer Science (BSc)"),
    (33513, "Artificial Intelligence (MSc)"),
    (33514, "Artificial Intelligence and Robotics (MSc)"),
    (33515, "Engineering in Computer Science and Artificial Intelligence (MSc)"),
    (33516, "Cybersecurity (MSc)"),
    (33519, "Data Science (MSc)"),
    (33574, "Cognitive neuroscience (MSc)"),
    (33575, "Cognitive Neurosciences and Psychological Rehabilitation (MSc)"),
    (33455, "Bioinformatics (MSc)"),
    (33501, "Computer and Control Engineering (BSc)"),
    (33509, "Control Engineering (MSc)"),
    (33593, "Mathematical Sciences for Artificial Intelligence (MSc)"),
    (33579, "Personnel, Work and Organizational Psychology (MSc)"),
]
PAGES = ("attendance/lessons-plan", "study-plan")

NEW_SSD = re.compile(r"^[A-Z]+-\d\d/[A-Z]$")
# The "lessons-plan" page links every course; the "study-plan" page often has no link.
ROW = re.compile(
    r'<span class="activity-code">([^<]+)</span>\s*\|\s*<span class="activity-name">'
    r'(?:<a href="([^"]*)">)?([^<]+?)(?:</a>)?</span>\s*<strong[^>]*>([^<]*)</strong></td><td>([^<]*)</td><td>([^<]*)</td>',
    re.S,
)


def get(url, tries=3):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2)
    print("   could not fetch", url, last, file=sys.stderr)
    return None


def norm(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def clean_title(title):
    title = re.sub(r"^\d+\s*-\s*", "", title)
    return title.split(" _ ")[0].strip()


def load_courses():
    text = (ROOT / "data.js").read_text(encoding="utf-8")
    data = json.loads(text[text.index("{"): text.rindex("}") + 1])
    uni = next(u for u in data["universities"] if u["name"] == "Sapienza University of Rome")
    return uni["courses"]


def scan_archive():
    """old code -> set of programme ids that listed it in the 2025/26 archive."""
    where = defaultdict(set)
    for pid, _ in PROGRAMMES:
        html = get(f"{SITE}/en/course/{pid}/attendance/lessons-plan")
        if not html:
            continue
        ids = dict(re.findall(r'<option value="(\d{4})-(\d+)"', html))
        prev = ids.get("2025")
        if not prev:
            continue
        old = get(f"{SITE}/en/archive/2025/{prev}/attendance/lessons-plan?code={prev}&year=2025")
        if not old:
            continue
        for code, _link, _title, _ssd, _y, _s in ROW.findall(old):
            where[code.strip()].add(pid)
    return where


def scan_catalogue():
    """title -> list of dicts (code, ssd, year, programme, url)"""
    found = defaultdict(list)
    for pid, pname in PROGRAMMES:
        count = 0
        for page in PAGES:
            html = get(f"{SITE}/en/course/{pid}/{page}")
            if not html:
                continue
            for code, link, title, ssd, year, sem in ROW.findall(html):
                ssd_tag = ssd.split("]")[0].strip(" [")
                entry = {
                    "code": code.strip(),
                    "title": title.strip(),
                    "ssd": ssd_tag,
                    "year": year.strip(),
                    "programme": pname,
                    "programmeId": pid,
                    "url": (SITE + link if link.startswith("/") else link) if link else "",
                    "page": page,
                }
                bucket = found[norm(title)]
                same = [e for e in bucket if e["code"] == entry["code"] and e["programmeId"] == pid]
                if not same:
                    bucket.append(entry)
                    count += 1
                elif entry["url"] and not same[0]["url"]:
                    same[0]["url"] = entry["url"]
        print(f"  {pid} {pname}: {count} distinct entries", flush=True)
    return found


def choose(entries, site_code, archive):
    """Pick the current entry for a site course; return (entry, basis, note).

    The same title can be a different course in another programme, so when the
    old code is known to belong to a programme (listed in the 2026/27 catalogue
    or in the 2025/26 archive) we only look inside those programmes.
    """
    old_programmes = {e["programmeId"] for e in entries if e["code"] == site_code}
    old_programmes |= archive.get(site_code, set())
    scoped = [e for e in entries if e["programmeId"] in old_programmes]
    if scoped:
        pool = scoped
        basis = "same programme as the old code"
    else:
        pool = list(entries)
        basis = "title match only"
    new = [e for e in pool if NEW_SSD.match(e["ssd"])]
    use = new or pool
    codes = sorted({e["code"] for e in use})
    use.sort(key=lambda e: (e["page"] != "study-plan", e["year"], e["programmeId"]))
    best = use[0]
    note = ""
    if len(codes) > 1:
        note = "several codes in the catalogue: " + ", ".join(codes)
    elif not new:
        note = "unchanged: not renumbered in the 2026/27 catalogue"
    return best, basis, note


def main():
    refresh = "--all" in sys.argv
    existing = {} if refresh or not OUT.exists() else json.loads(OUT.read_text(encoding="utf-8"))
    courses = load_courses()
    todo = [c for c in courses if str(c["id"]) not in existing]
    if not todo:
        print("nothing to do")
        return
    print("scanning catalogue ...", flush=True)
    catalogue = scan_catalogue()
    print("scanning 2025/26 archive to place old codes ...", flush=True)
    archive = scan_archive()
    results = dict(existing)
    for c in todo:
        title = clean_title(c["title"])
        entries = catalogue.get(norm(title))
        if not entries:
            results[str(c["id"])] = {"siteCode": c["code"], "found": False, "title": title}
            continue
        best, basis, note = choose(entries, c["code"], archive)
        results[str(c["id"])] = {
            "siteCode": c["code"],
            "found": True,
            "code": best["code"],
            "title": best["title"],
            "ssd": best["ssd"],
            "programme": best["programme"],
            "programmeId": best["programmeId"],
            "url": best["url"] or f"{SITE}/en/course/{best['programmeId']}/study-plan",
            "basis": basis,
            "note": note,
            "all": sorted({(e["code"], e["ssd"], e["programme"]) for e in entries}),
        }
    OUT.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    ok = sum(1 for v in results.values() if v["found"])
    print(f"{ok} of {len(results)} courses found in the catalogue")
    for cid, v in results.items():
        if not v["found"]:
            print("   NOT FOUND:", cid, v["siteCode"], v["title"])


if __name__ == "__main__":
    main()
