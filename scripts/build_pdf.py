"""Build the plain black-and-white submission PDF for TaskPulse.

Design rules for the document:
  * body text, headings, tables and rules are pure black on white;
  * no coloured panels, callouts or backgrounds anywhere in the text;
  * charts keep their original colour, because colour is data there;
  * terminal screenshots are converted to high-contrast greyscale so the
    document prints cleanly on any printer.

Run from the project root:  python scripts/build_pdf.py

Build dependencies (not needed to run the application):
    python -m pip install reportlab pypdfium2
"""

from __future__ import annotations

import tempfile
import re
from pathlib import Path

import matplotlib
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image as RLImage,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "TaskPulse_Submission_Report.pdf"
ASSETS = Path(tempfile.mkdtemp(prefix="taskpulse-pdf-"))
REPORTS = ROOT / "reports"
SHOTS = ROOT / "docs" / "screenshots"

BLACK = colors.black
PAGE_W, PAGE_H = A4
MARGIN_X = 20 * mm
FRAME_W = PAGE_W - 2 * MARGIN_X

# --------------------------------------------------------------------------
# fonts
# --------------------------------------------------------------------------

FONT_DIR = Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf"


def register_fonts() -> None:
    pairs = {
        "DejaVuSans": "DejaVuSans.ttf",
        "DejaVuSans-Bold": "DejaVuSans-Bold.ttf",
        "DejaVuSans-Oblique": "DejaVuSans-Oblique.ttf",
        "DejaVuSans-BoldOblique": "DejaVuSans-BoldOblique.ttf",
        "DejaVuSansMono": "DejaVuSansMono.ttf",
        "DejaVuSansMono-Bold": "DejaVuSansMono-Bold.ttf",
    }
    for name, filename in pairs.items():
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / filename)))
    pdfmetrics.registerFontFamily(
        "DejaVuSans",
        normal="DejaVuSans",
        bold="DejaVuSans-Bold",
        italic="DejaVuSans-Oblique",
        boldItalic="DejaVuSans-BoldOblique",
    )
    pdfmetrics.registerFontFamily(
        "DejaVuSansMono",
        normal="DejaVuSansMono",
        bold="DejaVuSansMono-Bold",
        italic="DejaVuSansMono",
        boldItalic="DejaVuSansMono-Bold",
    )


register_fonts()

# --------------------------------------------------------------------------
# paragraph styles
# --------------------------------------------------------------------------

BODY = ParagraphStyle(
    "Body",
    fontName="DejaVuSans",
    fontSize=9.6,
    leading=13.6,
    alignment=TA_JUSTIFY,
    spaceAfter=5.5,
)
BODY_LEFT = ParagraphStyle("BodyLeft", parent=BODY, alignment=TA_LEFT)
BULLET = ParagraphStyle(
    "Bullet",
    parent=BODY,
    leftIndent=12,
    bulletIndent=2,
    spaceAfter=2.5,
)
NUMBERED = ParagraphStyle("Numbered", parent=BULLET, leftIndent=16, bulletIndent=2)
H1 = ParagraphStyle(
    "H1",
    fontName="DejaVuSans-Bold",
    fontSize=14.5,
    leading=18,
    spaceBefore=6,
    spaceAfter=8,
    keepWithNext=1,
)
H2 = ParagraphStyle(
    "H2",
    fontName="DejaVuSans-Bold",
    fontSize=10.6,
    leading=14,
    spaceBefore=10,
    spaceAfter=4,
    keepWithNext=1,
)
H2_FLOW = ParagraphStyle("H2", parent=H2, keepWithNext=0)
CAPTION = ParagraphStyle(
    "Caption",
    fontName="DejaVuSans-Oblique",
    fontSize=8,
    leading=11,
    alignment=TA_CENTER,
    spaceBefore=3,
    spaceAfter=10,
)
CAPTION_LEFT = ParagraphStyle("CaptionLeft", parent=CAPTION, alignment=TA_LEFT)
COVER_TITLE = ParagraphStyle(
    "CoverTitle",
    fontName="DejaVuSans-Bold",
    fontSize=40,
    leading=46,
    alignment=TA_CENTER,
)
COVER_SUB = ParagraphStyle(
    "CoverSub",
    fontName="DejaVuSans",
    fontSize=15,
    leading=20,
    alignment=TA_CENTER,
)
COVER_META = ParagraphStyle(
    "CoverMeta",
    fontName="DejaVuSans",
    fontSize=10,
    leading=15,
    alignment=TA_CENTER,
)
TOC_HEADING = ParagraphStyle(
    "TOCHeading",
    fontName="DejaVuSans-Bold",
    fontSize=14.5,
    leading=18,
    spaceAfter=10,
)
TABLE_HEAD = ParagraphStyle(
    "TableHead", fontName="DejaVuSans-Bold", fontSize=8.1, leading=10.2
)
TABLE_CELL = ParagraphStyle("TableCell", fontName="DejaVuSans", fontSize=8.1, leading=10.2)
TABLE_CELL_SMALL = ParagraphStyle(
    "TableCellSmall", fontName="DejaVuSans", fontSize=7.6, leading=9.6
)


def mono_size(size: float) -> ParagraphStyle:
    return ParagraphStyle(
        "Mono",
        fontName="DejaVuSansMono",
        fontSize=size,
        leading=8.4,
        spaceBefore=3,
        spaceAfter=8,
        leftIndent=2,
    )


CODE_STYLE = mono_size(6.7)
CODE_STYLE_SMALL = mono_size(6.1)
QUOTE = ParagraphStyle(
    "Quote",
    parent=BODY,
    fontName="DejaVuSans-Oblique",
    leftIndent=14,
    rightIndent=14,
    spaceBefore=3,
    spaceAfter=8,
)


# --------------------------------------------------------------------------
# flowable helpers
# --------------------------------------------------------------------------


def p(text: str, style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph(text, style)


def h1(text: str) -> Paragraph:
    return Paragraph(text, H1)


def h2(text: str) -> Paragraph:
    return Paragraph(text, H2)


def bullets(items: list[str]) -> list[Paragraph]:
    return [Paragraph(item, BULLET, bulletText="\u2022") for item in items]


def numbered(items: list[str]) -> list[Paragraph]:
    return [
        Paragraph(item, NUMBERED, bulletText=f"{index}.")
        for index, item in enumerate(items, start=1)
    ]


def mono(text: str, style: ParagraphStyle = CODE_STYLE) -> Preformatted:
    return Preformatted(text.strip("\n"), style)


def table(
    rows: list[list[str]],
    widths: list[float],
    *,
    aligns: str | list[str] = "LEFT",
    size: str = "normal",
    total_row: bool = False,
) -> Table:
    cell_style = TABLE_CELL if size == "normal" else TABLE_CELL_SMALL
    if isinstance(aligns, str):
        aligns = [aligns] * len(widths)
    mapping = {"LEFT": TA_LEFT, "RIGHT": TA_RIGHT, "CENTER": TA_CENTER}

    data: list[list[Paragraph]] = []
    for r, row in enumerate(rows):
        rendered = []
        for c, value in enumerate(row):
            style = TABLE_HEAD if r == 0 else cell_style
            rendered.append(
                Paragraph(
                    str(value),
                    ParagraphStyle(
                        f"cell-{r}-{c}",
                        parent=style,
                        alignment=mapping[aligns[c]],
                    ),
                )
            )
        data.append(rendered)

    flow = Table(
        data,
        colWidths=[width * mm for width in widths],
        repeatRows=1,
        hAlign="LEFT",
    )
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, BLACK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, BLACK),
    ]
    if total_row:
        style.append(("LINEABOVE", (0, -1), (-1, -1), 0.7, BLACK))
    flow.setStyle(TableStyle(style))
    return flow


