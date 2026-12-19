import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).with_name("check_release_candidate.py")
VALID = "# Changes\n\n## Unreleased\n\n## 1.2.3 - 2020-02-29\n\n### Fixed\n\n- Fixed a bug.\n"

class CandidateTests(unittest.TestCase):
    def invoke(self, text, mode="tag", manifest=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            if text is not None:
                (root / "CHANGELOG.md").write_bytes(text.encode())
            (root / "package.json").write_text(json.dumps({"version": "1.2.3"} if manifest is None else manifest), encoding="utf-8")
            return subprocess.run([sys.executable, str(CLI), str(root / "package.json"),
                                   str(root / "CHANGELOG.md"), "--mode", mode],
                                  capture_output=True, text=True)

    def test_passes_lf_crlf_and_old_date(self):
        for text in (VALID, VALID.replace("\n", "\r\n")):
            with self.subTest(text=text):
                self.assertEqual(self.invoke(text).returncode, 0)

    def test_manual_skips_pending_notes(self):
        self.assertEqual(self.invoke(VALID.replace("## Unreleased", "## Unreleased\n\n- Pending."), "manual").returncode, 0)

    def test_tag_requires_empty_unreleased(self):
        result = self.invoke(VALID.replace("## Unreleased", "## Unreleased\n\n- Pending."))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unreleased must be empty", result.stderr)

    def test_absent_unreleased(self):
        result = self.invoke(VALID.replace("## Unreleased\n", ""))
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected first section", result.stderr)

    def test_wrong_version(self):
        result = self.invoke(VALID.replace("1.2.3", "1.2.2"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("found 1.2.2, expected 1.2.3", result.stderr)

    def test_invalid_calendar_date(self):
        result = self.invoke(VALID.replace("2020-02-29", "2021-02-29"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("valid ISO date", result.stderr)

    def test_comments_headings_and_reference_definitions_are_not_notes(self):
        for empty in ("", "<!-- comment -->\n", "### Fixed\n", "[other]: https://example.test\n"):
            with self.subTest(empty=empty):
                result = self.invoke(VALID.replace("### Fixed\n\n- Fixed a bug.\n", empty)
                                     + "\n## 1.2.2 - 2020-02-28\n\n- An older note.\n")
                self.assertEqual(result.returncode, 1)
                self.assertIn("contains no notes", result.stderr)

    def test_comments_and_fences_do_not_create_fake_sections(self):
        text = VALID.replace("## Unreleased\n", "## Unreleased\n<!--\n## ghost\n-->\n")
        text = text.replace("- Fixed a bug.", "- Fixed a bug.\n\n~~~txt\n## code\n~~~")
        self.assertEqual(self.invoke(text).returncode, 0)

    def test_missing_file_and_invalid_manifest(self):
        self.assertEqual(self.invoke(None).returncode, 2)
        self.assertEqual(self.invoke(VALID, manifest=[]).returncode, 2)

if __name__ == "__main__":
    unittest.main()
