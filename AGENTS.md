# AGENTS.md - maszynownia

Przenośny system SDLC: walidator `masz` (Python, tylko biblioteka standardowa) plus skille, komendy i role
w markdown; plugin Claude Code to cienka nakładka. Opis: [README.md](README.md), decyzje: [docs/adr/](docs/adr/README.md).

## Praca z kodem

```sh
uv sync
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q && uv run masz check
```

## Układ

- `src/maszynownia/` - moduły (katalogi): `common/` (wspólne: wynik, repo przez git, konfiguracja, globy),
  `layout/` (reguły L1-L6), `trace/` (reguły U0-U7, akceptacja, haki, `stan`), `cli/` (korzeń kompozycji, `masz`).
  Moduły nie importują się nawzajem poza `common`.
- `commands/`, `agents/`, `hooks/` - plugin (markdown, `hooks.json` + skrypt wołający `masz hook`); `packs/<język>/`
  - paczki językowe.
- `tests/` - tylko testy krytyczne, każdy z docstringiem `Defect: ...`.
- `templates/` - pliki kopiowane do repo docelowego (`config.toml` -> `.masz/config.toml`).
- `.claude-plugin/` - manifest pluginu i marketplace (`source: ./`).
- Repo stosuje własny układ: `docs/`, `openspec/`, `.masz/` ([ADR 0001](docs/adr/0001-uklad-katalogow.md)).

## Zasady

- Żadnej logiki tylko w formacie jednego narzędzia: rdzeń to CLI i markdown ([ADR 0003](docs/adr/0003-przenosnosc.md)).
- Zero zależności runtime; narzędzia deweloperskie przypięte `==`.
- Nowa reguła `masz check` = kod, test łapiący naruszenie, wpis w [ADR 0002](docs/adr/0002-reguly-masz-check.md).
- Reguła, która nie może zmierzyć, zwraca `UNMEASURED` i oblewa; nigdy nie udaje zaliczenia.
- Repo nie zawiera nazw hostów, ścieżek maszyn, numerów zadań ani nazw cudzych projektów i narzędzi
  (poza OpenSpec, Claude Code, opencode).
- Commity po angielsku, conventional commits.

## Standard kodu

- R1 modules are directories under the package roots; no imports between modules (roles: shared, core+ADR, root, migrations).
- R2 files <= 400 lines (tests <= 600; header `standard: R2 <reason>` up to 1000, only with Piotrek's decision); migrations, `generated` exempt.
- R3 Python functions <= 50 lines (front: ESLint max-lines-per-function).
- R4 cyclomatic complexity <= 12 (ruff C90 / ESLint complexity).
- R5 code, comments and names in English; Polish only in declared UI text files.
- R6 only critical tests: each has `Defect: ...` and an assertion (a test must be able to fail).
- R7 no new noqa/type: ignore/eslint-disable/skip/.only/exceptions/R2 markers/baseline growth without Piotrek's decision.
- R8 shared tooling (ruff, mypy strict, ESLint config) synced by `standard sync`; dev tools pinned exactly.
- R9 dependencies must be registered in the catalog with a purpose; one library per purpose.
  Run `uvx --from git+https://github.com/PioxolotlHermes/standard standard check` before every commit; over a limit = split.
- R10 security: CI scans lockfiles (osv-scanner), secrets (gitleaks), the built image (trivy); fixable HIGH/CRITICAL and secrets fail - bump; ignore only via `security-ignore.toml` (id, reason, task T-NNN, expires).
- R11 markdown: one H1 first, no heading jumps, blank lines around headings/fences/lists, closed fences, valid frontmatter YAML, relative links and `#anchors` resolve; `standard fix --rule R11` repairs whitespace/blank lines.
