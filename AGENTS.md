# AGENTS.md

This repository is one textbook, built with Quarto as a website from `book/`,
shared by four UBC courses:
DSCI 521, 522 and 524 in the Master of Data Science,
and DSCI 310, an undergraduate course that uses the whole book.
`make help` lists the commands.

## Course views and the chapter map

Each course reads the book through its **view**:
a navbar entry and a sidebar file in `book/_sidebars/`.
The 522 and 524 syllabi, in their own repositories, also link chapters by URL.
A page that two sidebars list shows only the first one `book/_quarto.yml` loads.
They load in the order 521, 524, 522, then the full book,
which is the default for every page no course lists.
So the pages 522 and 524 share show 524's sidebar.

The **chapter map**, `book/courses.qmd`, is the checkmark table that shows:
which courses use each chapter.
`make chapters` regenerates it and checks every view and syllabus against the chapters.

Run `make chapters` after any change that adds, removes, renames, splits or moves a chapter,
changes a chapter's `output-file` or `aliases`, or edits a sidebar,
and include the regenerated `book/courses.qmd` in the same commit.
The change is done when `make chapters` exits 0
and you have mentioned every line under *Notes* that your change caused.

What each report needs:

- **A sidebar entry or syllabus link with no chapter behind it:**
  point the entry at the chapter's new file, or add the old URL to the chapter's `aliases`.
- **A chapter missing from `_sidebars/full.yml`:**
  add it there, and to each course view that should list it.
- **A syllabus link to a chapter that its course's view leaves out:**
  add the chapter to the view, or draft the syllabus change.
  The syllabus repositories are his to edit.
- **A syllabus checkout behind its upstream:**
  ask to pull it, since it may hold his uncommitted work.