def _flatten(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.split()[-1])
        return background
    return image.convert("RGB")


def prepared_chart(name: str) -> str:
    target = ASSETS / f"chart-{Path(name).stem}.png"
    image = _flatten(Image.open(REPORTS / name))
    image.save(target, "PNG")
    return str(target)


def prepared_shot(name: str) -> str:
    target = ASSETS / f"shot-{Path(name).stem}.png"
    image = ImageOps.autocontrast(
        ImageOps.invert(ImageOps.grayscale(Image.open(SHOTS / name).convert("RGB"))),
        cutoff=1,
    )
    if image.width > 1600:
        height = round(image.height * 1600 / image.width)
        image = image.resize((1600, height), Image.LANCZOS)
    image.save(target, "PNG")
    return str(target)


def figure(path: str, caption: str, width: float = 152) -> KeepTogether:
    image = Image.open(path)
    draw_width = width * mm
    draw_height = draw_width * image.height / image.width
    max_height = 190 * mm
    if draw_height > max_height:
        draw_height = max_height
        draw_width = draw_height * image.width / image.height
    flow = RLImage(path, width=draw_width, height=draw_height)
    flow.hAlign = "CENTER"
    return KeepTogether([flow, Paragraph(caption, CAPTION)])


# --------------------------------------------------------------------------
# page decoration
# --------------------------------------------------------------------------


class NumberedCanvas(pdfcanvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber != 1:  # the cover carries no folio
                self.setFont("DejaVuSans", 7.8)
                self.drawRightString(
                    PAGE_W - MARGIN_X, 12 * mm, f"Page {self._pageNumber} of {total}"
                )
            super().showPage()
        super().save()


def decorate(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(BLACK)
    canvas.setLineWidth(0.4)
    canvas.line(MARGIN_X, PAGE_H - 15 * mm, PAGE_W - MARGIN_X, PAGE_H - 15 * mm)
    canvas.setFont("DejaVuSans", 7.6)
    canvas.drawString(
        MARGIN_X, PAGE_H - 12.2 * mm, "TaskPulse \u2014 Task and Productivity Insights System"
    )
    canvas.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 12.2 * mm, "Python Capstone Project")
    canvas.line(MARGIN_X, 16 * mm, PAGE_W - MARGIN_X, 16 * mm)
    canvas.drawString(MARGIN_X, 12 * mm, "Utkarsh Verma")
    canvas.restoreState()


class SubmissionDoc(BaseDocTemplate):
    def __init__(self, filename: str, **kwargs):
        super().__init__(filename, **kwargs)
        self._toc_counter = 0
        body_frame = Frame(
            MARGIN_X,
            20 * mm,
            FRAME_W,
            PAGE_H - 20 * mm - 20 * mm,
            id="body",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        cover_frame = Frame(0, 0, PAGE_W, PAGE_H, id="cover")
        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame]),
                PageTemplate(id="Body", frames=[body_frame], onPage=decorate),
            ]
        )

    def afterFlowable(self, flowable) -> None:
        if not isinstance(flowable, Paragraph):
            return
        name = flowable.style.name
        if name not in ("H1", "H2"):
            return
        level = 0 if name == "H1" else 1
        text = flowable.getPlainText()
        # Keys must be stable between layout passes, otherwise the table of
        # contents never reports itself as satisfied and multiBuild loops.
        key = "toc-" + re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=False)
        self.notify("TOCEntry", (level, text, self.page, key))


# --------------------------------------------------------------------------
# cover and contents
# --------------------------------------------------------------------------


def cover() -> list:
    return [
        Spacer(1, 62 * mm),
        p("TASKPULSE", COVER_TITLE),
        Spacer(1, 5 * mm),
        p("Task and Productivity Insights System", COVER_SUB),
        Spacer(1, 9 * mm),
        HRFlowable(width=95 * mm, thickness=0.6, color=BLACK, hAlign="CENTER"),
        Spacer(1, 9 * mm),
        p("A Python Capstone Project", COVER_META),
        Spacer(1, 2.5 * mm),
        p("Task management  \u00b7  JSON and CSV storage", COVER_META),
        p("Pandas analytics  \u00b7  Matplotlib reporting", COVER_META),
        Spacer(1, 34 * mm),
        p("Submitted by", ParagraphStyle("small", parent=COVER_META, fontSize=9)),
        Spacer(1, 1.5 * mm),
        p("Utkarsh Verma", ParagraphStyle("name", parent=COVER_META, fontSize=13, fontName="DejaVuSans-Bold")),
        Spacer(1, 16 * mm),
        p("Repository: github.com/uv-latent/taskpulse", COVER_META),
        Spacer(1, 2 * mm),
        p("December 2026", COVER_META),
        NextPageTemplate("Body"),
        PageBreak(),
    ]


def contents() -> list:
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(
            name="TOCLevel0",
            fontName="DejaVuSans-Bold",
            fontSize=8.9,
            leading=11.2,
            spaceBefore=2.5,
        ),
        ParagraphStyle(
            name="TOCLevel1",
            fontName="DejaVuSans",
            fontSize=8.2,
            leading=10.2,
            leftIndent=13,
        ),
    ]
    toc.tableStyle = TableStyle(
        [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 0.35),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0.35),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]
    )
    toc.dotsMinLevel = 0
    return [
        p("Contents", TOC_HEADING),
        HRFlowable(width="100%", thickness=0.4, color=BLACK, spaceAfter=10),
        toc,
        PageBreak(),
    ]


# --------------------------------------------------------------------------
# chapters
# --------------------------------------------------------------------------


def chapter_abstract() -> list:
    return [
        h1("1. Abstract"),
        p(
            "TaskPulse is a single Python application that manages personal and study "
            "tasks, stores them safely in JSON with a CSV export, and turns the stored "
            "records into a quantitative productivity analysis. A menu-driven console "
            "provides create, read, update, delete, search and completion workflows. A "
            "pandas layer computes completion rate, punctuality, overdue load, effort "
            "accuracy, weekly momentum, streaks and a weighted productivity score. "
            "Matplotlib produces five labelled charts, and a Markdown report summarises "
            "the findings in writing."
        ),
        p(
            "On the bundled 50-task demonstration dataset, TaskPulse reports a "
            "productivity score of <b>71.8/100</b>, a completion rate of <b>78%</b>, "
            "<b>64%</b> on-time completion, five overdue tasks and a two-day completion "
            "streak. The project is verified by <b>189 automated tests</b>, all passing, "
            "including corrupt-file recovery and boundary-input checks."
        ),
        Spacer(1, 2 * mm),
    ]


