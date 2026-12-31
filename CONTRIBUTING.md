# Contributing

Welcome! Keep the core runtime dependency-free and compatible with Python 3.9+.
Before submitting a pull request, describe the problem, add a regression test when possible,
and run `python -m unittest discover -s tests -v`. Do not include private notes, API keys,
or only-generated test data containing personal details.

For bugs, include OS, Python version, command (with sensitive text redacted), and expected
versus observed output. For new commands, keep offline operations local and network use explicit.
