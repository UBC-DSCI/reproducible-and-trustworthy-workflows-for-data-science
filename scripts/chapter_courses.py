"""Build the chapter map, book/courses.qmd: every chapter and the courses that use it.

Reads each course's view (its sidebar in book/_sidebars/) and the chapter links
in the 522 and 524 syllabus checkouts, writes the chapter map, and prints what
needs fixing. Exits 1 when a sidebar entry or syllabus link has no chapter
behind it, a chapter is missing from the full book's sidebar, or a syllabus
links a chapter that its course's view leaves out.

Usage (from the repository root; `make chapters` runs this):
    uv run python scripts/chapter_courses.py [--syllabus-522 PATH] [--syllabus-524 PATH]
The syllabus paths can also come from SYLLABUS_522 and SYLLABUS_524.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "book"
MAP = BOOK / "courses.qmd"
SITE_URL = "reproducible-and-trustworthy-workflows-for-data-science/"

# Each course: the sidebar file of its view, and whether a syllabus repo links
# chapters by URL. DSCI 310 uses the whole book: the full sidebar, without
# the parts below.
COURSES = ["521", "522", "524", "310"]
SIDEBAR = {"521": "521.yml", "522": "522.yml", "524": "524.yml", "310": "full.yml"}
SYLLABUS_DEFAULT = {
    "522": ROOT.parent / "522" / "DSCI_522_dsci-workflows_students" / "index.qmd",
    "524": ROOT.parent / "524" / "DSCI_524_collab-sw-dev" / "index.qmd",
}
NOT_IN_310 = {"Archive", "From DSCI 521, being merged"}


def front_matter(path):
    text = path.read_text()
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    try:
        return yaml.safe_load(text[3:end]) or {}
    except yaml.YAMLError:
        return {}


def load_pages():
    """Every page: its title and published URL, and the old URLs (aliases) that redirect to it."""
    pages, urls, aliases = {}, {}, {}
    for path in sorted(BOOK.glob("**/*.qmd")):
        rel = path.relative_to(BOOK)
        if rel.parts[0].startswith(("_", ".")) or rel.parts[0] in {"learning_objectives", "readings", "demos"}:
            continue
        meta = front_matter(path)
        folder = rel.parent.as_posix()
        prefix = "" if folder == "." else folder + "/"
        url = prefix + (meta.get("output-file") or rel.with_suffix(".html").name)
        pages[rel.as_posix()] = {"title": str(meta.get("title", rel.stem)), "url": url}
        urls[url] = rel.as_posix()
        for alias in meta.get("aliases") or []:
            aliases[prefix + alias] = rel.as_posix()
    return pages, urls, aliases


def sidebar_entries(contents, section=None):
    """(page, section title) for every page a sidebar lists, in order."""
    for item in contents or []:
        if isinstance(item, str):
            yield item, section
        elif isinstance(item, dict):
            if "href" in item:
                yield item["href"], item.get("section", section)
            if "contents" in item:
                yield from sidebar_entries(item["contents"], item.get("section", section))


def load_sidebar(name):
    path = BOOK / "_sidebars" / name
    if not path.exists():
        return None
    sidebar = yaml.safe_load(path.read_text())["website"]["sidebar"][0]
    return list(sidebar_entries(sidebar["contents"]))


def syllabus_links(path):
    return re.findall(re.escape(SITE_URL) + r"([^\s)\"'#>]+\.html)", path.read_text())


def behind_upstream(path):
    """How many commits the checkout holding `path` is behind its upstream, or None."""
    result = subprocess.run(
        ["git", "-C", str(path.parent), "rev-list", "--count", "HEAD..@{u}"],
        capture_output=True, text=True,
    )
    return int(result.stdout) if result.returncode == 0 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for course in SYLLABUS_DEFAULT:
        default = os.environ.get(f"SYLLABUS_{course}") or SYLLABUS_DEFAULT[course]
        parser.add_argument(f"--syllabus-{course}", type=Path, default=Path(default))
    args = parser.parse_args()

    pages, urls, aliases = load_pages()
    chapters = [p for p in pages if p.startswith("lectures/")]
    errors, notes = [], []

    # Course views: the pages each sidebar lists.
    view = {}
    full = load_sidebar(SIDEBAR["310"])
    part = {page: section for page, section in full}
    for course in COURSES:
        entries = load_sidebar(SIDEBAR[course])
        if entries is None:
            continue
        for page, _ in entries:
            if page not in pages:
                errors.append(f"_sidebars/{SIDEBAR[course]} lists {page}, which doesn't exist")
        if course == "310":
            view[course] = {p for p, s in entries if s not in NOT_IN_310}
        else:
            view[course] = {p for p, _ in entries}
    loaded = re.findall(r"_sidebars/([^\s]+\.yml)", (BOOK / "_quarto.yml").read_text())
    for course in COURSES:
        if course in view and SIDEBAR[course] not in loaded:
            errors.append(f"_sidebars/{SIDEBAR[course]} exists but book/_quarto.yml's metadata-files doesn't load it")
    order = [c for name in loaded for c in COURSES if SIDEBAR[c] == name and c != "310"]

    # Syllabi: the chapters each syllabus links.
    syllabus = {}
    for course, path in ((c, getattr(args, f"syllabus_{c}")) for c in SYLLABUS_DEFAULT):
        if not path.exists():
            notes.append(f"DSCI {course} syllabus not found at {path}, so its links are not checked "
                         f"(set SYLLABUS_{course} to its index.qmd)")
            continue
        behind = behind_upstream(path)
        if behind:
            notes.append(f"DSCI {course} syllabus checkout is {behind} commits behind its upstream: pull it, then rerun")
        syllabus[course] = set()
        for link in sorted(set(syllabus_links(path))):
            if link in urls:
                syllabus[course].add(urls[link])
            elif link in aliases:
                syllabus[course].add(aliases[link])
                notes.append(f"DSCI {course} syllabus links the old URL {link}: it redirects to {pages[aliases[link]]['url']}")
            else:
                errors.append(f"DSCI {course} syllabus links {link}, which no chapter publishes")
        if course in view:
            for page in sorted(syllabus[course] - view[course]):
                errors.append(f"DSCI {course} syllabus links {page}, but the {course} view doesn't list it")

    for page in chapters:
        if page not in part:
            errors.append(f"{page} isn't in the full book's sidebar (_sidebars/full.yml)")

    # Pages that more than one course view lists show only the first sidebar loaded.
    for page in chapters:
        shared = [c for c in order if page in view.get(c, set())]
        if len(shared) > 1:
            notes.append(f"{page} is in the {' and '.join(shared)} views; it shows the {shared[0]} sidebar")

    # TODO: once the 521, 522 and 524 views are all in, list the unused chapters
    # (in DSCI 310's full book but in no MDS course's view or syllabus) under the table.

    def mark(course, page):
        in_view, in_syllabus = page in view.get(course, set()), page in syllabus.get(course, set())
        if in_view and in_syllabus:
            return "✓"
        if in_view:
            return "view" if course in syllabus else "✓"
        if in_syllabus:
            return "syllabus" if course in view else "✓"
        return ""

    rows = sorted(chapters, key=lambda p: ([q for q, _ in full].index(p) if p in part else len(full), p))
    lines = [
        "---",
        'title: "Chapters by course"',
        "---",
        "",
        "<!-- Generated by `make chapters` (scripts/chapter_courses.py). Don't edit by hand:",
        "     change a sidebar in _sidebars/ or a course syllabus, then rerun it. -->",
        "",
        "Which courses use each chapter of the book.",
        "A ✓ means the course's view lists the chapter",
        "or its syllabus links to it.",
        "*view* means only the course's view lists it,",
        "and *syllabus* means only the syllabus links to it.",
        "DSCI 310 uses the whole book, apart from the Archive.",
        "",
        "## Every chapter",
        "",
        "The full book's chapters, in its order, with the courses that use each one.",
        "",
        "| Part | Chapter | " + " | ".join(f"DSCI {c}" for c in COURSES) + " |",
        "|---|---|" + "---|" * len(COURSES),
    ]
    for page in rows:
        title = pages[page]["title"].replace("|", "\\|")
        cells = " | ".join(mark(c, page) for c in COURSES)
        lines.append(f"| {part.get(page) or ''} | [{title}]({page}) | {cells} |")
    MAP.write_text("\n".join(lines) + "\n")

    print(f"Wrote {MAP.relative_to(ROOT)}: {len(rows)} chapters.")
    count = lambda pages_of: len(pages_of & set(chapters))
    print("Chapters per course view: " + ", ".join(f"{c} {count(view[c])}" for c in COURSES if c in view)
          + ". Per syllabus: " + (", ".join(f"{c} {count(syllabus[c])}" for c in syllabus) or "none") + ".")
    if notes:
        print(f"\nNotes ({len(notes)}):")
        for note in notes:
            print(f"  {note}")
    if errors:
        print(f"\nTo fix ({len(errors)}):")
        for error in errors:
            print(f"  {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
