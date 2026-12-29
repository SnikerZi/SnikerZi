"""Draws the activity cards in assets/ from the public GitHub contribution calendar.

Only daily totals are read, so no repository name can reach the image.
data/unlinked_commits.json holds, per day, the commits made with a computer-local address
that GitHub cannot link to an account. GitHub does not count them, so the card adds them
as a series of their own.
Usage: activity_card.py LOGIN [--calendar days.json]
"""

import argparse
import datetime as dt
import json
import os
import pathlib
import urllib.request

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } } } }"""
WEEKS = 26
THEMES = {
    "light": {"bg": "#ffffff", "line": "#d1d9e0", "ink": "#1f2328", "muted": "#59636e", "bar": "#1f883d", "extra": "#0969da"},
    "dark": {"bg": "#0d1117", "line": "#3d444d", "ink": "#f0f6fc", "muted": "#9198a1", "bar": "#2ea043", "extra": "#388bfd"},
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Helvetica,Arial,sans-serif"


def fetch_days(login):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "activity-card"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub API: {body['errors']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def current_streak(counts):
    # Today is still open, so an empty today does not end the streak.
    if counts and counts[-1] == 0:
        counts = counts[:-1]
    streak = 0
    for count in reversed(counts):
        if count == 0:
            break
        streak += 1
    return streak


def day_label(date):
    return f"{date:%b} {date.day}"


def bar(x, y, w, h, color, rounded):
    r = min(4, h) if rounded else 0
    return (f'<path fill="{color}" d="M{x:.1f} {y:.1f}v{-(h - r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}'
            f'h{w - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{h - r:.1f}z"/>')


def by_week(dates, counts):
    # GitHub's weeks start on Sunday.
    weeks = {}
    for date, count in zip(dates, counts):
        start = date - dt.timedelta(days=(date.weekday() + 1) % 7)
        weeks[start] = weeks.get(start, 0) + count
    return sorted(weeks.items())[-WEEKS:]


def draw(days, unlinked, theme):
    c = THEMES[theme]
    dates = [dt.date.fromisoformat(d) for d in sorted(days)]
    github = [days[d.isoformat()] for d in dates]
    extra = [unlinked.get(d.isoformat(), 0) for d in dates]
    counts = [a + b for a, b in zip(github, extra)]
    best = max(range(len(counts)), key=counts.__getitem__)
    streak = current_streak(counts)

    shown = by_week(dates, counts)
    counted = by_week(dates, github)
    top = max(1, max(n for _, n in shown))

    tiles = [
        (f"{sum(counts[-30:]):,}", "last 30 days"),
        (f"{streak} {'day' if streak == 1 else 'days'}", "current streak"),
        (f"{counts[best]:,}", f"best day, {day_label(dates[best])}"),
        (f"{sum(1 for n in counts[-90:] if n)} of 90", "active days"),
    ]

    def text(x, y, size, value, color="muted", weight=400, anchor="start"):
        return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" '
                f'fill="{c[color]}" text-anchor="{anchor}">{value}</text>')

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="330" viewBox="0 0 840 330" '
        f'font-family="{FONT}" role="img" aria-label="{sum(counts):,} commits and contributions in the last year">',
        f'<rect x=".5" y=".5" width="839" height="329" rx="12" fill="{c["bg"]}" stroke="{c["line"]}"/>',
        text(28, 66, 44, f"{sum(counts):,}", "ink", 600),
        text(28, 90, 14, "commits and contributions, last year"),
    ]
    for i, (value, label) in enumerate(tiles):
        x = 308 + i * 130
        out += [text(x, 60, 22, value, "ink", 600), text(x, 82, 12, label)]

    left, right, base, height = 28, 812, 284, 130
    step = (right - left) / len(shown)
    out.append(text(left, 128, 12, "Per week"))
    out.append(f'<path d="M{left} {base + .5}H{right}" stroke="{c["line"]}"/>')
    x = left + 76
    for key, value, label in (("bar", sum(github), "counted by GitHub"),
                              ("extra", sum(extra), "commits GitHub could not link to this account")):
        out.append(f'<rect x="{x}" y="118" width="10" height="10" rx="2" fill="{c[key]}"/>')
        out.append(text(x + 16, 128, 12, f"{value:,} {label}"))
        x += 180
    month = None
    peak = max(range(len(shown)), key=lambda i: shown[i][1])
    for i, (start, count) in enumerate(shown):
        x, w = left + i * step + 4, step - 8
        h = height * count / top
        if count:
            low = height * counted[i][1] / top
            high = h - low
            if low and high > 3:
                out.append(bar(x, base, w, low, c["bar"], False))
                out.append(bar(x, base - low - 2, w, high - 2, c["extra"], True))
            else:
                out.append(bar(x, base, w, max(h, 2), c["bar" if low >= high else "extra"], True))
        if i in (peak, len(shown) - 1) and count:
            out.append(text(x + w / 2, base - h - 7, 12, f"{count:,}", "ink", 600, "middle"))
        if start.month != month and i < len(shown) - 1:
            if month is not None or start.day <= 7:
                out.append(text(x, 306, 12, f"{start:%b}"))
            month = start.month
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("login")
    parser.add_argument("--calendar", help="JSON file of date to count, instead of the API")
    args = parser.parse_args()
    days = json.loads(pathlib.Path(args.calendar).read_text()) if args.calendar else fetch_days(args.login)
    root = pathlib.Path(__file__).resolve().parent.parent
    unlinked = json.loads((root / "data" / "unlinked_commits.json").read_text())
    assets = root / "assets"
    assets.mkdir(exist_ok=True)
    for theme in THEMES:
        (assets / f"activity-{theme}.svg").write_text(draw(days, unlinked, theme))


if __name__ == "__main__":
    main()
