"""Build a revised SSDS from the team's source DOCX and repository design docs.

Run using the managed document runtime (python-docx and Pillow). The source
is opened read-only; output is a separate file. Render output before delivery.
"""

import argparse
import json
import re
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def diagram(output, title, columns):
    width = 900 if len(columns) == 1 else 1440
    height = 160 + max(len(rows) for _, rows in columns) * 105
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font_path = "C:/Windows/Fonts/arial.ttf"
    title_font = ImageFont.truetype(font_path, 32)
    font = ImageFont.truetype(font_path, 23)
    draw.text((35, 20), title, fill="black", font=title_font)
    step = (width - 60) / len(columns)
    for i, (heading, rows) in enumerate(columns):
        left, right = int(30 + step * i), int(15 + step * (i + 1))
        draw.text((left + 12, 82), heading, fill="black", font=font)
        for j, text in enumerate(rows):
            top = 125 + j * 105
            draw.rounded_rectangle(
                (left, top, right, top + 80), radius=8, outline="#4b5563", width=2, fill="#f3f4f6"
            )
            draw.multiline_text((left + 12, top + 12), text, fill="black", font=font, spacing=6)
            if j < len(rows) - 1:
                draw.line(
                    (int((left + right) / 2), top + 80, int((left + right) / 2), top + 105),
                    fill="black",
                    width=2,
                )
        if i < len(columns) - 1:
            y = 165
            draw.line((right, y, int(30 + step * (i + 1)), y), fill="black", width=2)
    image.save(output)


def sequence_diagram(output, title, events):
    width, height = 1440, 180 + len(events) * 85
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 25)
    small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 22)
    draw.text((30, 15), title, fill="black", font=font)
    positions = [130, 510, 930, 1300]
    for x, label in zip(positions, ["Browser", "Django view", "Forms / adapter", "PostgreSQL"]):
        draw.rounded_rectangle(
            (x - 115, 65, x + 115, 115), radius=5, fill="#f3f4f6", outline="#4b5563", width=2
        )
        draw.text((x - 105, 78), label, fill="black", font=small)
        draw.line((x, 115, x, height - 25), fill="#9ca3af", width=2)
    for i, (sender, receiver, label) in enumerate(events):
        y = 170 + i * 85
        start, end = positions[sender], positions[receiver]
        draw.line((start, y, end, y), fill="black", width=2)
        direction = 1 if end > start else -1
        draw.polygon(
            [(end, y), (end - 12 * direction, y - 6), (end - 12 * direction, y + 6)], fill="black"
        )
        x = min(start, end) + 10
        draw.rectangle((x, y - 30, x + draw.textlength(label, font=small) + 6, y - 3), fill="white")
        draw.text((x, y - 30), label, fill="black", font=small)
    image.save(output)


def paragraph(text, style=None):
    p = doc.add_paragraph(text, style)
    p.paragraph_format.space_after = Pt(6)
    if style and style.startswith("Heading"):
        p.paragraph_format.keep_with_next = True
    return p._p


def picture(path, caption):
    p = doc.add_paragraph()
    p.add_run().add_picture(str(path), width=Inches(6.1))
    p.paragraph_format.keep_with_next = True
    cap = doc.add_paragraph(caption)
    cap.paragraph_format.space_after = Pt(8)
    return [p._p, cap._p]


def table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    for cell, value in zip(t.rows[0].cells, headers):
        cell.text = value
        for run in cell.paragraphs[0].runs:
            run.bold = True
    repeat = OxmlElement("w:tblHeader")
    t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        cells = t.add_row().cells
        for cell, value in zip(cells, row):
            cell.text = value
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)
    # Prevent individual rows splitting across pages.
    for row in t.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    return t._tbl


def find(prefix):
    return next(
        p
        for p in doc.paragraphs
        if p.text.startswith(prefix) and "\t" in p.text and not re.search(r"\t\d+$", p.text)
    )


