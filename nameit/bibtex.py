"""Export what NameIt found as BibTeX entries (``--bib refs.bib``).

An existing .bib file is never overwritten: entries are appended, and a paper whose DOI or
citation key is already in the file is left out (a key clash with a different paper gets a suffix a, b, ...).
"""
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple

from nameit.models.data_models import Publication

_STOPWORDS = {"the", "a", "an", "of", "on", "in", "and", "for", "with", "to", "from", "towards", "toward", "how", "why"}
_LATEX_ESCAPES = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "~": r"\textasciitilde{}",
                  "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}
_KEY_IN_FILE = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")
_DOI_IN_FILE = re.compile(r"\bdoi\s*=\s*[{\"]\s*([^}\"]+?)\s*[}\"]", re.IGNORECASE)


@dataclass(frozen=True)
class BibResult:
    written: int
    skipped_existing: int
    path: Path


def escape(text: str) -> str:
    """Make free text safe inside a BibTeX field: escape specials, drop unbalanced braces."""
    text = text.replace("{", "").replace("}", "")
    return "".join(_LATEX_ESCAPES.get(ch, ch) for ch in " ".join(text.split()))


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def citation_key(pub: Publication) -> str:
    """'abril2016marketing': first author's family name + year + first meaningful title word."""
    first = pub.authors_full[0].split(",")[0] if pub.authors_full else re.split(r"\s+and\s+|\s+et al", pub.authors)[0]
    family = re.sub(r"[^a-z]", "", _ascii(first).casefold()) or "anon"
    word = next((w for w in re.findall(r"[a-z]{3,}", _ascii(pub.title).casefold()) if w not in _STOPWORDS), "")
    return f"{family}{pub.year}{word}"


def _author_field(pub: Publication) -> str:
    if pub.authors_full:
        return " and ".join(pub.authors_full)
    return pub.authors.replace(" et al.", "").replace(" and ", " and ")  # family names only: best we have


def entry_for(pub: Publication, key: str, file: Optional[Path] = None) -> str:
    known_journal = not pub.publication.startswith("Unknown ")
    kind = "article" if known_journal else "misc"
    fields: List[Tuple[str, str]] = [("author", escape(_author_field(pub))),
                                     ("title", "{" + escape(pub.title) + "}"),   # extra braces keep the capitalisation
                                     ("year", str(pub.year))]
    if known_journal:
        fields.append(("journal", escape(pub.publication)))
    pages = re.sub(r"(?<!-)-(?!-)", "--", pub.pages) if pub.pages else None   # 12-19 -> 12--19
    for name, value in (("volume", pub.volume), ("number", pub.issue), ("pages", pages)):
        if value:
            fields.append((name, escape(value)))
    if not pub.publisher.startswith("Unknown "):
        fields.append(("publisher", escape(pub.publisher)))
    if pub.doi:
        fields.append(("doi", pub.doi))
    if file:
        fields.append(("file", str(file)))
    body = ",\n".join(f"  {name} = {{{value}}}" for name, value in fields)
    return f"@{kind}{{{key},\n{body}\n}}\n"


def _existing(path: Path) -> Tuple[Set[str], Set[str]]:
    if not path.exists():
        return set(), set()
    text = path.read_text(encoding="utf-8", errors="replace")
    return set(_KEY_IN_FILE.findall(text)), {d.casefold() for d in _DOI_IN_FILE.findall(text)}


def write_bib(path: Path, items: Iterable[Tuple[Publication, Optional[Path]]]) -> BibResult:
    """Append entries for (publication, pdf path) pairs to `path`, creating it when needed."""
    keys, dois = _existing(path)
    entries: List[str] = []
    skipped = 0
    for pub, pdf in items:
        if pub.doi and pub.doi.casefold() in dois:
            skipped += 1
            continue
        base = citation_key(pub)
        key, suffix = base, 0
        while key in keys:
            suffix += 1
            key = base + chr(ord("a") + suffix - 1) if suffix <= 26 else f"{base}{suffix}"
        keys.add(key)
        if pub.doi:
            dois.add(pub.doi.casefold())
        entries.append(entry_for(pub, key, pdf))
    if entries:
        existing_text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        separator = "" if not existing_text.strip() else ("\n" if existing_text.endswith("\n") else "\n\n")
        with path.open("a", encoding="utf-8") as handle:
            handle.write(separator + "\n".join(entries))
    return BibResult(len(entries), skipped, path)
