# Contributing to NEST

## Development requirements

- Python 3.11 or newer.
- Git.
- Ruff for linting.
- Docker Engine and Compose for container validation.

## Local workflow

1. Create and activate a virtual environment.
2. Initialize a local SQLite database if exercising the API.
3. Run the full unittest suite.
4. Compile all application and test modules.
5. Run Ruff.
6. Review the diff for secrets, generated databases, and unrelated changes.

Commands:

~~~sh
python -m compileall -q app tests
python -m unittest discover -s tests -v
ruff check app tests
~~~

## Engineering expectations

- Keep domain rules in application/domain modules, not in HTTP routing.
- Use immutable domain records and validate input at boundaries.
- Use parameterized SQL and repository transactions.
- Add tests for normal cases, invalid input, permissions, and state transitions.
- Preserve verified-only public discovery.
- Do not add sample data that can be mistaken for live community records.
- Never commit credentials, local database files, or personal data.
- Document API or operational behavior changes in the relevant docs.

## Pull requests

Use a focused branch and separate logical commits. The CI workflow must pass before requesting review. Describe behavior changes, security impact, migration implications, test commands, and known limitations.