def chapter_intro() -> list:
    story = [
        h1("2. Introduction"),
        h2("2.1 Motivation"),
        p(
            "Task lists usually record <i>what</i> to do but not <i>how the work is "
            "going</i>. A student can finish a week feeling busy while deadlines slip and "
            "estimates stay unrealistic. The gap is analysis: the same records can reveal "
            "whether work is completed on time, which category is reliable, and whether "
            "effort estimates are honest."
        ),
        p(
            "TaskPulse closes that gap with one small system that stores tasks reliably "
            "and then reports on the way they are actually completed. The application is "
            "deliberately a single program with one shared data store, so the management, "
            "analysis and reporting features describe the same records."
        ),
        h2("2.2 Objectives"),
        *numbered(
            [
                "Capture tasks with enough structure to support real prioritisation.",
                "Persist data safely and legibly without a database server.",
                "Provide reliable CRUD and search operations from a console menu.",
                "Turn stored records into quantitative productivity metrics and insights.",
                "Produce labelled charts and a written report from the same data.",
                "Fail gracefully on bad input, missing files and corrupted storage.",
            ]
        ),
        h2("2.3 Scope"),
        p(
            "<b>In scope:</b> single-user local task management; JSON as the canonical "
            "store; a CSV snapshot for spreadsheets; pandas analytics; Matplotlib charts; "
            "a generated Markdown report; input validation and storage recovery."
        ),
        p(
            "<b>Out of scope:</b> multi-user accounts and cloud sync; a graphical or web "
            "front end; calendar and email integrations; recurring tasks and sub-tasks. "
            "These are listed as future work in Section 8."
        ),
        PageBreak(),
    ]
    return story


def chapter_design() -> list:
    story = [
        h1("3. System Design"),
        h2("3.1 Architecture"),
        p(
            "The application is a one-way dependency chain. The command-line layer knows "
            "about the manager, the manager knows about storage and models, and storage "
            "knows only about models. Analytics depends only on models, so it can be "
            "tested without touching a file."
        ),
        mono(
            """
                    +----------------------+
                    |       main.py        |
                    |  CLI / --report mode |
                    +----------+-----------+
                               |
         +---------------------+---------------------+
         v                     v                     v
  +-------------+      +--------------+      +--------------+
  |  src/cli    |      | src/report   |      |  src/charts  |
  | menu + I/O  |      | text + .md   |      |  Matplotlib  |
  +------+------+      +------+-------+      +------+-------+
         |                    |                     |
         +----------+---------+---------------------+
                    v
           +----------------+
           | src/analytics  |   pandas DataFrame + metrics
           +--------+-------+
                    v
           +----------------+        +--------------+
           |src/task_manager|------->| src/storage  |
           | CRUD + search  |        | JSON / CSV   |
           +--------+-------+        +------+-------+
                    v                       v
           +----------------+        +--------------+
           |  src/models    |        |  data/*.json |
           |   Task entity  |        |  data/*.csv  |
           +--------+-------+        +--------------+
                    v
           +----------------+
           |src/validation  |   pure validators
           |src/config      |   rules and constants
           +----------------+
"""
        ),
        h2("3.2 Task data model"),
        table(
            [
                ["Field", "Type", "Validation rule", "Why it exists"],
                ["id", "string", "TSK-0001 pattern, auto-assigned", "Stable reference for update and delete"],
                ["title", "string", "3-100 characters, unique among active tasks", "Human-readable identifier"],
                ["description", "string", "Optional, at most 500 characters", "Context and acceptance notes"],
                ["category", "enum", "One of six categories", "Grouping and category analytics"],
                ["priority", "enum", "High, Medium or Low", "Base urgency weight"],
                ["status", "enum", "Pending, In Progress, Completed", "Workflow state and completion analytics"],
                ["due_date", "date", "YYYY-MM-DD, real date, year 2000-2100", "Overdue and punctuality calculations"],
                ["created_at", "timestamp", "Set automatically on creation", "Turnaround time and audit trail"],
                ["completed_at", "timestamp", "Set on completion, cleared on reopen", "Delay and streak calculations"],
                ["estimated_hours", "float", "0.25 to 24 hours", "Planned effort"],
                ["actual_hours", "float", "0 to 24 hours, recorded on completion", "Effort accuracy analysis"],
                ["tags", "list", "At most 5 tags, each at most 20 characters", "Flexible cross-category grouping"],
            ],
            [26, 17, 67, 56],
            size="small",
        ),
        Spacer(1, 2 * mm),
        p(
            "Two values are derived rather than stored. <b>Overdue</b> is true when a task "
            "is not completed and its due date is before today. The <b>dynamic priority "
            "score</b> adds urgency boosts to the chosen priority. Deriving both keeps the "
            "file honest when the clock moves."
        ),
        h2("3.3 Categories"),
        table(
            [
                ["Category", "Intended content", "Example task"],
                ["Study", "Courses, assignments, revision, exams", "Revise linear algebra notes"],
                ["Work", "Job, internship, freelance delivery", "Fix login page validation bug"],
                ["Personal", "Home, family, travel, administration", "Renew library books"],
                ["Health", "Fitness, medical, sleep, nutrition", "Book dentist appointment"],
                ["Finance", "Bills, budget, paperwork", "Pay electricity bill"],
                ["Errands", "Short physical or logistics tasks", "Collect parcel from courier"],
            ],
            [24, 86, 56],
        ),
        Spacer(1, 2 * mm),
        *bullets(
            [
                "Six categories keep both the menu and the chart readable.",
                "The list is a single tuple in <font face='DejaVuSansMono' size='8.4'>config.CATEGORIES</font>, "
                "so validation, menus and analytics stay in step.",
                "Categories are single-valued so every task contributes to exactly one bar; "
                "tags provide the many-to-many dimension.",
            ]
        ),
        h2("3.4 Priority rules"),
        p(
            "Each task starts from a base weight and receives up to two urgency boosts. "
            "Completed tasks receive no boost because they no longer compete for attention."
        ),
        table(
            [
                ["Priority", "Base score", "Intent"],
                ["High", "3", "Must happen; there are consequences if it is late"],
                ["Medium", "2", "Should happen in the current cycle"],
                ["Low", "1", "Nice to have or fill-in work"],
            ],
            [30, 25, 110],
            aligns=["LEFT", "CENTER", "LEFT"],
        ),
        Spacer(1, 2 * mm),
        table(
            [
                ["Condition", "Boost", "Rationale"],
                ["Open task past its due date", "+2", "Overdue work must surface above new work"],
                ["Open task due today or within two days", "+1", "Imminent deadlines need attention"],
                ["Completed task", "+0", "No longer competes for attention"],
            ],
            [65, 20, 80],
            aligns=["LEFT", "CENTER", "LEFT"],
        ),
        Spacer(1, 2 * mm),
        mono(
            "score = base_priority\n"
            "      + (2 if overdue)\n"
            "      + (1 if 0 <= days_until_due <= 2 and not overdue)"
        ),
        p(
            "Worked example for today = 15 June 2026. Equal scores are ordered by earliest "
            "due date and then by title, which makes every listing deterministic and easy "
            "to test."
        ),
        table(
            [
                ["Task", "Priority", "Due date", "State", "Score"],
                ["Finish tax filing", "High", "2026-06-12", "Overdue by 3 days", "3 + 2 = 5"],
                ["Submit assignment", "Medium", "2026-06-15", "Due today", "2 + 1 = 3"],
                ["Prepare demo", "High", "2026-06-20", "Due in 5 days", "3"],
                ["Read chapter", "Low", "2026-06-17", "Due in 2 days", "1 + 1 = 2"],
                ["Organise desk", "Low", "2026-06-30", "Due in 15 days", "1"],
            ],
            [52, 24, 30, 40, 24],
            aligns=["LEFT", "LEFT", "CENTER", "LEFT", "CENTER"],
        ),
        h2("3.5 Storage design"),
        p(
            "JSON is the canonical store; CSV is an export, not a second source of truth. "
            "This avoids conflicting copies while still producing a spreadsheet-friendly "
            "file. JSON handles nested tags, timestamps and native Python types, and it "
            "stays readable and diffable without a database server."
        ),
        mono(
            """{
  "meta": {
    "version": 1,
    "application": "TaskPulse",
    "last_saved": "2026-12-03 10:44:27",
    "task_count": 50,
    "next_id": "TSK-0051"
  },
  "tasks": [
    {
      "id": "TSK-0001",
      "title": "Revise linear algebra notes",
      "description": "",
      "category": "Study",
      "priority": "High",
      "status": "Completed",
      "due_date": "2026-10-19",
      "created_at": "2026-10-12 09:00:00",
      "completed_at": "2026-10-19 18:30:00",
      "estimated_hours": 2.0,
      "actual_hours": 2.5,
      "tags": ["math", "exam"]
    }
  ]
}"""
        ),
        p("Every save follows the same sequence:"),
        *numbered(
            [
                "Serialise the full task list to a temporary file in the same folder.",
                "Flush and call <font face='DejaVuSansMono' size='8.4'>os.fsync</font> so the bytes reach the disk.",
                "Replace the live file with <font face='DejaVuSansMono' size='8.4'>os.replace</font>, which is atomic on Windows and POSIX.",
                "Copy the previous version into the backup folder and keep the newest five.",
                "Refresh the CSV snapshot.",
            ]
        ),
        Spacer(1, 1 * mm),
        table(
            [
                ["Failure", "Behaviour"],
                ["Missing tasks.json", "Start with an empty list; the interactive menu offers the demo dataset"],
                ["Empty or whitespace file", "Treat as an empty list and log a warning"],
                ["Truncated or invalid JSON", "Quarantine the file as tasks.corrupt-<timestamp>.json and restore the newest usable backup"],
                ["Corrupt backup", "Try older backups, then continue with an empty list"],
                ["One malformed task record", "Skip that record, keep the rest and log the reason"],
                ["Disk write error", "Raise StorageError; the original file is untouched"],
            ],
            [42, 128],
            size="small",
        ),
        h2("3.6 User flow"),
        mono(
            """Start
  |
  +-- data file missing? -- yes --> seed the 50-task demo dataset
  |
  v
Banner + task counts
  |
  v
Menu --+-- 1 Add --------> validate each field -> duplicate check -> save
       +-- 2 Search -----> build filters -> sort -> render table
       +-- 3 Update -----> load task -> validate new value -> save
       +-- 4 Complete ---> validate hours -> stamp completed_at -> save
       +-- 5 Reopen -----> clear completed_at -> save
       +-- 6 Delete -----> confirm -> remove -> save
       +-- 7 Dashboard --> pandas analysis -> KPIs + score + insights
       +-- 8 Charts -----> 5 PNG charts + Markdown report
       +-- 9 Export -----> CSV snapshot
       +-- S / R --------> seed demo data / reset all data
       +-- 0 Exit"""
        ),
        PageBreak(),
    ]
    return story


