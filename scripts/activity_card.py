"""Draws the activity cards in assets/ from the public GitHub contribution calendar.

Only daily totals are read, so no repository name can reach the image.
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
    "light": {"bg": "#ffffff", "line": "#d1d9e0", "ink": "#1f2328", "muted": "#59636e", "bar": "#1f883d"},
    "dark": {"bg": "#0d1117", "line": "#3d444d", "ink": "#f0f6fc", "muted": "#9198a1", "bar": "#2ea043"},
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


def draw(days, theme):
    c = THEMES[theme]
    dates = [dt.date.fromisoformat(d) for d in sorted(days)]
    counts = [days[d.isoformat()] for d in dates]
    best = max(range(len(counts)), key=counts.__getitem__)
    streak = current_streak(counts)

    # GitHub's weeks start on Sunday.
    weeks = {}
    for date, count in zip(dates, counts):
        start = date - dt.timedelta(days=(date.weekday() + 1) % 7)
        weeks[start] = weeks.get(start, 0) + count
    shown = sorted(weeks.items())[-WEEKS:]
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
        f'font-family="{FONT}" role="img" aria-label="{sum(counts):,} contributions in the last year">',
        f'<rect x=".5" y=".5" width="839" height="329" rx="12" fill="{c["bg"]}" stroke="{c["line"]}"/>',
        text(28, 66, 44, f"{sum(counts):,}", "ink", 600),
        text(28, 90, 14, "contributions in the last year"),
    ]
    for i, (value, label) in enumerate(tiles):
        x = 308 + i * 130
        out += [text(x, 60, 22, value, "ink", 600), text(x, 82, 12, label)]

    left, right, base, height = 28, 812, 284, 130
    step = (right - left) / len(shown)
    out.append(text(left, 128, 12, "Contributions per week"))
    out.append(f'<path d="M{left} {base + .5}H{right}" stroke="{c["line"]}"/>')
    month = None
    peak = max(range(len(shown)), key=lambda i: shown[i][1])
    for i, (start, count) in enumerate(shown):
        x, w = left + i * step + 4, step - 8
        h = height * count / top
        if count:
            h = max(h, 2)
            r = min(4, h)
            out.append(f'<path fill="{c["bar"]}" d="M{x:.1f} {base}v{-(h - r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}'
                       f'h{w - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{h - r:.1f}z"/>')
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
    assets = pathlib.Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    for theme in THEMES:
        (assets / f"activity-{theme}.svg").write_text(draw(days, theme))


if __name__ == "__main__":
    main()
