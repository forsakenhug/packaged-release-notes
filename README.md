# Packaged Release Notes

Check the changelog **inside the release archive**, not the working tree. Run this after packaging and before uploading: a correct source changelog does not prove the packaged copy is current.

Python 3.9+; no dependencies. Accepts gzip-compressed tar archives, including Cargo `.crate` files, without extracting them.

~~~sh
cargo package
python check_notes.py target/package/my-tool-1.2.0.crate --member my-tool-1.2.0/CHANGELOG.md --require 1.2.0
~~~

Repeat `--require` for historical versions you also expect to ship. The check reads bracketed level-two release headings, reports duplicate versions and references, missing required releases, invalid dates, and compare links that compare a ref with itself. It is not a full Markdown or Keep a Changelog validator and does not contact link destinations or infer the release history.

Exit codes: **0** contract satisfied, **1** issues in the notes, **2** bad arguments or unreadable/ambiguous package contents.

## Reported case

The official `gen-changelog-0.1.14.crate` reproduced [issue #341](https://github.com/jerus-org/gen-changelog/issues/341). With `--require 0.1.13 --require 0.1.14`, the packaged notes fail: both headings are missing, and 0.1.10 is duplicated and links to a self-comparison. A disposable archive with current notes passes. This check does not change the generator, release hook, or package.

Run the tests with `python -m unittest -v`.

## Before packaging: tagged-release candidate

For projects with plain Markdown release headers, check source notes separately:

~~~sh
python check_release_candidate.py vscode/package.json vscode/CHANGELOG.md --mode tag
~~~

The first level-two heading must be `## Unreleased` and empty (comments are ignored). The next must be `## X.Y.Z - YYYY-MM-DD`, match the manifest, and have actual notes. LF and CRLF both work. For manual builds pass `--mode manual` to skip the release-only check. This companion does not check the Git tag, build/publish anything, or replace the separate archive audit. It handles this heading convention, not arbitrary Markdown changelog layouts.
