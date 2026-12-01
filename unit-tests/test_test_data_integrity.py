"""The PDFs in test-data may be renamed or moved within it, but their content must not change.

Files are compared by SHA-256 checksum, so names are ignored. After deliberately adding,
replacing or removing a test PDF, update test-data-checksums.sha256 (the names in it are
only labels for failure messages). To get the line for a new file: sha256sum <file>
"""
import hashlib
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
TEST_DATA = TESTS.parent / "test-data"
MANIFEST = TESTS / "test-data-checksums.sha256"


def expected_checksums():
    """Map each checksum in the manifest to the original file name."""
    lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    return dict(line.split("  ", 1) for line in lines if line.strip())


def actual_checksums():
    """Map each checksum found under test-data to the files that have it."""
    found = {}
    for path in sorted(TEST_DATA.rglob("*")):
        if path.is_file() and path.suffix.lower() == ".pdf":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            found.setdefault(digest, []).append(str(path.relative_to(TEST_DATA)))
    return found


class TestDataIntegrity(unittest.TestCase):
    def test_no_original_pdf_is_changed_or_removed(self):
        found = actual_checksums()
        missing = [name for digest, name in expected_checksums().items() if digest not in found]
        self.assertEqual(missing, [], "These test PDFs were changed or removed (renaming is fine)")

    def test_no_pdf_has_unlisted_content(self):
        expected = expected_checksums()
        unknown = [name for digest, names in actual_checksums().items()
                   if digest not in expected for name in names]
        self.assertEqual(unknown, [], f"Edited or new PDFs; if intentional, update {MANIFEST.name}")


if __name__ == "__main__":
    unittest.main()