def chapter_implementation() -> list:
    return [
        h1("4. Implementation"),
        h2("4.1 Module responsibilities"),
        table(
            [
                ["Module", "Responsibility"],
                ["config.py", "Categories, priorities, limits, file paths and scoring constants"],
                ["exceptions.py", "TaskPulseError base class plus validation, not-found, duplicate and storage errors"],
                ["validation.py", "Pure functions that return cleaned values or raise ValidationError"],
                ["models.py", "Task dataclass, derived state, dynamic priority score, strict JSON conversion"],
                ["storage.py", "Atomic JSON writes, five-backup rotation, corruption recovery, CSV export"],
                ["task_manager.py", "Add, update, complete, reopen, delete, search and save orchestration"],
                ["analytics.py", "pandas DataFrame, metrics, weekly and category summaries, score, insights"],
                ["charts.py", "Five Matplotlib figures written as PNG files"],
                ["report.py", "Console dashboard and the generated Markdown report"],
                ["ui.py", "Fixed-width tables, text wrapping and optional colour"],
                ["cli.py", "Menu loop, guided prompts, confirmations and error messages"],
                ["demo_data.py", "Deterministic 50-task dataset relative to the current date"],
            ],
            [30, 140],
        ),
        h2("4.2 Task operations"),
        table(
            [
                ["Operation", "Behaviour"],
                ["Add", "Guided form with defaults; validates every field, rejects duplicate active titles, assigns the next id and saves immediately"],
                ["View and search", "Case-insensitive keyword over id, title, description, category, status and tags, plus category, status, priority, tag and overdue filters; five sort orders"],
                ["Update", "Shows the task, lets the user pick one field and validates the replacement before saving"],
                ["Complete", "Records actual hours, stamps completed_at and reports whether the task was early, on time or late"],
                ["Reopen", "Clears completed_at and returns the task to Pending"],
                ["Delete", "Requires an explicit confirmation after showing the full record"],
            ],
            [30, 140],
        ),
        h2("4.3 Validation and error messages"),
        p(
            "Validation lives in pure functions and returns cleaned values. Titles are "
            "trimmed and length-checked; categories and priorities are matched "
            "case-insensitively and normalised; dates must be real calendar dates in "
            "YYYY-MM-DD form; hours must be finite and inside their range; tags are "
            "lower-cased, de-duplicated and limited. The menu loop catches every domain "
            "error, prints a specific message and re-prompts, so an invalid answer never "
            "ends the session and never reaches the file."
        ),
        mono(
            """[X] Title must be at least 3 characters.
[X] Invalid date '31-12-2026'. Use YYYY-MM-DD (for example 2026-06-15).
[X] Estimated hours must be between 0.25 and 24 (received 30).
[X] An active task titled 'capstone DEMO task' already exists.
[X] No task found with id 'TSK-9999'."""
        ),
        h2("4.4 Analytics and productivity score"),
        p(
            "The analyser converts the task list into a tidy pandas DataFrame with derived "
            "columns for overdue state, delay in days, turnaround, weekday and week "
            "start. It then exposes the metrics used by the dashboard, the charts and the "
            "report."
        ),
        *bullets(
            [
                "Completion rate, open and overdue counts, and the overdue list.",
                "On-time rate, average delay and average turnaround for completed tasks.",
                "Estimated and actual effort, plus variance for completed tasks only.",
                "Weekly completions and creations over an eight-week window.",
                "Current and best completion streaks, and the busiest weekday.",
                "Category and priority summaries with completion and punctuality rates.",
            ]
        ),
        p(
            "The productivity score is intentionally transparent, so the user can see "
            "which component is holding the number back:"
        ),
        mono(
            "score = 100 x (0.50 x completion + 0.30 x punctuality + 0.20 x consistency)"
        ),
        table(
            [
                ["Component", "Definition", "Weight"],
                ["Completion", "Completed tasks divided by tasks due in the last 28 days", "50%"],
                ["Punctuality", "Completed tasks finished on or before the due date", "30%"],
                ["Consistency", "Distinct completion days relative to the window", "20%"],
            ],
            [35, 115, 20],
            aligns=["LEFT", "LEFT", "CENTER"],
        ),
        Spacer(1, 2 * mm),
        p(
            "Rules that turn numbers into sentences are applied afterwards. They cover "
            "overdue age, the most productive weekday, the most reliable category, "
            "estimation bias, week-over-week momentum, streaks and the near-term due load. "
            "Every sentence is computed from the data; none is written for the demo."
        ),
        h2("4.5 Charts"),
        table(
            [
                ["Chart", "File", "What it shows"],
                ["Completion trend", "01_completion_trend.png", "Weekly completions with a two-week moving average"],
                ["Category breakdown", "02_category_breakdown.png", "Planned versus completed tasks and completion rate per category"],
                ["Priority status mix", "03_priority_status.png", "Completed, in-progress and pending tasks stacked by priority"],
                ["Effort accuracy", "04_estimate_vs_actual.png", "Estimated versus actual hours per category"],
                ["Dashboard", "05_dashboard.png", "All four analyses combined in one 2x2 figure"],
            ],
            [34, 52, 84],
            size="small",
        ),
        Spacer(1, 2 * mm),
        p(
            "All figures use the non-interactive Agg backend, so they render identically in "
            "a terminal, on a server and in continuous integration. Each chart carries a "
            "title, axis labels, a legend where relevant and value annotations."
        ),
        h2("4.6 Reporting"),
        p(
            "The same analyser drives two outputs. The console dashboard prints the KPI "
            "block, the weighted score with its components, the generated insights, and "
            "category and weekly tables. The Markdown report repeats those results in "
            "document form, embeds the five charts and adds method notes, so the written "
            "report can never drift from the stored data."
        ),
        PageBreak(),
    ]


