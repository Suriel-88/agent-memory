# Contributing to agent-memory

Thank you for your interest in contributing!

## Development Setup

```bash
# Clone the repo
git clone https://github.com/suriel/agent-memory.git
cd agent-memory

# Create virtual environment
python -m venv venv
source venv/bin/activate  # on Windows: venv\Scripts\activate

# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check src/
```

## Code Style

- We use **Ruff** for linting and formatting
- Target Python 3.10+
- Type hints are required for all public functions
- Use `ruff check src/` before committing

## Adding Features

1. Fork the repo
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Write tests for your feature
4. Ensure all tests pass: `pytest`
5. Run linter: `ruff check src/`
6. Commit with clear messages
7. Push and open a PR

## Issue Reporting

- Use GitHub Issues for bug reports
- Include minimal reproduction steps
- Tag appropriately (bug, feature, enhancement)

## License

By contributing, you agree that your contributions will be licensed under MIT License.
