"""BibTeX export (--bib)."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nameit import api, bibtex, cli
from nameit.consensus import Candidate, decide
from nameit.crossref import validate_crossref_returned_meta_data
from nameit.models.data_models import Publication

SAMPLE = Path(__file__).resolve().parent.parent / "test-data" / "s40537-014-0007-7.pdf"

RECORD = {"message": {
    "author": [{"given": "Ada", "family": "Lovelace"}, {"given": "Alan M.", "family": "Turing"},
               {"given": "Grace", "family": "Hopper"}],
    "issued": {"date-parts": [[2019]]}, "title": ["On the Analytical Engine: a study"],
    "container-title": ["Journal of Machines"], "publisher": "Elsevier BV", "DOI": "10.1016/j.jm.2019.01.002",
    "volume": "7", "issue": "2", "page": "12-19"}}


def pub(**kw):
    base = dict(authors="Lovelace et al.", year=2019, title="On the Analytical Engine", publication="Journal of Machines",
                publisher="Elsevier", doi="10.1016/j.jm.2019.01.002",
                authors_full=("Lovelace, Ada", "Turing, Alan M."))
    base.update(kw)
    return Publication(**base)


class TestEntry(unittest.TestCase):
    def test_crossref_record_gives_a_complete_entry(self):
        entry = bibtex.entry_for(validate_crossref_returned_meta_data(RECORD), "key1")
        self.assertTrue(entry.startswith("@article{key1,"))
        for line in ("author = {Lovelace, Ada and Turing, Alan M. and Hopper, Grace}",
                     "title = {{On the Analytical Engine: a study}}", "year = {2019}", "volume = {7}",
                     "number = {2}", "pages = {12--19}", "doi = {10.1016/j.jm.2019.01.002}"):
            self.assertIn(line, entry)

    def test_unknown_journal_makes_a_misc_without_journal_or_publisher(self):
        entry = bibtex.entry_for(pub(publication="Unknown publication", publisher="Unknown publisher"), "k")
        self.assertTrue(entry.startswith("@misc{k,"))
        self.assertNotIn("journal", entry)
        self.assertNotIn("publisher", entry)

    def test_without_full_names_family_names_are_used(self):
        entry = bibtex.entry_for(pub(authors="Smith and Jones", authors_full=()), "k")
        self.assertIn("author = {Smith and Jones}", entry)

    def test_special_characters_are_escaped_and_braces_removed(self):
        entry = bibtex.entry_for(pub(title="R&D at 50% of {cost}: a_b #1 ~ ^"), "k")
        self.assertIn(r"R\&D at 50\% of cost: a\_b \#1 \textasciitilde{} \textasciicircum{}", entry)

    def test_file_field(self):
        self.assertIn("file = {/x/y.pdf}", bibtex.entry_for(pub(), "k", Path("/x/y.pdf")))


class TestKeys(unittest.TestCase):
    def test_key_from_family_year_and_first_meaningful_word(self):
        self.assertEqual(bibtex.citation_key(pub(title="The Past of Data")), "lovelace2019past")
        self.assertEqual(bibtex.citation_key(pub(authors_full=("Rodriguez-Cánovas, Belén",))), "rodriguezcanovas2019analytical")
        self.assertEqual(bibtex.citation_key(pub(authors_full=(), authors="Smith and Jones")), "smith2019analytical")
        self.assertEqual(bibtex.citation_key(pub(authors_full=(), authors="", title="A of")), "anon2019")


class TestWriteBib(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bib = self.tmp / "refs.bib"

    def test_creates_file_and_dedupes_by_doi_within_a_run(self):
        result = bibtex.write_bib(self.bib, [(pub(), None), (pub(), None), (pub(doi="10.1/other", title="Other"), None)])
        self.assertEqual((result.written, result.skipped_existing), (2, 1))
        self.assertEqual(self.bib.read_text().count("@article"), 2)

    def test_existing_file_is_appended_to_never_overwritten(self):
        self.bib.write_text("@book{mine,\n  title = {Keep me}\n}")
        bibtex.write_bib(self.bib, [(pub(), None)])
        text = self.bib.read_text()
        self.assertTrue(text.startswith("@book{mine,"))
        self.assertIn("Keep me", text)
        self.assertIn("@article{lovelace2019analytical", text)

    def test_second_run_adds_nothing(self):
        bibtex.write_bib(self.bib, [(pub(), None)])
        before = self.bib.read_text()
        result = bibtex.write_bib(self.bib, [(pub(doi="10.1016/J.JM.2019.01.002"), None)])   # DOI compare ignores case
        self.assertEqual((result.written, result.skipped_existing), (0, 1))
        self.assertEqual(self.bib.read_text(), before)

    def test_key_clash_with_a_different_paper_gets_a_suffix(self):
        self.bib.write_text("@article{lovelace2019analytical,\n  doi = {10.1/else}\n}\n")
        bibtex.write_bib(self.bib, [(pub(), None)])
        self.assertIn("@article{lovelace2019analyticala,", self.bib.read_text())


class TestDataFlow(unittest.TestCase):
    def test_extras_do_not_change_equality(self):
        self.assertEqual(pub(doi="10.1/a"), pub(doi="10.1/b", authors_full=()))

    def test_vote_fills_missing_extras_from_agreeing_methods(self):
        thin = Publication("Lovelace", 2019, "On the Analytical Engine", "Journal of Machines", "Elsevier")
        decision = decide([Candidate("crossref", thin), Candidate("layout", pub())])
        self.assertEqual(decision.publication.doi, "10.1016/j.jm.2019.01.002")
        self.assertEqual(len(decision.publication.authors_full), 2)

    def test_plans_carry_the_publication(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        shutil.copy(SAMPLE, tmp / "p.pdf")
        plan = api.plan_rename(tmp, methods=("layout",))[0]
        self.assertEqual(plan.publication.title, "Deep learning applications and challenges in big data analytics")
        self.assertEqual(plan.publication.authors_full[0], "Najafabadi, Maryam M")


class TestCliBib(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        shutil.copy(SAMPLE, self.tmp / "p.pdf")
        self.bib = self.tmp / "out" / "refs.bib"
        self.bib.parent.mkdir()

    def run_cli(self, *args):
        with mock.patch.object(cli, "is_there_internet_access", return_value=False):
            return cli.main([*args, "--bib", str(self.bib), str(self.tmp / "p.pdf")])

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_cli("-l", "-d"), 0)
        self.assertFalse(self.bib.exists())
        self.assertTrue((self.tmp / "p.pdf").exists())

    def test_rename_and_export_then_rerun_is_idempotent(self):
        self.assertEqual(self.run_cli("-l"), 0)
        text = self.bib.read_text()
        self.assertIn("@article{najafabadi2015deep", text)
        renamed = next(self.tmp.glob("Najafabadi*.pdf"))
        self.assertIn(renamed.name, text)                      # file field points at the new name
        with mock.patch.object(cli, "is_there_internet_access", return_value=False):
            cli.main(["-l", "--bib", str(self.bib), str(renamed)])
        self.assertEqual(self.bib.read_text().count("@article"), 1)

    def test_unwritable_bib_is_reported_not_a_crash(self):
        self.bib = self.tmp / "no-such-dir" / "refs.bib"
        self.assertEqual(self.run_cli("-l"), 0)               # the renames still happened
        self.assertTrue(any(self.tmp.glob("Najafabadi*.pdf")))


if __name__ == "__main__":
    unittest.main()