def chapter_results() -> list:
    return [
        h1("5. Results"),
        h2("5.1 Dataset"),
        p(
            "The demonstration dataset contains 50 tasks across six categories and three "
            "priorities, spread over roughly eight weeks. It is generated deterministically "
            "relative to the current date, so the dashboard and charts are meaningful "
            "whenever the project is opened. Of the 50 tasks, 39 are completed (some early, "
            "some late), 9 are pending and 2 are in progress."
        ),
        h2("5.2 Key metrics"),
        table(
            [
                ["Metric", "Value"],
                ["Total tasks", "50"],
                ["Completed", "39 (78%)"],
                ["Open tasks", "11 (9 pending, 2 in progress)"],
                ["Overdue", "5"],
                ["On-time completion rate", "64%"],
                ["Average completion delay", "+0.6 days"],
                ["Average turnaround", "8.2 days"],
                ["Estimated effort", "70.5 h"],
                ["Actual effort (completed tasks)", "58.8 h"],
                ["Estimation variance", "+3.8 h total (+0.1 h per completed task)"],
                ["Busiest weekday", "Monday (9 completions)"],
                ["Completion streak", "2 days (best 4 days)"],
            ],
            [70, 100],
        ),
        h2("5.3 Productivity score"),
        table(
            [
                ["Component", "Value", "Weight", "Contribution"],
                ["Completion", "81%", "50%", "40.5"],
                ["Punctuality", "67%", "30%", "20.1"],
                ["Consistency", "57%", "20%", "11.4"],
                ["Weighted score", "71.8", "100%", "71.8"],
            ],
            [55, 35, 35, 45],
            aligns=["LEFT", "CENTER", "CENTER", "CENTER"],
            total_row=True,
        ),
        Spacer(1, 2 * mm),
        p(
            "Components are displayed rounded to whole percentages; the final score is "
            "computed from unrounded values, which is why the printed contributions sum to "
            "72.0 while the score is 71.8. Completion carries the most weight and is also "
            "the strongest component. Punctuality is the weakest part of the workflow: "
            "roughly one completed task in three finished after its due date."
        ),
        h2("5.4 Category analysis"),
        table(
            [
                ["Category", "Total", "Done", "Open", "Overdue", "Rate", "On time", "Est h", "Act h"],
                ["Study", "14", "12", "2", "0", "86%", "67%", "23.5", "22.5"],
                ["Work", "13", "10", "3", "1", "77%", "70%", "26.0", "18.5"],
                ["Personal", "6", "5", "1", "1", "83%", "80%", "5.0", "4.5"],
                ["Health", "7", "6", "1", "1", "86%", "50%", "9.2", "8.8"],
                ["Finance", "4", "3", "1", "1", "75%", "67%", "2.8", "1.5"],
                ["Errands", "6", "3", "3", "1", "50%", "33%", "4.0", "3.0"],
            ],
            [26, 14, 14, 14, 18, 15, 18, 16, 16],
            aligns=["LEFT"] + ["CENTER"] * 8,
            size="small",
        ),
        Spacer(1, 2 * mm),
        p(
            "Errands is the weakest category at 50% completion, while Study and Health both "
            "reach 86%. Work accounts for the largest planned effort (26.0 h) but only "
            "18.5 h of recorded actual effort, because three work tasks remain open. Study "
            "is the most reliable large category: 12 of 14 tasks completed and no overdue "
            "items."
        ),
        h2("5.5 Priority analysis"),
        table(
            [
                ["Priority", "Total", "Done", "Pending", "In progress", "Overdue", "Rate"],
                ["High", "18", "14", "2", "2", "1", "78%"],
                ["Medium", "19", "14", "5", "0", "2", "74%"],
                ["Low", "13", "11", "2", "0", "2", "85%"],
            ],
            [30, 20, 20, 24, 30, 24, 22],
            aligns=["LEFT"] + ["CENTER"] * 6,
        ),
        Spacer(1, 2 * mm),
        p(
            "Low-priority tasks show the highest completion rate, which is typical: they "
            "are small and easy to clear. High-priority work still carries two in-progress "
            "tasks and one overdue item, which is exactly the workload the priority score "
            "is designed to surface at the top of the list."
        ),
        h2("5.6 Weekly trend"),
        table(
            [
                ["Week starting", "Completed", "Created", "Net"],
                ["12 Oct", "0", "5", "-5"],
                ["19 Oct", "7", "8", "-1"],
                ["26 Oct", "7", "7", "0"],
                ["02 Nov", "6", "6", "0"],
                ["09 Nov", "5", "6", "-1"],
                ["16 Nov", "7", "8", "-1"],
                ["23 Nov", "4", "4", "0"],
                ["30 Nov", "3", "5", "-2"],
            ],
            [45, 38, 38, 38],
            aligns=["LEFT", "CENTER", "CENTER", "CENTER"],
        ),
        Spacer(1, 2 * mm),
        p(
            "Completion momentum is down 43% week over week (4 tasks against 7 in the "
            "comparison week). The moving average in the trend chart makes the slowdown "
            "visible before it turns into a missed-deadline problem."
        ),
        Spacer(1, 4 * mm),
        h2("5.7 Visual analysis"),
        figure(prepared_chart("01_completion_trend.png"), "Figure 1 - Weekly completion trend with a two-week moving average."),
        figure(prepared_chart("02_category_breakdown.png"), "Figure 2 - Task volume and completion rate by category."),
        figure(prepared_chart("03_priority_status.png"), "Figure 3 - Status mix by priority."),
        figure(prepared_chart("04_estimate_vs_actual.png"), "Figure 4 - Estimated versus actual effort by category."),
        Spacer(1, 4 * mm),
        figure(prepared_chart("05_dashboard.png"), "Figure 5 - Combined productivity dashboard as generated by the application.", width=165),
        PageBreak(),
        h2("5.8 Generated insights"),
        p("The rule engine produced the following sentences from the bundled dataset:"),
        *bullets(
            [
                "5 tasks are overdue; the oldest is 'Drop documents at office' at 6 days past due.",
                "Monday is the most productive day, with 9 completions in the recorded period.",
                "Study is the most reliable category: 12 of 14 tasks completed (86%).",
                "Estimation accuracy is good: actual hours differ from estimates by only +0.1 h on average.",
                "Completion momentum is down 43% week over week (4 against 7 tasks).",
                "The user is on a 2-day completion streak, with a personal best of 4 days.",
                "4 open tasks are due in the next 7 days.",
            ]
        ),
        Spacer(1, 2 * mm),
        p(
            "These statements change with the data. Running <font face='DejaVuSansMono' size='8.4'>"
            "python main.py --report</font> after editing the task list regenerates every "
            "number, table, insight and chart in this section."
        ),
        h2("5.9 Method notes"),
        *bullets(
            [
                "A task is overdue when it is not completed and its due date is before today.",
                "On time means the task was completed on or before its due date.",
                "The productivity score uses tasks whose due date falls inside the last 28 days; consistency counts distinct days with at least one completion.",
                "Effort variance compares recorded actual hours with estimates for completed tasks only.",
            ]
        ),
        PageBreak(),
    ]


