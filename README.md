# Austrian VAT identifier documentation audit

This static auditor compares documentation statements with Python source
calls without executing the inspected project. It recognizes the relevant
`stdnum` module and conventional function names. Results are heuristic and
should be reviewed in context.

Install with `python3 -m pip install .` and run:

```sh
at-uid-validation-claim-audit audit /path/to/project
at-uid-validation-claim-audit audit /path/to/project --json --verbose
python3 -m at_uid_validation_claim_audit audit .
```

The auditor reads the root README and Markdown files under `docs`, excluding
fenced blocks. Evidence confined to tests, examples, or fixtures produces a
medium severity finding; production evidence produces a high severity finding.

Finding identifiers:

```text
documented-at-uid-validation-claim-false
documented-no-at-uid-validation-claim-false
```

Use `--ignore` with comma-separated identifiers (repeatable) to suppress
findings. Use `--fail-on` with comma-separated identifiers to select findings
that cause exit 1. Otherwise findings exit 2, a clean audit exits 0, and usage
or read errors exit 1. `--version` prints the version.