def replace_between(start, end, elements):
    anchor = find(start)._p
    stop = find(end)._p
    current = anchor.getnext()
    while current is not stop:
        nxt = current.getnext()
        current.getparent().remove(current)
        current = nxt
    for element in elements:
        anchor.addnext(element)
        anchor = element


def markdown_elements(text, heading_offset=1):
    elements = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                values = [
                    c.strip().replace("`", "") for c in lines[i].strip().strip("|").split("|")
                ]
                if not all(re.fullmatch(r"[:\- ]+", v) for v in values):
                    rows.append(values)
                i += 1
            if rows:
                elements.append(table(rows[0], rows[1:]))
                elements.append(paragraph(""))
            continue
        elif line.startswith("#"):
            level = min(3, len(line) - len(line.lstrip("#")) + heading_offset)
            elements.append(paragraph(line.lstrip("# ").replace("`", ""), "Heading " + str(level)))
        elif line:
            elements.append(paragraph(line.replace("`", "")))
        i += 1
    return elements


def main(source, output):
    global doc
    doc = Document(source)
    original_paragraphs = list(doc.paragraphs)
    # Replace the hand-entered old TOC with a real field; render updates it.
    for p in original_paragraphs[15:67]:
        p._p.getparent().remove(p._p)
    toc = original_paragraphs[14]
    field_p = toc.insert_paragraph_before("")
    toc._p.addnext(field_p._p)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), 'TOC \\o "1-3" \\h \\z \\u')
    field_p._p.append(field)
    for p in doc.paragraphs:
        if p.text == "Version 2.0":
            p.text = "Version 2.1 Design and Implementation"
            p.insert_paragraph_before(
                "Design revision pending team review and approval. Existing signatures apply to the earlier release."
            )
        if "Version 2.0, dated October 19, 2026" in p.text:
            p.text = p.text.replace(
                "Version 2.0, dated October 19, 2026", "Version 2.1, dated November 19, 2026"
            )
        if 'To overcome the "cold-start"' in p.text or "To overcome the “cold-start”" in p.text:
            p.text = "Network Effects and Initial Content: Empty profiles display explicit no-rating and no-issue states. GeoSearch supplies address lookup and normalization. Supplemental HPD violations and 311 complaint integration is deferred; the prototype does not rely on those datasets for initial housing insights."
    revision = doc.tables[2].add_row().cells
    revision[0].text, revision[1].text, revision[2].text = (
        "November 19, 2026",
        "Version 2.1",
        "Design, implementation mapping, verification evidence, and clarified public-data scope; pending team approval",
    )
    architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    components = architecture.split("## Components and interfaces\n", 1)[1].split(
        "## Data model", 1
    )[0]
    component_description, interface_description = components.split("| Interface |", 1)
    interface_description = "| Interface |" + interface_description
    calculations = architecture.split("## Calculations and visibility\n", 1)[1].split(
        "## Execution", 1
    )[0]
    execution = architecture.split("## Execution and consistency\n", 1)[1].split(
        "## State model", 1
    )[0]
    diagrams = ROOT / "docs/diagrams"
    diagrams.mkdir(exist_ok=True)
    diagram(
        diagrams / "deployment.png",
        "ResiRate local deployment and external interfaces",
        [
            ("Browser", ["Guest / Resident", "HTML forms and JS", "Moderator session"]),
            (
                "Django web container",
                ["Host 8001 -> app 8000", "Apps and ORM", "CSRF and permissions"],
            ),
            (
                "Data and services",
                ["PostgreSQL 17 / 5432", "Persistent data volume", "GeoSearch / HTTPS"],
            ),
        ],
    )
    diagram(
        diagrams / "components.png",
        "Application components and internal responsibilities",
        [
            (
                "Presentation",
                ["Shared base/navigation", "Forms and profile", "Autocomplete/status"],
            ),
            (
                "Application services",
                ["Accounts / Buildings", "Reviews / Issues", "Reporting / Decisions"],
            ),
            (
                "Persistence",
                ["Models and constraints", "Atomic writes / locks", "Queries and aggregates"],
            ),
        ],
    )
    seq = [
        (
            "UC01",
            "UC-01 Search and select a building",
            [
                "Enter address",
                "GET search/suggestions",
                "Validate signed selection",
                "Find/create building",
                "Open profile",
            ],
        ),
        (
            "UC02",
            "UC-02 View building profile",
            [
                "GET profile",
                "Read visible content",
                "Compute score means",
                "Group issues by category",
                "Render profile/empty states",
            ],
        ),
        (
            "UC03",
            "UC-03 Submit or manage a review",
            [
                "Authenticate / own content",
                "Validate all score rows",
                "Lock existing review",
                "Save review + ratings atomically",
                "Redirect / rollback error",
            ],
        ),
        (
            "UC04",
            "UC-04 Submit or manage an issue",
            [
                "Authenticate / own content",
                "Validate category and text",
                "Lock existing issue",
                "Save report atomically",
                "Render category and date",
            ],
        ),
        (
            "UC05",
            "UC-05 Report inappropriate content",
            [
                "Authenticate user",
                "Validate reason/comment",
                "Lock target / snapshot",
                "Insert unique user report",
                "Confirm / duplicate error",
            ],
        ),
        (
            "UC06",
            "UC-06 Moderate flagged content",
            [
                "Check moderator permission",
                "View queue and full content",
                "Lock target then report",
                "Record decision + resolve flags",
                "Hide or keep / update means",
            ],
        ),
    ]
    for key, title, steps in seq:
        events = {
            "UC01": [
                (0, 1, "GET address query"),
                (1, 2, "GeoSearch lookup / timeout / cache"),
                (2, 1, "Addresses or safe error"),
                (1, 3, "Local matches with score means"),
                (3, 1, "Building results"),
                (1, 0, "Render addresses and ratings"),
                (0, 1, "POST signed address selection"),
                (1, 3, "Find or create unique building"),
                (1, 0, "Redirect to profile"),
            ],
            "UC02": [
                (0, 1, "GET building profile"),
                (1, 3, "Read building and visible content"),
                (3, 1, "Prefetched reviews / issues"),
                (1, 3, "Overall and per-category AVG"),
                (3, 1, "Means ignoring NULL and hidden"),
                (1, 0, "Render profile or empty states"),
            ],
            "UC03": [
                (0, 1, "POST create / edit own review"),
                (1, 2, "Validate body, context, score rows"),
                (2, 1, "Clean data or field errors"),
                (1, 3, "BEGIN; lock existing review"),
                (1, 3, "Save review; replace rating rows"),
                (3, 1, "COMMIT or ROLLBACK"),
                (1, 0, "Redirect or 400 / 409 / 503"),
            ],
            "UC04": [
                (0, 1, "POST create / edit own issue"),
                (1, 2, "Validate title, category, description"),
                (2, 1, "Clean data or field errors"),
                (1, 3, "BEGIN; lock existing issue"),
                (1, 3, "Save server-assigned owner/building"),
                (3, 1, "COMMIT or ROLLBACK"),
                (1, 0, "Redirect or 400 / 503"),
            ],
            "UC05": [
                (0, 1, "POST report; authenticated session"),
                (1, 2, "Validate reason and comment"),
                (2, 1, "Clean report data"),
                (1, 3, "BEGIN; lock visible target"),
                (1, 3, "Insert unique report and snapshot"),
                (3, 1, "COMMIT or duplicate constraint"),
                (1, 0, "Private confirmation or 409"),
            ],
            "UC06": [
                (0, 1, "POST decision; moderator permission"),
                (1, 2, "Validate decision and note"),
                (1, 3, "BEGIN; lock target then report"),
                (3, 1, "Current content/report state"),
                (1, 3, "Hide if removed; append audit"),
                (1, 3, "Resolve every pending target report"),
                (3, 1, "COMMIT or ROLLBACK"),
                (1, 0, "Redirect or 400 / 409 / 503"),
            ],
        }[key]
        sequence_diagram(diagrams / (key + ".png"), title, events)

    section7 = [
        paragraph(
            "The implemented prototype uses a modular Django monolith, server-rendered HTML, and PostgreSQL. The browser uses normal page/form routes plus JSON address suggestions and selection. Django authentication, CSRF protection, forms, ORM, and migrations are reused framework components."
        )
    ]
    section7 += picture(
        diagrams / "components.png", "Figure 7-1 Application component architecture"
    )
    section7 += [
        paragraph(
            "The accounts, buildings, reviews, and moderation apps own their respective services and models. Templates/static assets present these services; config composes routes, middleware, and settings. Public profiles exclude hidden content. External address data is isolated behind geosearch.py; profiles do not depend on its availability."
        )
    ]
    replace_between("7.\t", "8.\t", section7)

    section10 = [paragraph("10.1 Software Component Architectural Design", "Heading 2")]
    section10 += picture(
        diagrams / "components.png", "Figure 10-1 Components and responsibility decomposition"
    )
    section10 += [
        paragraph("10.2 Software Architecture General Description", "Heading 2"),
        paragraph(
            "Django's app boundaries group related behavior while sharing one database and authentication system. A single deployable application reduces prototype operational complexity; transactions can protect a contribution and all of its rating rows together. External dataset adapters may be added without coupling resident data to provider uptime."
        ),
        paragraph("10.3 Software Item Components", "Heading 2"),
    ]
    section10 += markdown_elements(component_description)
    section10 += [paragraph("10.4 Component Interface Identification", "Heading 2")]
    section10 += markdown_elements(interface_description)
    section10 += [paragraph("10.5 Software Component Concept of Execution", "Heading 2")]
    section10 += markdown_elements(execution)
    replace_between("10.\t", "11.\t", section10)

    section11 = [
        paragraph("11.1 Structure and Software Unit Detailed Design", "Heading 2"),
        paragraph(
            "The implementation entities are User, Building, Review, RatingCategory, Rating, IssueReport, ContentReport, and ModerationAction. The analysis concept CategoryRating is implemented as a grouped database aggregate, rather than a separate persisted table. Boundary objects are Django templates/forms; control objects are views and the GeoSearch adapter."
        ),
    ]
    model_text = architecture.split("## Data model\n", 1)[1].split("## Calculations", 1)[0]
    section11 += markdown_elements(model_text)
    section11 += [
        paragraph("11.2 Static Relationships and Runtime Instances", "Heading 2"),
        paragraph(
            "Users and buildings each have many reviews and issues. Reviews contain ratings; categories classify ratings. ContentReport references one kind of content, retaining its original ID and snapshot after deletion. A report has many audit actions. Django creates request/form instances per request and ORM objects per query. Browser requests and live-server verification can run concurrently; PostgreSQL row locks serialize conflicting writes to a target."
        ),
        paragraph("11.3 Behavior and Ordered Interactions", "Heading 2"),
    ]
    for key, title, _ in seq:
        section11 += picture(diagrams / (key + ".png"), "Figure 11-" + key[-2:] + " " + title)
    section11 += [
        paragraph(
            "Review and issue visibility states are Visible, Hidden, and Deleted. Only moderator removal changes Visible to Hidden; an owner edit retains Hidden. Owner deletion closes pending reports as Unavailable. Reports move from Pending to Dismissed or Removed on administrator decision. Rating rows are replaced within their review transaction. Audit actions are appended only after a successful authorized decision. The analysis state/activity/sequence diagrams in Section 9 remain the workflow overview; these implementation interactions specify actual transaction and permission boundaries."
        ),
        paragraph("11.4 Concept of Execution", "Heading 2"),
    ]
    section11 += markdown_elements(execution)
    section11 += [paragraph("11.5 Interface Design and Aggregate Rules", "Heading 2")]
    section11 += markdown_elements(calculations)
    section11 += [
        paragraph(
            "Browser contributions use form-encoded POST with named Django routes and CSRF. Success redirects; invalid form input returns 400, duplicates 409, unauthorized ownership/moderation 403, and handled database failure 503. IF-02 and IF-03 use JSON and signed tokens. No public mutation endpoint exposes supplemental NYC records. See docs/api/reviews_issues.md for field contracts and docs/architecture.md for IF-01 through IF-07."
        )
    ]
    replace_between("11.\t", "12.\t", section11)

    section12 = [paragraph("12.1 Physical Deployment Architecture", "Heading 2")]
    section12 += picture(
        diagrams / "deployment.png", "Figure 12-1 Docker deployment on the demonstration computer"
    )
    section12 += markdown_elements(
        architecture.split("## System and deployment\n", 1)[1].split("## Components", 1)[0]
    )
    section12 += [
        paragraph(
            "Install Docker Desktop, then run docker compose up --build -d and python manage.py migrate within the web service as described in README.md. Create a superuser for the demonstration or assign moderation.moderate_content to a designated moderator. The original source document and development records are preserved. Cloud hosting is optional and is not a release acceptance requirement."
        )
    ]
    replace_between("12.\t", "13.\t", section12)

    evolution = find("13.\t")
    evolution._p.addnext(
        paragraph(
            "November 19, 2026 Design and Implementation: Added implemented component/interface/data/execution/deployment design, category applicability and averaging rules, confidential moderation, traceability, automated evidence, and explicit remaining human acceptance steps."
        )
    )
    # Expand traceability into six columns while retaining the earlier proposal links.
    trace = next(t for t in doc.tables if t.cell(0, 0).text == "Req.")
    trace.add_column(Inches(1.0))
    trace.cell(0, 5).text = "Design Components"
    trace.autofit = False
    trace.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    mapping = {
        "FR-01": "Buildings / IF-01–05",
        "FR-02": "Buildings + Reviews / aggregates",
        "FR-03": "Reviews + Accounts",
        "FR-04": "Reviews / IssueReport",
        "FR-05": "Accounts / Django auth",
        "FR-06": "Moderation / IF-06–07",
        "NFR-01": "Templates + static",
        "NFR-02": "Auth + forms + permissions",
        "NFR-03": "Queries + cache + feedback",
        "NFR-04": "Models + transactions",
        "NFR-05": "Validation + moderation",
        "NFR-06": "App modules + adapters",
    }
    for row in trace.rows[1:]:
        key = row.cells[0].text
        row.cells[3].text = (
            "Implemented; automated checks"
            if key.startswith("FR")
            else "Evidence recorded; review pending"
        )
        row.cells[5].text = mapping[key]
    for row in trace.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for cell, width in zip(row.cells, [0.4, 1.3, 0.6, 1.2, 0.8, 1.8]):
            cell.width = Inches(width)
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8)
    for p in doc.paragraphs:
        if "the design component column will be completed" in p.text:
            p.text = p.text.replace(
                "the design component column will be completed in the Design release",
                "the design component column identifies the implemented modules. Detailed subrequirement mappings and evidence are maintained in docs/requirements.md",
            )
    # Insert recorded evidence before qualification provisions.
    evidence = [paragraph("Recorded Verification Evidence November 19 2026", "Heading 2")]
    perf = json.loads((ROOT / "docs/verification/performance.json").read_text())
    evidence.append(
        paragraph(
            "The local HTTP benchmark used five concurrent workers, 200 buildings, 30 initial reviews and 30 initial issues, and 240 requests. The external address provider was simulated; these results do not guarantee upstream service latency."
        )
    )
    evidence.append(
        table(
            ["Workflow", "Samples", "p95 seconds", "Maximum seconds"],
            [
                [key, str(value["samples"]), str(value["p95_seconds"]), str(value["max_seconds"])]
                for key, value in perf["workflows"].items()
            ],
        )
    )
    evidence.append(
        paragraph(
            "Unit and integration tests verify contributions, category applicability, ownership, confidentiality, duplicate reports, moderator decisions, and rollback after injected write failures. Browser results and practical limits are recorded in docs/verification/browser.json and docs/requirements.md. Representative-user alpha testing, policy approval, independent peer/design review, broader browser/device checks, and instructor acceptance remain pending; no participant results or approvals are asserted."
        )
    )
    anchor = find("16.2\t")._p
    for element in evidence:
        anchor.addprevious(element)
    # Final dictionaries and index are now useful instead of deferred placeholders.
    dictionary = [
        paragraph(
            "Data dictionary: User stores account credentials and permissions; Building stores normalized address/provider key; Review stores body and optional general apartment context; RatingCategory defines applicability; Rating stores score; IssueReport stores classified dated concerns; ContentReport stores confidential flags and snapshots; ModerationAction stores decisions. The field/relationship dictionary is specified in Sections 11.1–11.2 and docs/architecture.md."
        )
    ]
    replace_between("16.6\t", "17.\t", dictionary)
    index = find("17.\t")
    index_position = next(i for i, p in enumerate(doc.paragraphs) if p._p is index._p)
    for p in list(doc.paragraphs)[index_position + 1 :]:
        if "To be provided" in p.text:
            p.text = "Accounts: Sections 6 FR-05 and 10–11. Address search: FR-01, IF-02–05. Aggregates and categories: FR-02 and 11.5. Deployment: Section 12. Moderation: FR-06 and IF-06–07. Verification and traceability: Sections 16.1 and 16.3."
    # Give the document real heading styles so its TOC is maintained by Word.
    for p in doc.paragraphs:
        text = p.text.strip()
        match = re.match(r"^(\d+(?:\.\d+)*)(?:\.|\s|\t)\s*([A-Za-z])", text)
        number = match.group(1).rstrip(".") if match else ""
        heading_text = text.split("\t", 1)[-1]
        if match and "\t" in text and len(text) < 105 and ("." in number or heading_text.isupper()):
            level = min(3, number.count(".") + 1)
            p.style = "Heading " + str(level)
    for name in ["Heading 1", "Heading 2", "Heading 3"]:
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.size = Pt({"Heading 1": 14, "Heading 2": 12, "Heading 3": 11}[name])
    title = next(p for p in doc.paragraphs if p.text == "ResiRate")
    title.style = "Title"
    doc.styles["Title"].font.color.rgb = RGBColor(0, 0, 0)
    for p in doc.paragraphs:
        if (
            p is title
            or p.text.startswith("Software System Design Specification")
            or p.text == "ResiRate"
        ):
            for run in p.runs:
                run.font.underline = False
                run.font.color.rgb = RGBColor(0, 0, 0)
            for props in [p._p.pPr, p.style.element.pPr]:
                if props is not None:
                    for border in list(props.findall(qn("w:pBdr"))):
                        props.remove(border)
    for section in doc.sections:
        for container in [
            section.header,
            section.footer,
            section.first_page_footer,
            section.even_page_footer,
        ]:
            # Source footers contain text boxes and split text runs. Change
            # only literals, retaining PAGE and other field instructions.
            for p_element in container._element.iter(qn("w:p")):
                nodes = p_element.xpath("./w:r/w:t")
                text = "".join(node.text or "" for node in nodes)
                revised = text.replace("VERSION 2.0", "VERSION 2.1").replace(
                    "10/19/2026", "11/19/2026"
                )
                if revised != text and nodes:
                    nodes[0].text = revised
                    for node in nodes[1:]:
                        node.text = ""
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    doc.settings.element.append(update)
    # New figures get descriptive alternative text; original figures are retained.
    for shape in doc.inline_shapes:
        props = shape._inline.docPr
        if not props.get("descr"):
            props.set("descr", props.get("name", "ResiRate system design figure"))
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.source, args.output)
