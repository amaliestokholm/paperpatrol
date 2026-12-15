"""
This script writes a html blog post about a specific paper, written for isimba.dk
"""

import argparse
from pathlib import Path
import re
from app import arxiv_urlopen

from requests_html import HTMLSession

PROJECT_DIR = Path(__file__).resolve().parent
BLOGPOST_DIR = PROJECT_DIR / "blogposts"


def _replace_math_delimiters(text):
    # Convert paired dollar math markers to the delimiters used by the blog.
    parts = text.split("$")
    if len(parts) == 1:
        return text

    converted = []
    for index, part in enumerate(parts):
        if index == 0:
            converted.append(part)
        elif index % 2:
            converted.append(r"\([mathjax]" + part)
        else:
            converted.append(r"\)" + part)
    if len(parts) % 2 == 0:
        # Unmatched final opening marker: retain it rather than inventing a close.
        converted[-1] += "$"
    return "".join(converted)


def main(arxivid, output_dir=None):
    # Fetch an arXiv abstravct page and write a blog post HTML draft.
    arxivlink = "https://arxiv.org/abs/" + str(arxivid)

    with arxiv_urlopen(arxivlink) as response:
        html_text = response.read().decode("utf-8", errors="replace")

    # arxiv.org pages start with XML encoding declaration,
    # and requests_html does not like that. Remove the encoding declaration.
    html_text = re.sub(r"^<\?xml.*?\?>", "", html_text)
    page = HTML(html=html_text, url=arxivlink)

    title_nodes = page.find("#abs > h1")
    if not title_nodes:
        raise ValueError(f"Could not find the title on {arxivlink}")
    title = title_nodes[0].text.replace("Title:", "").strip()

    metadata = {}
    for row in page.find("#abs > div.metatable > table > tr"):
        cells = row.find("td")
        if len(cells) >= 2:
            metadata[cells[0].text.strip()] = cells[1].text.strip()

    pub = metadata.get("Comments:", "")
    doi_value = metadata.get("DOI:")
    doi = "https://dx.doi.org/" + doi_value if doi_value else arxivlink

    abstract_nodes = page.find("#abs > blockquote")
    if not abstract_nodes:
        raise ValueError(f"Could not find the abstract on {arxivlink}")
    abstract = abstract_nodes[0].text.replace("Abstract: ", "", 1)
    # Fix in-line math with MathJax by replacing $ with \(\).
    abstract = _replace_math_delimiters(abstract)

    author_nodes = page.find("#abs > div.authors")
    if not author_nodes:
        raise ValueError(f"Could not find the author list on {arxivlink}")
    author_links = author_nodes[0].find("a")
    authors = ", ".join(
        '<a href="https://arxiv.org{href}">{name}</a>'.format(
            href="".join(author.attrs.get("href", "").split()),
            name=author.text.replace(",", ""),
        )
        for author in author_links
    )

    template = """<p style="text-align: justify;">{authors}</p>
    <p style="text-align: left;">
    <strong><a class="link" href="{doi}"= target="_blank" rel="ContributionToJournal noopener">{title}</a>
    </strong> <a class="link" href="{arxiv}"= target="_blank" rel="ContributionToJournal noopener">See arXiv version</a>
    <em>{pub}</em>
    </p>
    <p style="text-align: justify;"><!--more--></p>

    <p></p>
    <h3 style="text-align: justify;"><strong>Abstract</strong></h3>
    <p style="text-align: justify;">{abstract}</p>
    """
    blogtext = template.format(
        authors=authors,
        doi=doi,
        title=title,
        pub=pub,
        arxiv=arxivlink,
        abstract=abstract,
    )
    print(blogtext)

    destination_dir = Path(output_dir) if output_dir else BLOGPOST_DIR
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / f"{arxivid}.txt"
    destination.write_text(blogtext, encoding="utf-8")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arxivid")
    main(parser.parse_args().arxivid)
