"""
dailyarxiv is script handling commandline commands.
This generates the daily one-page summaries.
It can also generate wordpress blog posts for specific papers.
"""

import argparse
from pathlib import Path

import arxivposts
import paperpatrol

blog_workplaces = [
    "sac",
]
project_dir = Path(__file__).resolve().parent


def parse_arguments(argv=None):
    parser = argparse.ArgumentParser(description="Check arXiv for group papers.")
    parser.add_argument(
        "-d", "--date", help="Specific date in dd/mm/yy format", default="today"
    )
    parser.add_argument("-s", "--since", help="Catch-up since date in dd/mm/yy format")
    parser.add_argument("-i", "--identifier", help="Specific arXiv ID, e.g. 2108.11780")
    parser.add_argument(
        "-p",
        "--place",
        default="birmingham",
        help="Institution key",
    )
    return parser.parse_args(argv)


def run_paperpatrol(place, date, since=None, identifier=None):
    print(
        f"\nChecking arXiv for {place.capitalize()} (Date: {date}, Since: {since or 'N/A'})"
    )

    return paperpatrol.main(
        workplaceidstr=place,
        template=paperpatrol.dailyTemplate(),
        options=dict(date=date, since=since, identifier=identifier),
    )


def load_group_names(group_file):
    # Read group member surnames, ignoring blank lines and comments.
    names = set()
    with open(group_file, encoding="utf-8") as source:
        for line in source:
            line = line.strip()
            if line and not line.startswith("#"):
                names.update(line.replace(",", "").split())
    return names


def add_blogposts(non_issues, research_group_file="isimbagroup.txt"):
    if not non_issues:
        print("\nNo papers today.")
        return

    print("\nScience! Print the papers and show the world!")
    try:
        research_group = load_group_names(research_group_file)
    except Exception as e:
        print(f"Could not read {research_group_file}: {e}")
        return

    for paper_id, author_text in non_issues:
        if not any(
            surname in research_group
            for surname in author_text.replace(",", "").split()
        ):
            continue
        print(f"{author_text} is in paper {paper_id}")
        try:
            arxivposts.main(paper_id)
        except Exception as error:
            print(f"Could not create blog post for {paper_id}: {error}")


def main(argv=None):
    args = parse_arguments(argv)
    place = args.place.lower()
    successful_papers = run_paperpatrol(
        place=place,
        date=args.date,
        since=args.since,
        identifier=args.identifier,
    )

    if place in blog_workplaces:
        add_blogposts(successful_papers)
    else:
        print(
            f"\\nDone for {place.capitalize()} — "
            f"{len(successful_papers)} papers found."
        )
    return successful_papers


if __name__ == "__main__":
    main()
