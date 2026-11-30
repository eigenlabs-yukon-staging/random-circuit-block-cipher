"""Compile submission/paper.tex on the PaperOrchestra ICLR 2025 template and enforce the 2-page limit.

Used by the challenge workflow's paper job: it copies the challenge's own template files next to the
submitted paper.tex and references.bib in a fresh directory, compiles with Tectonic (no shell escape),
and fails unless the PDF exists and has at most MAX_PAGES pages. The PDF is written to the given output path.
Usage: python3 compile_paper.py <challenge root> <tectonic binary> <output pdf>
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

from pypdf import PdfReader

MAX_PAGES = 2
TEMPLATE = ["iclr2025_conference.sty", "iclr2025_conference.bst", "math_commands.tex", "fancyhdr.sty", "natbib.sty"]
REQUIRED_PREAMBLE = ["\\documentclass{article}", "\\usepackage{iclr2025_conference,times}", "\\input{math_commands.tex}"]


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


root, tectonic, out = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
sub = root / "submission"
paper = sub / "paper.tex"
if not paper.is_file():
    fail("submission/paper.tex is missing")
for f in sub.rglob("*"):
    if f.suffix in {".sty", ".cls", ".bst", ".clo"} or f.name in TEMPLATE:
        fail(f"submission/{f.relative_to(sub)}: template and style files come from the challenge, not the submission")
text = paper.read_text(encoding="utf-8")
for line in REQUIRED_PREAMBLE:
    if line not in text:
        fail(f"paper.tex must use the PaperOrchestra ICLR 2025 preamble line {line}")
with tempfile.TemporaryDirectory() as tmp:
    work = pathlib.Path(tmp)
    for name in TEMPLATE:
        shutil.copy(root / "paper-template" / name, work / name)
    shutil.copy(paper, work / "paper.tex")
    bib = sub / "references.bib"
    (work / "references.bib").write_text(bib.read_text(encoding="utf-8") if bib.is_file() else "", encoding="utf-8")
    run = subprocess.run([tectonic, "-X", "compile", "--untrusted", "paper.tex"], cwd=work,
                         capture_output=True, text=True, timeout=600)
    print(run.stdout[-4000:])
    print(run.stderr[-4000:])
    pdf = work / "paper.pdf"
    if run.returncode != 0 or not pdf.is_file():
        fail("paper.tex does not compile")
    pages = len(PdfReader(str(pdf)).pages)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(pdf, out)
    print(f"paper.pdf: {pages} page(s)")
    if pages > MAX_PAGES:
        fail(f"paper.pdf has {pages} pages; the limit is {MAX_PAGES}")
