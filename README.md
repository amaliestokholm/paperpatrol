# Paper Patrol
This script scans the arXiv-ph, matches with a list of specified authors and compiles 1-page summaries with figures for matched papers.

This also contains scripts to compile the 'automated' Wordpress blogposts

This repository was initially a fork of [arxiv\_on\_deck](https://mfouesneau.github.io/arxiv_on_deck_2/).


## Quick Start

Run from the repository root:

```bash
python3 dailyarxiv.py --help
python3 dailyarxiv.py
```


The default workplace is `birmingham`, and the default date is `today`.

```text
-d, --date DATE          Process papers for a date (dd/mm/yy); defaults to today
-s, --since DATE         Catch up from a date (dd/mm/yy)
-i, --identifier ID      Process one arXiv paper, e.g. 2108.11780
-p, --place PLACE        Workplace key; defaults to birmingham
-h, --help               Show help
```

Examples:

```bash
python3 dailyarxiv.py
python3 dailyarxiv.py --identifier 2108.11780
python3 dailyarxiv.py --date 15/12/26
python3 dailyarxiv.py --since 01/12/26 --place birmingham
```

## Setup

1. Install the Python packages listed in `requirements.txt` in your environment.
2. Install the system packages listed in `apt.txt` on a Debian/Ubuntu-based system. These include LaTeX tools used to compile the summaries. The installed TeX packages may need adjustment if papers or templates require additional packages.
3. Configure the workplace in `institutes.py` and create its coworker list under the corresponding `workplaces` directory.
4. Add one coworker surname per line to the relevant file, for example `workplaces/{workplace_alias}/coworker.txt`.
5. Run the script from the repository root so its templates and workplace files can be found.

The institute configuration also defines words used to identify papers associated with that workplace. Update those words in `institutes.py` when adding or changing a workplace.


## Repository layout

- `dailyarxiv.py`: command-line entry point; selects the workplace and starts the workflow.
- `paperpatrol.py`: finds matching papers, processes their sources, and generates PDF summaries.
- `app.py`: shared arXiv, parsing, author-matching, and document-generation functionality.
- `arxivposts.py`: creates HTML blog-post text for a single arXiv paper; used by the optional blog workflow.
- `institutes.py`: workplace aliases, directories, and institute-matching keywords.
- `requirements.txt`: Python package dependencies.
- `apt.txt`: system package dependencies, including LaTeX dependencies.
- `templates/`: LaTeX template files used to create summaries.
- `workplaces/`: workplace-specific coworker lists and configuration data.
- `toprint/`: generated PDF summaries.
- `tmp/`: temporary files used during source processing and compilation.
- `deprecated_tex`: older versions of journal latex templates, sometimes used by people in community.
- `htmlrequests`: tools for generating Wordpress blog posts from an arXiv entry.

Generated directories such as `tmp/` and `toprint/` may be created by the workflow and should not be treated as source code.
- `tmp/`: working directory with downloaded/generated LaTeX files
- `toprint/`: destination for the final one-page summaries


## Processing overview

1. Retrieve arXiv papers for the selected date, date range, or identifier.
2. Read paper metadata and filter against the configured coworker list.
3. Retrieve source files when available and inspect them for figures and captions.
4. Select figures marked with the Arxiver tag, for example `%@arxiver{fig1.pdf,fig4.png,fig15.eps}`, or select figures referenced in the paper text.
5. Fill the summary template and compile a PDF. If source files are unavailable, the workflow can produce a summary from the paper metadata alone.


## What is different from the Arxiver?
If you don't know the ArXiver, check it there: http://arxiver.moonhats.com/

The main difference comes from the additional content and output format.

Here is an overview of the steps the code does:
1. Get the list of new articles on arXiv.
2. Retrieve the information on each article including title, abstract, subjects.
3. Filter out all but selected authors (e.g., institute or group members)
4. Download the source, hunt for information in the paper source: figures, caption and labels
5. Generates a tex file with internal template with abstract, authors figures
   and captions. (takes care of compiling references from the original document)
6. Compile the document into pdf (figures are converted on the fly if necessary)


The figure selection remains simple in this version. It parses for the Arxiver
tag:
`%@arxiver{fig1.pdf,fig4.png,fig15.eps}`
or selects the most references figures throughout the text.


## Contributors
* Amalie Stokholm (@amaliestokholm)
* Mathias Rav (@mortable)

For the original `arxiv_on_deck`:
* Morgan Fouesneau (@mfouesneau)
* Iskren Y. Georviev (@iskren-y-g)
