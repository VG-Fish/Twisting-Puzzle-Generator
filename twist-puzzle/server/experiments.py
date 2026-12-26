"""Read the project's local experiment reports and their linked results."""
import re
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from markdown_it import MarkdownIt
from markdown_it.token import Token

STYLE = Path(__file__).resolve().parents[1] / "web" / "experiments.css"
MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
FILES = {**IMAGES, ".pdf": "application/pdf", ".json": "application/json", ".csv": "text/csv", ".txt": "text/plain", ".py": "text/plain"}
HEADERS = {"cache-control": "no-cache", "x-content-type-options": "nosniff"}
# The topic of a report, from the folder it is in (or its own name, at the top). Others go under OTHER.
TOPICS = {
    "anagrams": "Both pictures invented for the twist",
    "amenable": "Flat tiles: fitting two pictures to the twist",
    "filament": "Printing in filament colours",
    "fabrication.md": "Making and printing saw-blade tiles",
    "cap-requirements.md": "Making and printing saw-blade tiles",
    "tips": "Making and printing saw-blade tiles",
    "papers": "Ideas from published work",
    "shapes": "Tile shapes that show two pictures",
    "lenses": "Lens sheets on flat tiles",
    "ridgepics": "Your own pictures on saw-blade tiles",
    "mechanisms": "Moving parts driven by the twist",
    "roomlight": "Ridged tiles in room light",
    "blackwhite": "Printing in filament colours",
    "vfilament": "Printing in filament colours",
}
OTHER = "Other reports"


def topic_of(root, path, assets=None):
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = path.relative_to(assets)
    return TOPICS.get(relative.parts[0], OTHER)


def research_file(root, path, assets=None):
    """Accept Markdown and attachments under the private reports or local assets roots."""
    try:
        resolved = path.resolve()
        roots = (root,) if assets is None or assets == root else (root, assets)
        for allowed_root in roots:
            try:
                relative = resolved.relative_to(allowed_root)
            except ValueError:
                continue
            if (resolved.suffix.lower() in FILES.keys() | {".md"}
                    and not any(part.startswith(".") for part in relative.parts) and resolved.is_file()):
                return resolved
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def report_url(root, path, assets=None):
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = path.relative_to(assets)
    return "/experiments/" + quote(relative.as_posix())


def title_of(text, path):
    heading = re.search(r"^#[ \t]+(.+)$", text, re.MULTILINE)
    return heading[1].strip() if heading else path.stem.replace("-", " ")


def recent_reports(root, assets=None):
    paths = list(root.rglob("*.md"))
    if assets is not None and assets != root:
        paths.extend(assets.rglob("README.md"))
    reports = []
    for path in paths:
        if research_file(root, path, assets) != path.resolve():
            continue
        try:
            resolved = path.resolve()
            reports.append((resolved.stat().st_mtime_ns, resolved, resolved.read_text(encoding="utf-8")))
        except (OSError, UnicodeError):
            continue
    return sorted(reports, reverse=True)


def link_target(root, report, value, image=False, assets=None):
    try:
        url = urlsplit(value)
    except ValueError:
        return None, False
    if url.scheme or url.netloc:
        return (value, False) if not image and url.scheme in {"http", "https"} else (None, False)
    anchor = f"#{url.fragment}" if url.fragment else ""
    if not url.path:
        return (anchor or None, False) if not image else (None, False)
    try:
        parent = report.relative_to(root).parent
    except ValueError:
        parent = report.relative_to(assets).parent
    relative_target = parent / unquote(url.path)
    path = research_file(root, root / relative_target, assets)
    if path is None and assets is not None:
        path = research_file(root, assets / relative_target, assets)
    is_image = path is not None and path.suffix.lower() in IMAGES
    if path is None or (image and not is_image):
        return None, False
    return report_url(root, path, assets) + anchor, is_image


