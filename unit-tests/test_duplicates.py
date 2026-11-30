"""Duplicate detection: same paper in several files, and names already taken on disk."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pymupdf

from nameit import api, cli
from nameit.models.data_models import Publication

SAMPLE = Path(__file__).resolve().parent.parent / "test-data" / "s40537-014-0007-7.pdf"
OTHER = Path(__file__).resolve().parent.parent / "test-data" / "ecis-2025.pdf"


def pub(title="Same Paper", doi="10.1/x", authors="Smith"):
    return Publication(authors, 2020, title, "Journal of Tests", "Elsevier", doi=doi)


class DupCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def put(self, name, source=SAMPLE):
        shutil.copy(source, self.tmp / name)
        return self.tmp / name

    def plan(self, extractor, **kw):
        with mock.patch.dict(api.EXTRACTORS, {"layout": extractor}):
            return api.plan_rename(self.tmp, methods=("layout",), **kw)


class TestDuplicatesInOneRun(DupCase):
    def test_identical_copies_are_flagged_and_still_renamed_by_default(self):
        self.put("a.pdf"), self.put("b.pdf")
        first, second = self.plan(lambda f: pub())
        self.assertIsNone(first.duplicate_of)
        self.assertEqual((second.duplicate_of, second.identical, second.status), (first.source, True, "rename"))
        self.assertTrue(second.target.name.endswith("(1).pdf"))      # old behaviour: nothing lost

    def test_skip_identical_keeps_only_the_first(self):
        self.put("a.pdf"), self.put("b.pdf")
        first, second = self.plan(lambda f: pub(), skip_identical=True)
        self.assertEqual((first.status, second.status), ("rename", "skipped"))
        self.assertEqual(second.reason, "identical copy of a.pdf")
        self.assertIsNone(second.target)

    def test_different_file_of_the_same_paper_is_flagged_but_never_skipped(self):
        self.put("a.pdf"), self.put("b.pdf", OTHER)                   # same DOI claimed, different bytes
        first, second = self.plan(lambda f: pub(), skip_identical=True)
        self.assertEqual((second.duplicate_of, second.identical, second.status), (first.source, False, "rename"))

    def test_same_paper_without_doi_is_recognised_by_author_year_title(self):
        self.put("a.pdf"), self.put("b.pdf")
        plans = self.plan(lambda f: pub(doi=None))
        self.assertEqual(plans[1].duplicate_of, plans[0].source)

    def test_different_papers_are_not_duplicates(self):
        self.put("a.pdf"), self.put("b.pdf")
        titles = iter(["One Paper", "Another Paper"])
        plans = self.plan(lambda f: pub(title=next(titles), doi=None))
        self.assertTrue(all(p.duplicate_of is None for p in plans))


class TestNameAlreadyOnDisk(DupCase):
    def test_existing_identical_file_with_the_target_name(self):
        existing = self.put("Smith (2020). Same Paper. Journal of Tests. Elsevier.pdf")
        new = self.put("download.pdf")
        plans = self.plan(lambda f: pub(doi=None), skip_identical=True)
        item = next(p for p in plans if p.source == new)
        self.assertEqual((item.duplicate_of, item.identical, item.status), (existing, True, "skipped"))

    def test_existing_different_file_is_flagged_not_skipped(self):
        existing = self.put("Smith (2020). Same Paper. Journal of Tests. Elsevier.pdf", OTHER)
        new = self.put("download.pdf")
        plans = self.plan(lambda f: pub(doi=None), skip_identical=True)
        item = next(p for p in plans if p.source == new)
        self.assertEqual((item.duplicate_of, item.identical, item.status), (existing, False, "rename"))


class TestFileDigest(DupCase):
    def test_digest_compares_bytes(self):
        a, b, c = self.put("a.pdf"), self.put("b.pdf"), self.put("c.pdf", OTHER)
        self.assertEqual(api.file_digest(a), api.file_digest(b))
        self.assertNotEqual(api.file_digest(a), api.file_digest(c))
        self.assertFalse(api._same_bytes(a, self.tmp / "missing.pdf"))


class TestCli(DupCase):
    def run_cli(self, *args):
        with mock.patch.object(cli, "is_there_internet_access", return_value=False), cli.console.capture() as out:
            code = cli.main([*args, str(self.tmp)])
        return code, out.get()

    def test_warning_is_printed_with_hint(self):
        self.put("a.pdf"), self.put("b.pdf")
        code, text = self.run_cli("-l", "-d")
        self.assertEqual(code, 0)
        self.assertIn("identical copy of a.pdf", text)
        self.assertIn("--skip-duplicates", text)

    def test_skip_duplicates_leaves_the_copy_untouched(self):
        self.put("a.pdf"), self.put("b.pdf")
        code, text = self.run_cli("-l", "--skip-duplicates")
        self.assertEqual(code, 0)
        names = sorted(p.name for p in self.tmp.glob("*.pdf"))
        self.assertEqual(len(names), 2)
        self.assertIn("b.pdf", names)                                 # the copy kept its name
        self.assertTrue(any(n.startswith("Najafabadi") for n in names))
        self.assertNotIn("Use --skip-duplicates", text)


if __name__ == "__main__":
    unittest.main()