def chapter_testing() -> list:
    return [
        h1("6. Testing and Exception Handling"),
        h2("6.1 Strategy"),
        p(
            "The suite uses the standard-library <font face='DejaVuSansMono' size='8.4'>"
            "unittest</font> framework. Unit tests cover pure validators and model scoring. "
            "Integration tests run the manager and storage against a real temporary JSON "
            "file. Analytical tests check metrics, the score formula and insights on fixed "
            "datasets. Output tests generate charts and verify the PNG signature. Interface "
            "tests drive the menu loop with scripted answers. Failure-injection tests "
            "corrupt files, remove backups and feed malformed records."
        ),
        p(
            "Every test receives a fresh temporary directory and an isolated repository. "
            "The clock is injected as 15 June 2026, so overdue, delay and streak assertions "
            "never depend on the real date. Chart tests use the Agg backend and assert on "
            "file existence and signature rather than pixels."
        ),
        mono("python -m unittest discover -s tests -t . -v"),
        h2("6.2 Automated results"),
        table(
            [
                ["Module", "Tests", "Focus"],
                ["test_validation.py", "46", "Valid, invalid and boundary inputs for every field"],
                ["test_models.py", "26", "Priority scoring, overdue logic, state changes, serialisation"],
                ["test_storage.py", "20", "Atomic saves, backups, CSV export, corrupt-file recovery"],
                ["test_task_manager.py", "46", "CRUD, duplicates, status transitions, search, counts"],
                ["test_analytics.py", "30", "Metrics, score formula, summaries, insights, empty data"],
                ["test_charts.py", "3", "Headless generation, PNG signatures, empty-state charts"],
                ["test_cli.py", "18", "Menu loop, add/complete/delete flows, table formatting"],
                ["Total", "189", "Ran 189 tests in 6.9 s - OK"],
            ],
            [55, 18, 97],
            aligns=["LEFT", "CENTER", "LEFT"],
            total_row=True,
        ),
        p("6.3 Representative test cases", H2_FLOW),
        table(
            [
                ["ID", "Area", "Input or action", "Expected result", "Actual"],
                ["TC-01", "Title (valid)", "  Read notes  ", "Stored as 'Read notes'", "Pass"],
                ["TC-02", "Title (boundary)", "ab (2 characters)", "ValidationError", "Pass"],
                ["TC-03", "Title (boundary)", "100 characters", "Accepted", "Pass"],
                ["TC-05", "Title (above)", "101 characters", "ValidationError", "Pass"],
                ["TC-06", "Title (invalid)", "Text with a tab", "Control characters rejected", "Pass"],
                ["TC-08", "Category", "study", "Normalised to 'Study'", "Pass"],
                ["TC-10", "Date (leap year)", "2024-02-29", "Accepted", "Pass"],
                ["TC-11", "Date (impossible)", "2026-02-30", "ValidationError", "Pass"],
                ["TC-12", "Date (format)", "15/06/2026", "ValidationError with format hint", "Pass"],
                ["TC-14", "Hours (minimum)", "0.25", "Accepted as 0.25", "Pass"],
                ["TC-15", "Hours (below)", "0.24", "ValidationError", "Pass"],
                ["TC-17", "Hours (above)", "24.5", "ValidationError", "Pass"],
                ["TC-19", "Hours (non-finite)", "nan, inf", "ValidationError", "Pass"],
                ["TC-21", "Tags", "Math, math, EXAM", "['math', 'exam']", "Pass"],
                ["TC-22", "Tags (boundary)", "6 tags", "ValidationError", "Pass"],
                ["TC-25", "Priority score", "High, overdue 3 days", "5 (3 + 2)", "Pass"],
                ["TC-26", "Priority score", "Medium, due today", "3 (2 + 1)", "Pass"],
                ["TC-28", "Overdue boundary", "Due today", "Not overdue", "Pass"],
                ["TC-29", "Delay", "Due 10 Jun, done 12 Jun", "+2 days", "Pass"],
                ["TC-32", "Duplicate", "Same title, different case", "DuplicateTaskError", "Pass"],
                ["TC-37", "Update", "Completed to Pending", "completed_at cleared", "Pass"],
                ["TC-38", "Complete twice", "Complete a completed task", "ValidationError", "Pass"],
                ["TC-41", "Delete missing", "TSK-9999", "TaskNotFoundError", "Pass"],
                ["TC-43", "Search", "Tag filter 'math'", "Only tagged tasks", "Pass"],
                ["TC-50", "Empty analytics", "No tasks", "All metrics zero, no exception", "Pass"],
                ["TC-53", "Charts", "Demo dataset", "5 PNGs over 5 KB, valid signature", "Pass"],
                ["TC-55", "CLI menu", "Input Z then 0", "Error message, clean exit code 0", "Pass"],
                ["TC-62", "Backup", "Two saves", "One backup with the previous version", "Pass"],
            ],
            [13, 30, 46, 62, 14],
            aligns=["LEFT", "LEFT", "LEFT", "LEFT", "CENTER"],
            size="small",
        ),
        h2("6.4 Boundary values"),
        table(
            [
                ["Field", "Invalid below", "Valid range", "Invalid above"],
                ["Title length", "2 characters", "3 to 100", "101 characters"],
                ["Description", "-", "0 to 500", "501 characters"],
                ["Estimated hours", "0.24", "0.25 to 24", "24.5"],
                ["Actual hours", "-0.01", "0 to 24", "24.01"],
                ["Tags per task", "-", "0 to 5", "6"],
                ["Tag length", "-", "1 to 20", "21"],
                ["Due date year", "1999", "2000 to 2100", "2101"],
                ["Task id", "TSK-1", "TSK-0001", "TSK-00001"],
            ],
            [40, 35, 45, 40],
            aligns=["LEFT", "CENTER", "CENTER", "CENTER"],
        ),
        h2("6.5 Exception handling"),
        table(
            [
                ["Exception", "Raised when", "User sees", "System behaviour"],
                ["ValidationError", "A field fails its rule", "[X] specific reason", "Prompt repeats; nothing is saved"],
                ["TaskNotFoundError", "The id does not exist", "No task found with id ...", "Returns to the menu"],
                ["DuplicateTaskError", "An active task has the same title", "An active task titled ... exists", "Returns to the menu"],
                ["StorageError", "Save or read fails", "Error: ... at top level", "Original file untouched; exit code 2"],
                ["KeyboardInterrupt / EOFError", "Ctrl+C or closed input", "Session ended. Tasks are saved.", "Exit code 0, no traceback"],
                ["Unexpected exception", "Programming error", "Unexpected error and log hint", "Traceback in logs/app.log; exit code 2"],
            ],
            [34, 46, 44, 46],
            size="small",
        ),
        h2("6.6 Recovery behaviour"),
        table(
            [
                ["Failure injection", "Expected", "Actual"],
                ["Overwrite tasks.json with invalid JSON", "Newest backup restored; corrupt file quarantined", "Pass"],
                ["Corrupt file and no backups", "Empty list; corrupt copy kept; no crash", "Pass"],
                ["JSON root is a string", "Recovery path triggered", "Pass"],
                ["Record missing a required field", "Bad record skipped; valid records kept", "Pass"],
                ["tasks.json is whitespace only", "Treated as empty", "Pass"],
                ["Legacy bare JSON list", "Loaded successfully", "Pass"],
            ],
            [66, 76, 18],
            aligns=["LEFT", "LEFT", "CENTER"],
            size="small",
        ),
        h2("6.7 Manual test records"),
        table(
            [
                ["ID", "Scenario", "Steps", "Observed", "Result"],
                ["MT-01", "First run", "Delete tasks.json, start the app", "Demo data loaded, 50 tasks in the banner", "Pass"],
                ["MT-02", "Add task", "Menu 1, valid values, accept defaults", "Task TSK-0051 added with a detail block", "Pass"],
                ["MT-03", "Filter", "Menu 2, keyword python, category Study", "2 matching rows, 'Showing 2 of 51'", "Pass"],
                ["MT-04", "Invalid input", "Title ab, category 9, date 31-12-2026, hours 30", "Four distinct errors; the form continues", "Pass"],
                ["MT-05", "Complete", "Menu 4, TSK-0012, hours 2.5", "Status Completed; on-time message", "Pass"],
                ["MT-06", "Dashboard", "Menu 7", "KPIs, score 71.8, insights and tables", "Pass"],
                ["MT-07", "Charts", "Menu 8", "5 PNG charts and the Markdown report", "Pass"],
                ["MT-08", "CSV export", "Menu 9", "tasks_export.csv refreshed", "Pass"],
                ["MT-09", "Interrupt", "Ctrl+C at the menu", "Session ended message, no traceback", "Pass"],
            ],
            [12, 30, 48, 62, 14],
            aligns=["LEFT", "LEFT", "LEFT", "LEFT", "CENTER"],
            size="small",
        ),
        h2("6.8 Reproducing the results"),
        p(
            "The committed dataset and every artefact in this report can be regenerated "
            "from a clean checkout. The test run prints one line per module and finishes "
            "with the summary below."
        ),
        mono(
            r"""python -m unittest discover -s tests -t . -v
...
Ran 189 tests in 6.9s
OK

python main.py --seed --yes
Seeded 50 demo tasks into data/tasks.json.

python main.py --report
PRODUCTIVITY OVERVIEW
As of 03 Dec 2026  |  50 tasks tracked
...
report           -> reports\productivity_report.md"""
        ),
        p(
            "The verbose flag names each test as it runs, which makes a failure easy to "
            "locate. The seed command regenerates the 50-task dataset relative to the "
            "current date, and the report command rewrites the five charts, the Markdown "
            "report and the CSV snapshot used in Section 5."
        ),
        PageBreak(),
    ]


