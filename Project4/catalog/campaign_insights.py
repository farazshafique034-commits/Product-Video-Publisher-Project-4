import csv
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_safe

MAX_ROWS = 10_000
MAX_FILE_BYTES = 12 * 1024 * 1024

CAMPAIGN_SUGGESTIONS = {
    "SHEIN-Project1": (
        "Review comments from the largest sentiment group before writing the promo. "
        "Use a recurring concern as a question the video can answer."
    ),
    "ADSpend_IQ": (
        "Use the most represented platform as a starting point for reviewing past campaigns. "
        "Check its performance metrics separately before allocating budget."
    ),
    "ADSpend_IQ/project3": (
        "Review example comments from the largest audience group before choosing a message. "
        "The number of records shows how common the group is in this export."
    ),
}

SOURCES = (
    (
        "Project 1 · Customer sentiment",
        "SHEIN-Project1",
        ("sentiment_label", "sentiment", "predicted_sentiment", "sentiment_category", "final_sentiment"),
        ("review_comments_analyzed.csv",),
    ),
    (
        "Project 2 · Advertising campaigns",
        "ADSpend_IQ",
        ("platform", "ad_platform", "channel"),
        (),
    ),
    (
        "Project 3 · Audience intelligence",
        "ADSpend_IQ/project3",
        ("cluster_label", "audience_cluster", "audience_segment", "cluster", "cluster_id", "cluster_name"),
        (),
    ),
)


def normalize(header):
    return "_".join(header.strip().lower().replace("-", " ").replace("_", " ").split())


def csv_sources(root, project, preferred):
    folder = root / project
    if not folder.is_dir():
        return

    skip = {".git", ".venv", "__pycache__", "tests"}
    paths = []
    for path in folder.rglob("*.csv"):
        parts = path.relative_to(folder).parts
        if path.is_symlink() or skip.intersection(parts):
            continue
        if project == "ADSpend_IQ" and "project3" in parts:
            continue
        paths.append(path)

    def sort_key(path):
        relative = path.relative_to(folder)
        return (
            path.name not in preferred,
            not any(part.lower() in {"exports", "outputs", "processed", "reports"} for part in relative.parts),
            len(relative.parts),
            str(relative).lower(),
        )

    yield from sorted(paths, key=sort_key)[:60]


def summarize(root, project, columns, preferred):
    for path in csv_sources(root, project, preferred):
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            with path.open(encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                headers = {normalize(header): header for header in reader.fieldnames or []}
                column = next((headers[name] for name in columns if name in headers), None)
                if not column:
                    continue

                counts = Counter()
                rows = 0
                for row in reader:
                    if rows == MAX_ROWS:
                        break
                    rows += 1
                    value = (row.get(column) or "").strip()[:80]
                    if value:
                        counts[value] += 1

                if counts:
                    return {
                        "source": str(path.relative_to(root)),
                        "column": column,
                        "rows": rows,
                        "top": counts.most_common(5),
                    }
        except (OSError, UnicodeError, csv.Error):
            continue
    return None


@login_required
@require_safe
def campaign_insights(request):
    root = Path(settings.BASE_DIR).parent
    cards = []
    for title, project, columns, preferred in SOURCES:
        cards.append({
            "title": title,
            "summary": summarize(root, project, columns, preferred),
            "suggestion": CAMPAIGN_SUGGESTIONS[project],
        })
    return render(request, "catalog/campaign_insights.html", {"cards": cards})