def render_report(root, report, text, assets=None):
    tokens, body, previews, headings = MARKDOWN.parse(text), [], {}, set()
    for idx, token in enumerate(tokens):
        if token.type == "heading_open":
            slug = re.sub(r"[^\w -]", "", tokens[idx + 1].content.lower()).replace(" ", "-")
            name, number = slug, 1
            while name in headings:
                name = f"{slug}-{number}"
                number += 1
            headings.add(name)
            token.attrSet("id", name)
        if token.type == "inline" and token.children is not None:
            paragraph = idx > 0 and tokens[idx - 1].type == "paragraph_open"
            for i, child in enumerate(token.children):
                if child.type not in {"link_open", "image"}:
                    continue
                image = child.type == "image"
                attr = "src" if image else "href"
                url, local_image = link_target(root, report, child.attrGet(attr), image, assets)
                if url:
                    child.attrSet(attr, url)
                else:
                    child.attrs.pop(attr)
                if image:
                    child.attrSet("loading", "lazy")
                elif paragraph and local_image and token.children[i + 1].type != "image":
                    label = next_link_label(token.children[i + 1:])
                    previews[url] = label
        body.append(token)
        if token.type == "paragraph_close" and previews:
            figures = []
            for url, label in previews.items():
                href, caption = escape(url), escape(label)
                figures.append(f'<figure><a href="{href}"><img src="{href}" alt="{caption}" loading="lazy"></a>'
                               f'<figcaption>{caption}</figcaption></figure>')
            gallery = Token("html_block", "", 0, content='<div class="comparisons">' + "".join(figures) + "</div>")
            body.append(gallery)
            previews.clear()
    return MARKDOWN.renderer.render(body, MARKDOWN.options, {})


def next_link_label(tokens):
    label = []
    for token in tokens:
        if token.type == "link_close":
            break
        label.append(token.content)
    return "".join(label).strip() or "Open comparison image"


def experiment_routes(research, documents=None):
    router = APIRouter()
    assets = research.resolve()
    root = (documents or research).resolve()

    @router.get("/experiments.css")
    def stylesheet():
        return FileResponse(STYLE, media_type="text/css", headers=HEADERS)

    @router.get("/experiments", response_class=HTMLResponse)
    @router.get("/experiments/{name:path}", response_class=HTMLResponse)
    def experiments(name: str = ""):
        selected = None
        if name:
            selected = research_file(root, root / name, assets)
            if selected is None and assets != root:
                selected = research_file(root, assets / name, assets)
        if name and selected is None:
            raise HTTPException(404, "There is no such experiment report or attachment.")
        if selected and selected.suffix.lower() in FILES:
            return FileResponse(selected, media_type=FILES[selected.suffix.lower()], headers=HEADERS)

        reports = recent_reports(root, assets)
        if not name and reports:
            selected = reports[0][1]
        topics, title, content = {}, "Experiments", "<h1>Experiments</h1><p>No experiment reports yet.</p>"
        for _, path, text in reports:  # newest first, so the topic worked on last comes first
            heading = title_of(text, path)
            current = ' aria-current="page"' if path == selected else ""
            topics.setdefault(topic_of(root, path, assets), []).append(
                f'<li><a href="{escape(report_url(root, path, assets))}"{current}>{escape(heading)}</a></li>')
            if current:
                title = heading
                content = render_report(root, path, text, assets)
        if name and not any(path == selected for _, path, _ in reports):
            raise HTTPException(404, "There is no such experiment report.")
        entries = [f'<h3>{escape(topic)}</h3><ul>{"".join(items)}</ul>' for topic, items in topics.items()]

        return HTMLResponse(f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} · Twist puzzle</title>
  <link rel="stylesheet" href="/experiments.css">
</head>
<body>
  <header><a href="/">Twist puzzle</a><a href="/experiments">Experiments</a></header>
  <div class="layout">
    <main><article>{content}</article></main>
    <nav aria-label="Experiment reports"><h2>Reports</h2>{"".join(entries)}</nav>
  </div>
</body>
</html>""", headers=HEADERS)

    return router