def chapter_discussion() -> list:
    return [
        h1("7. Challenges and Resolutions"),
        *numbered(
            [
                "<b>pandas 3.x blocked by Windows Smart App Control.</b> The compiled "
                "extensions in the newest wheels were refused by the machine's "
                "application-control policy. The fix was to pin pandas 2.2.3, which loads "
                "correctly. No application code changed, and the pin is documented in "
                "requirements.txt and the README.",
                "<b>Silent chart bug.</b> The priority chart initially failed with "
                "'cannot convert float NaN to integer'. A pandas Series used for the stack "
                "height was index-aligned against priority names, producing NaN. Replacing "
                "it with a NumPy array made the stack deterministic; the chart tests now "
                "cover the case.",
                "<b>Evidence quality.</b> Redirected console input does not echo typed "
                "characters, so early transcripts were ambiguous. Capturing through a real "
                "Windows pseudo-terminal produced authentic sessions, which were then "
                "rendered to images from the captured text.",
                "<b>Date-dependent tests.</b> Injecting <font face='DejaVuSansMono' "
                "size='8.4'>today</font> and <font face='DejaVuSansMono' size='8.4'>now</font> "
                "into the manager and analyser removed real-clock flakiness and made "
                "boundary cases exact.",
            ]
        ),
        h1("8. Limitations and Future Work"),
        h2("8.1 Limitations"),
        *bullets(
            [
                "Single user and single process; there is no file locking for concurrent writers.",
                "No recurring tasks, sub-tasks or reminders.",
                "Dates are local and timezone-naive.",
                "Insights are rule-based rather than predictive.",
                "Screenshots in this document are greyscale renders of real captured "
                "transcripts; the colour originals are kept in the repository.",
            ]
        ),
        h2("8.2 Future work"),
        *numbered(
            [
                "An optional Streamlit or Tkinter dashboard for interactive exploration.",
                "Recurring tasks and dependency-aware ordering.",
                "A SQLite backend with migrations for larger histories.",
                "Forecasting of completion dates from historical throughput.",
                "Calendar export (.ics) and reminder notifications.",
                "Import from CSV, Notion or Todoist with a dry-run validation report.",
            ]
        ),
        h1("9. Conclusion"),
        p(
            "TaskPulse meets the capstone brief as one integrated Python system: it manages "
            "tasks, stores them safely in JSON and CSV, analyses productivity with pandas, "
            "visualises the results with labelled charts and explains them in a generated "
            "report. The design keeps business rules in one place, makes every layer "
            "testable, and treats failure as a first-class case through custom exceptions, "
            "atomic writes, backups and recovery."
        ),
        p(
            "The demonstration dataset produces defensible, non-trivial conclusions: 78% "
            "completion with a punctuality bottleneck, a visible week-over-week slowdown, "
            "and effort estimates accurate to within 0.1 hours per task. The 189-test "
            "suite provides evidence that those numbers come from correct, robust code."
        ),
        PageBreak(),
    ]


