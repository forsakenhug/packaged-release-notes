import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("check_notes.py")
MEMBER = "demo-1.1.0/CHANGELOG.md"
GOOD = """# Changelog
## [1.1.0] - 2026-12-19
## [1.0.0] - 2026-12-18
[1.1.0]: https://example.test/project/compare/v1.0.0...v1.1.0
[1.0.0]: https://example.test/project/releases/tag/v1.0.0
"""


class PackagedTests(unittest.TestCase):
    def run_check(self, notes, *extra, member=MEMBER):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.crate"
            with tarfile.open(path, "w:gz") as arc:
                for name, body in [(member, notes), *extra]:
                    data = body.encode("utf-8")
                    entry = tarfile.TarInfo(name)
                    entry.size = len(data)
                    arc.addfile(entry, io.BytesIO(data))
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(path), "--member", MEMBER,
                 "--require", "1.0.0", "--require", "1.1.0"],
                capture_output=True, text=True, check=False,
            )

    def test_valid_packaged_notes(self):
        result = self.run_check(GOOD)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("contract satisfied", result.stdout)

    def test_checkout_like_notes_cannot_hide_a_stale_packaged_copy(self):
        result = self.run_check("## [1.0.0] - 2026-12-18\n", ("CHANGELOG.md", GOOD))
        self.assertEqual(result.returncode, 1)
        self.assertIn("required release 1.1.0 is missing", result.stdout)

    def test_duplicates_missing_invalid_date_and_self_compare(self):
        result = self.run_check(
            "## [1.0.0] - 2026-02-30\n## [v1.0.0] - 2026-02-01\n"
            "[1.0.0]: https://example.test/compare/v1.0.0...v1.0.0\n"
            "[v1.0.0]: https://example.test/tag/v1.0.0\n"
        )
        self.assertEqual(result.returncode, 1)
        for finding in ("line 1: release 1.0.0 has no valid ISO date",
                        "line 2: duplicate release 1.0.0",
                        "line 3: 1.0.0 compares the same ref",
                        "line 4: duplicate reference v1.0.0",
                        "required release 1.1.0 is missing"):
            self.assertIn(finding, result.stdout)

    def test_fenced_examples_are_not_releases(self):
        result = self.run_check(GOOD + "\n~~~markdown\n## [1.0.0] - \n~~~\n")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_missing_archive_member(self):
        result = self.run_check(GOOD, member="some-other/CHANGELOG.md")
        self.assertEqual(result.returncode, 2)
        self.assertIn("archive member not found", result.stderr)

    def test_duplicate_archive_member_is_ambiguous(self):
        result = self.run_check(GOOD, (MEMBER, GOOD))
        self.assertEqual(result.returncode, 2)
        self.assertIn("ambiguous archive member", result.stderr)


if __name__ == "__main__":
    unittest.main()

