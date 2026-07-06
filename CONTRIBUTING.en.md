# Contributing to Customized Agentic System

Thanks for your interest in contributing! This is an open-source MVP release — contributions of all sizes are welcome.

---

## Code of Conduct

Be respectful, constructive, and professional. This project follows the [Contributor Covenant](https://www.contributor-covenant.org/).

---

## How to Contribute

### Report a Bug

Open a [GitHub Issue](https://github.com/YOUR_USER/YOUR_REPO/issues) with:

- A clear title and description
- Steps to reproduce
- Python and Node.js versions used
- Any relevant error logs

### Suggest a Feature

Open a GitHub Issue with the `enhancement` label. Describe:

- What problem it solves
- How it would work
- Why it belongs in the MVP

### Submit a Pull Request

1. **Fork** the repository
2. **Create a branch**: `git checkout -b feat/your-feature-name`
3. **Commit** with conventional commit messages (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`)
4. **Test** your changes:
   - Backend: `pip install -e ".[dev]" && pytest`
   - Frontend: `cd frontend && npm test`
   - Type check: `mypy src/ backend/`
   - Lint: `flake8 src/ backend/ tests/ --max-line-length=120`
5. **Push** and open a Pull Request

---

## Development Setup

```bash
# Backend
pip install -r requirements.txt
pip install -e ".[dev]"

# Frontend
cd frontend
npm install
```

Copy `.env.example` to `.env` and set at least one API key (see the main [README](README.en.md)).

---

## Project Structure

```
├── backend/          FastAPI server (chat + stats APIs)
├── src/
│   ├── core/         Message protocol types
│   ├── governance/   RBAC, rate limit, injection scan, audit
│   ├── llm/          LLM adapters (DeepSeek, OpenAI, Gemini)
│   ├── stats/        Call tracking and cost estimation
│   ├── tools/        Tool registry + implementations
│   └── utils/        Logging and Prometheus metrics
├── frontend/         Next.js 15 + React 19 + Tailwind
├── tests/            Backend pytest suite
└── docs/             Extended documentation
```

---

## Coding Guidelines

### Python

- **Python 3.10+** required
- Use `from __future__ import annotations` in new files
- Max line length: **120 characters**
- Run `mypy` before committing — zero errors expected
- Run `flake8` before committing — zero errors expected (E501 line-length is acceptable with `# noqa: E501` when readability demands it)

### TypeScript / Frontend

- Use **strict TypeScript** mode
- Run `tsc --noEmit` before committing
- Test with `vitest`

### Git

- Use conventional commit prefixes: `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`
- One logical change per commit
- Keep commit messages brief but descriptive

---

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