def appendix_a() -> list:
    return [
        h1("Appendix A. Installation and Usage"),
        h2("A.1 Setup"),
        p("Windows (PowerShell):"),
        mono(
            """cd taskpulse
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python main.py"""
        ),
        p("macOS and Linux:"),
        mono(
            """cd taskpulse
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py"""
        ),
        p(
            "On first launch TaskPulse loads the 50-task demo dataset so the dashboard and "
            "charts are immediately meaningful. Use S in the menu, or --seed, to reload it, "
            "and R to start empty."
        ),
        h2("A.2 Command-line options"),
        table(
            [
                ["Option", "Purpose"],
                ["--report", "Print the dashboard, write all charts, the Markdown report and a CSV, then exit"],
                ["--seed --yes", "Reload the 50-task demonstration dataset"],
                ["--reset --yes", "Delete all stored tasks; backups are kept"],
                ["--data-dir PATH", "Run against an alternative data folder"],
                ["--reports-dir PATH", "Write charts and reports to an alternative folder"],
                ["--no-color", "Plain output for logs and continuous integration"],
                ["--yes", "Skip confirmation prompts for seed and reset"],
            ],
            [38, 132],
        ),
        h2("A.3 Menu"),
        mono(
            """ TASKS                              ANALYSIS
  1  Add task                        7  Productivity dashboard
  2  View / search tasks             8  Generate charts & report
  3  Update task                     9  Export CSV
  4  Complete a task
  5  Reopen a task                   DATA
  6  Delete a task                   S  Seed demo data
                                     R  Reset all data
  0  Exit"""
        ),
        h2("A.4 Suggested five-minute demonstration"),
        *numbered(
            [
                "Show the banner and the task counts.",
                "Menu 2: keyword python, category Study, then show the filtered table.",
                "Menu 1: add a task, deliberately enter a bad date and out-of-range hours to show re-prompting.",
                "Menu 7: dashboard, score breakdown and insights.",
                "Menu 8: charts and report; open reports/05_dashboard.png.",
                "Menu 9: CSV export; open data/tasks_export.csv.",
                "Run the test suite and show the final OK line.",
            ]
        ),
        h2("A.5 Running the tests"),
        mono(
            """python -m unittest discover -s tests -t .
...
Ran 189 tests in 6.9s
OK"""
        ),
        PageBreak(),
    ]


def appendix_b() -> list:
    return [
        h1("Appendix B. Sample Data and Project Structure"),
        h2("B.1 Sample record"),
        mono(
            """{
  "id": "TSK-0002",
  "title": "Complete Python assignment 3",
  "description": "Chapter 4 exercises and the plotting question.",
  "category": "Study",
  "priority": "High",
  "status": "Completed",
  "due_date": "2026-10-22",
  "created_at": "2026-10-16 09:00:00",
  "completed_at": "2026-10-21 17:40:00",
  "estimated_hours": 3.0,
  "actual_hours": 2.5,
  "tags": ["python", "assignment"]
}"""
        ),
        h2("B.2 CSV export columns"),
        p(
            "The CSV snapshot is written as UTF-8 with a byte-order mark so Excel opens it "
            "correctly. It has thirteen columns:"
        ),
        mono(
            """id, title, category, priority, status, due_date, created_at, completed_at,
estimated_hours, actual_hours, overdue, delay_days, tags"""
        ),
        h2("B.3 Project structure"),
        mono(
            """taskpulse/
  main.py                  single entry point (interactive + --report)
  requirements.txt
  data/
    tasks.json             live JSON store
    sample_tasks.json      pristine 50-task dataset
    tasks_export.csv       CSV snapshot
    backups/               timestamped backups (last five, ignored by git)
  src/
    config.py              categories, priorities, limits, paths
    exceptions.py          custom exception hierarchy
    validation.py          pure input validators
    models.py              Task dataclass, scoring, serialisation
    storage.py             atomic writes, backups, recovery, CSV
    task_manager.py        CRUD, search, filtering, sorting
    analytics.py           pandas metrics, score, insights
    charts.py              five Matplotlib figures
    report.py              console dashboard and Markdown report
    ui.py                  tables, wrapping, optional colour
    cli.py                 menu, prompts, screen flow
    demo_data.py           deterministic demo generator
  tests/                   189 unittest cases and helpers
  scripts/                 seed, capture traces, screenshots, this PDF
  reports/                 generated charts and productivity_report.md
  docs/                    design, test plan, report, traces, screenshots"""
        ),
        PageBreak(),
    ]


def appendix_c() -> list:
    return [
        h1("Appendix C. Console Evidence"),
        p(
            "The screenshots below are greyscale renders of real console sessions captured "
            "in a Windows pseudo-terminal, so typed input appears exactly as a user would "
            "see it. They were recorded in an isolated demo folder seeded with the same "
            "50-task dataset; the tasks added during the session explain the 51 and 52 "
            "counts shown in the banner. The complete transcripts are stored in docs/traces "
            "and the colour originals in docs/screenshots."
        ),
        Spacer(1, 3 * mm),
        figure(
            prepared_shot("screenshot_01_dashboard_kpis.png"),
            "Figure 6 - Dashboard: KPIs, productivity score and generated insights.",
            width=152,
        ),
        PageBreak(),
        figure(
            prepared_shot("screenshot_03_search_results.png"),
            "Figure 7 - Filtered task list for keyword 'python' and category Study.",
            width=150,
        ),
        figure(
            prepared_shot("screenshot_06_error_handling.png"),
            "Figure 8 - Validation messages: the session continues after every rejected value.",
            width=150,
        ),
        Spacer(1, 3 * mm),
        p(
            "Each message names the exact problem and the session returns to the appropriate "
            "prompt; nothing invalid is written to the store. The same behaviour is covered "
            "by the automated CLI and validation tests in Section 6."
        ),
    ]


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------


def make_story() -> list:
    story: list = []
    story += cover()
    story += contents()
    story += chapter_abstract()
    story += chapter_intro()
    story += chapter_design()
    story += chapter_implementation()
    story += chapter_results()
    story += chapter_testing()
    story += chapter_discussion()
    story += appendix_a()
    story += appendix_b()
    story += appendix_c()
    return story


def main() -> int:
    doc = SubmissionDoc(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="TaskPulse - Task and Productivity Insights System",
        author="Utkarsh Verma",
        subject="Python capstone project report",
        creator="TaskPulse build script",
    )
    passes = doc.multiBuild(make_story(), canvasmaker=NumberedCanvas)
    print(f"built {OUTPUT.name} in {passes} pass(es)")
    print(f"size: {OUTPUT.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
