"""
This sciprt handles
"""
import os
import re
import time
from datetime import datetime
from typing import TypedDict, Any

from app import (
    ExportPDFLatexTemplate,
    DocumentSource,
    raise_or_warn,
    color_print,
    get_coworker,
    filter_papers,
    ArXivPaper,
    highlight_papers,
    running_options,
    get_new_papers,
    get_catchup_papers,
    check_required_words,
    check_date,
    make_qrcode,
    compile_template_with_aux_from_source,
    compile_template_without_source,
)
import institutes
import shutil

__ROOT__ = os.path.abspath(".")
outputdir = os.path.join(__ROOT__, "toprint")
tmpdir = os.path.join(__ROOT__, "tmp")
template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates", "daily.tpl")

os.makedirs(outputdir, exist_ok=True)
os.makedirs(tmpdir, exist_ok=True)

def load_template() -> str:
    with open(template_path, "r", encoding="utf-8") as template_file:
        return template_file.read()


def normalize_date(date_str: str | None) -> str | None:
    if not date_str or date_str in ("None", "today"):
        return date_str
    try:
        return datetime.strptime(date_str, "%d/%m/%y").strftime("%Y-%m-%d")
    except Exception:
        # Assume already in correct format
        return date_str


def _surname(name: str) -> str:
    name = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " ", str(name))
    tokens = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:[-'][A-Za-zÀ-ÖØ-öø-ÿ]+)*", name)
    return tokens[-1].casefold() if tokens else ""


def _authors_matching_names(authors, names):
    """
    Return author strings whose surname matches one of the configured names.
    """
    surnames = {_surname(name) for name in names if _surname(name)}
    found = []
    for author in authors or []:
        if _surname(author) in surnames and author not in found:
            found.append(author)
    return found


def _as_author_list(authors):
    if authors is None:
        return []
    if isinstance(authors, str):
        return [authors.strip()] if authors.strip() else []
    return [str(author).strip() for author in authors if str(author).strip()]


def format_author_highlights(authors, coworker_authors=(), alumni_authors=()):
    """i
    Format the short author line, giving coworkers precedence over alumni.
    """
    authors = _as_author_list(authors)
    if not authors:
        return ""

    coworker_surnames = {_surname(name) for name in coworker_authors if _surname(name)}
    alumni_surnames = {_surname(name) for name in alumni_authors if _surname(name)}
    alumni_surnames -= coworker_surnames

    def render(author):
        surname = _surname(author)
        if surname and surname in coworker_surnames:
            return r"\hl{" + author + "}"
        if surname and surname in alumni_surnames:
            return r"\alumni{" + author + "}"
        return author

    result = render(authors[0])
    if len(authors) > 1:
        result += ", et al."

    included = [
        render(author)
        for author in authors[1:]
        if _surname(author) in coworker_surnames | alumni_surnames
    ]
    if included:
        result += "; incl. " + ", ".join(included)
    return result


def assign_alumni_matches(papers, alumni_names, coworker_names=None):
    """
    Annotate alumni only on papers already selected by a coworker match.
    """
    for paper in papers:
        if coworker_names is None:
            coworker_authors = list(getattr(paper, "highlight_authors", []) or [])
        else:
            coworker_authors = _authors_matching_names(
                getattr(paper, "_authors", []), coworker_names
            )
        coworker_surnames = {_surname(author) for author in coworker_authors}
        if not coworker_surnames:
            paper.alumni_highlight_authors = []
            continue
        alumni_authors = _authors_matching_names(
            getattr(paper, "_authors", []), alumni_names
        )
        paper.alumni_highlight_authors = [
            author for author in alumni_authors
            if _surname(author) not in coworker_surnames
        ]


def load_alumni_names(workplace_dir):
    """
    Load alumni names
    """
    alumni_path = os.path.join(workplace_dir, "alumni.txt")
    if not os.path.isfile(alumni_path):
        return []
    return get_coworker(alumni_path)


def fetch_papers(options: dict[str, Any], workplace_words: list[str]):
    identifier = options.get("identifier")
    since = normalize_date(options.get("since"))
    date = options.get("date", "today")

    if identifier:
        papers = [
            ArXivPaper(
                identifier=identifier.split(":")[-1],
                appearedon=check_date(date),
            )
        ]
        keep, matched_authors = highlight_papers(papers, options.get("coworker", []))
        return keep, matched_authors

    if since not in (None, "", "None", "today"):
        papers = get_catchup_papers(since=since, skip_replacements=True)
    else:
        papers = get_new_papers(skip_replacements=True, appearedon=check_date(date))

    return filter_papers(papers, options.get("coworker", []))


def compile_pdf_from_source(paper, source, template):
    identifier = paper.identifier.split(":")[-1]
    make_qrcode(identifier)
    outputname = source.outputname
    compile_template_with_aux_from_source(
        compiler=template.compiler,
        compiler_options=template.compiler_options,
        directory=tmpdir,
        fname=source.fname,
        outputname=outputname,
        data=template.apply_to_document(source),
    )
    name = os.path.basename(outputname.replace(".tex", ".pdf"))
    shutil.move(os.path.join(tmpdir, name), os.path.join(outputdir, f"{identifier}.pdf"))
    print(f"PDF generated: {identifier}.pdf")


def compile_pdf_only_paper(paper, template):
    identifier = paper.identifier.split(":")[-1]
    make_qrcode(identifier)
    outputname = os.path.join(tmpdir, "arxiver.tex")

    compile_template_without_source(
        compiler=template.compiler,
        compiler_options=template.compiler_options,
        directory=tmpdir,
        outputname=outputname,
        data=apply_pdfonly_template_to_document(paper),
    )
    name = os.path.basename(outputname.replace(".tex", ".pdf"))
    shutil.move(os.path.join(tmpdir, name), os.path.join(outputdir, f"{identifier}.pdf"))
    print(f"PDF (PDF-only): {identifier}.pdf")


def process_paper(paper, template, workplace_words, paper_request_test, debug=False):
    """
    Process a single paper and return success/failure status.
    """
    try:
        paper.get_abstract()
        source = paper.retrieve_document_source(tmpdir)
        if source is None:
            compile_pdf_only_paper(paper, template)
            return True, (paper.identifier, ", ".join(paper.highlight_authors))

        coworker_names = getattr(
            paper, "_coworker_names", getattr(paper, "highlight_authors", [])
        )
        alumni_names = getattr(
            paper, "_alumni_names", getattr(paper, "alumni_highlight_authors", [])
        )
        source.coworker_highlight_authors = _authors_matching_names(
            source.authors, coworker_names
        )
        source.alumni_highlight_authors = _authors_matching_names(
            source.authors, alumni_names
        )

        institute_test = check_required_words(source, workplace_words)
        if not institute_test and not paper_request_test:
            raise RuntimeError("Not an institute paper.")

        compile_pdf_from_source(paper, source, template)
        return True, (paper.identifier, ", ".join(paper.highlight_authors))

    except Exception as err:
        raise_or_warn(err, debug=debug)
        return False, (paper.identifier, ", ".join(paper.highlight_authors), str(err))


def apply_pdfonly_template_to_document(paper: ArXivPaper) -> str:
    if paper.appearedon in (None, "", "None"):
        date = paper.date or ""
    else:
        date = "Appeared on " + paper.appearedon

    # not sure if ArXivPaper always has abstract+authors at this point...
    abstract = paper.abstract
    authors = format_author_highlights(
            paper._authors,
    getattr(paper, "_coworker_names", getattr(paper, "highlight_authors", [])),
            getattr(
                paper,
                "_alumni_names",
                getattr(paper, "alumni_highlight_authors", []),
        ),
            )

    return apply_replacements(
        load_template(),
        {
            "macros": "",
            "identifier": paper.identifier,
            "title": paper.title,
            "authors": authors,
            "abstract": abstract,
            "file_figure_one": "PDFONLY",
            "figure_one": "",
            "caption_one": "",
            "figure_two": "",
            "caption_two": "",
            "figure_three": "",
            "caption_three": "",
            "comments": paper.comment.replace("\\ ", " "),
            "date": date,
        },
    )


class Replacements(TypedDict):
    macros: str
    identifier: str
    title: str
    authors: str
    abstract: str
    file_figure_one: str
    figure_one: str
    caption_one: str
    figure_two: str
    caption_two: str
    figure_three: str
    caption_three: str
    comments: str
    date: str


class dailyTemplate(ExportPDFLatexTemplate):
    """Template used at MPIA
    which shows 3 figures and adapt the layout depending of figure aspect ratios
    """

    compiler_options = " -interaction=errorstopmode "
    template = None

    def __init__(self):
        self.template = load_template()

    def short_authors(self, document):
        """How to return short version of author list

        Parameters
        ----------
        document: app.Document instance
            latex document

        returns
        -------
        short_authors: string
            representation of the authors
        """
        return format_author_highlights(
            document.authors,
            getattr(document, "coworker_highlight_authors", []),
            getattr(document, "alumni_highlight_authors", []),
        )

    def figure_to_latex(self, figure) -> tuple[str, str]:
        # How to include the figures
        fig = ""
        for fname in figure.files:
            # as latex parses these lines first, one must prevent latex to find
            # dots in figure filenames apart from the extension
            if "." in fname:
                rootname, extension = os.path.splitext(fname)
                fname = "{%s}%s" % (rootname, extension)
            fig += r"    \includegraphics[width=\maxwidth, height=\maxheight,keepaspectratio]{"
            fig += fname + "}%\n"
        if len(figure.files) > 1:
            fig = fig.replace(
                r"\maxwidth",
                "{0:0.1f}".format(0.9 * 1.0 / len(figure.files)) + r"\maxwidth",
            )
        caption = (
            r"""    \caption{Fig. """
            + str(figure._number)
            + """: """
            + str(figure.caption)
            + r"""}"""
        )
        return fig, caption

    def apply_to_document(self, document):
        """
        Fill the template

        Parameters
        ----------
        document: app.Document instance
            latex document

        Returns
        -------
        txt: string
            latex source of the final document
        """
        return apply_replacements(self.template, self.get_replacements(document))

    def get_replacements(self, document) -> Replacements:
        macros = document._macros
        title = document.title
        authors = self.short_authors(document)
        print("Template loaded:", template_path)
        print("Author line inserted:", repr(authors))
        print("Coworker matches:", getattr(document, "coworker_highlight_authors", []))
        print("Alumni matches:", getattr(document, "alumni_highlight_authors", []))
        abstract = document.abstract.replace(r"\n", " ")
        comments = document.comment or ""
        date = document.date
        if document._identifier is not None:
            identifier = r"\hl{{{0:s}}}".format(document._identifier) or "Abstract "
        else:
            identifier = "Abstract "

        figures = [self.figure_to_latex(f) for f in self.select_figures(document, N=3)]
        if len(figures) >= 1:
            f1, c1 = figures[0]
            f1 = f1.replace(r"\\", "")
        else:
            f1, c1 = "", ""
        if len(figures) >= 2:
            f2, c2 = figures[1]
            f2 = f2.replace(r"\\", "")
        else:
            f2, c2 = "", ""
        if len(figures) >= 3:
            f3, c3 = figures[2]
            f3 = f3.replace(r"\\", "")
        else:
            f3, c3 = "", ""

        file_figure_one = f1.replace(
            r"[width=\maxwidth, height=\maxheight,keepaspectratio]", ""
        )

        return {
            "macros": macros,
            "identifier": identifier,
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "file_figure_one": file_figure_one,
            "figure_one": f1,
            "caption_one": c1,
            "figure_two": f2,
            "caption_two": c2,
            "figure_three": f3,
            "caption_three": c3,
            "comments": comments,
            "date": date,
        }


def apply_replacements(template: str, replacements: Replacements) -> str:
    txt = template
    for search, replace in replacements.items():
        txt = txt.replace("<%s>" % search.upper(), replace)
    return txt


def main(workplaceidstr, template: ExportPDFLatexTemplate | None = None, options=None):
    # Main entry point for paper patrol.
    if template is None:
        template = ExportPDFLatexTemplate()
    if options is None:
        options = running_options()

    __DEBUG__ = options.get("debug", False)
    workplace = institutes.Institute(workplaceidstr)
    workplace_words = workplace.institute_words

    # Build coworker list
    hl_authors = options.get("hl_authors")
    if hl_authors:
        coworkers = [a.strip() for a in hl_authors.split(",")]
    else:
        coworker_file = options.get("coworker", os.path.join(workplace.institutedir, "coworker.txt"))
        coworkers = get_coworker(coworker_file)

    options["coworker"] = coworkers

    # Fetch papers
    alumni_names = load_alumni_names(workplace.institutedir)
    keep, matched_authors = fetch_papers(options, workplace_words)
    keep = list({k.identifier: k for k in keep}.values())  # deduplicate
    assign_alumni_matches(keep, alumni_names)

    issues, non_issues = [], []
    paper_request_test = options.get("identifier") not in (None, "", "None")

    print(f"Processing {len(keep)} papers...")

    for paper in keep:
        success, result = process_paper(paper, template, workplace_words, paper_request_test)
        (non_issues if success else issues).append(result)
        time.sleep(2)

    # Report results
    print("\nSummary ============================")
    if issues:
        print("Issues:")
        for issue in issues:
            color_print(f"[{issue[0]}] {issue[1]} \n{issue[2]}", "red")

    print("\nMatched Authors =====================")
    for name, author, pid in matched_authors:
        color_print(f"[{pid}] {name:10s} {author}", "green")

    print("\nCompiled Outputs ====================")
    for pid, author in non_issues:
        color_print(f"[{pid}] {author}", "cyan")

    print(f"\nDone — {len(non_issues)} papers successfully processed.\n")
    return non_issues

if __name__ == "__main__":
    main(workplaceidstr="bham", template=dailyTemplate())
