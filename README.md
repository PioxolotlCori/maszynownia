# maszynownia

Przenośny system SDLC: specyfikacje zgodne z [OpenSpec](https://github.com/Fission-AI/OpenSpec), role agentów
(wywiad, plan, test, kod, przegląd, pilnowanie zgodności), bramki jakości i walidator `masz`. Ten sam walidator
uruchamia agent lokalnie (hak) i CI. Główny cel: wykrywać dryf od ustaleń na całej ścieżce
wymaganie -> scenariusz -> test -> wynik.

Rdzeń to CLI `masz` (Python, wyłącznie biblioteka standardowa) i pliki markdown; plugin Claude Code jest cienką
nakładką, a ta sama treść ma działać w opencode i podobnych narzędziach ([ADR 0003](docs/adr/0003-przenosnosc.md)).

## Układ repo, które używa maszynowni

Trzy foldery ([ADR 0001](docs/adr/0001-uklad-katalogow.md)):

- `docs/` - treść trwała dla ludzi i generatora dokumentacji: `README.md`, `arch.md` lub `arch/`, `adr/` (MADR 4.0),
  `howto/`, `reference/`, `glossary.md`, `zmiany.md`, `roadmapa.md`, `business*.md` / `biznes/`. Bez notatek
  roboczych i szkiców.
- `openspec/` - kontrakt zachowania w formacie OpenSpec: `config.yaml`, `specs/<capability>/spec.md` (stan
  obowiązujący), `changes/<id>/` (propozycja, projekt, zadania, delty, `stan.md`, `akceptacja.yaml`),
  `changes/archive/`.
- `.masz/` - maszynownia repo: `config.toml` (walidator i bramki), `rules/` (lokalne wyjątki od ogólnych zasad),
  `scripts/`, `tmp/` (pamięć robocza sesji, zawsze w `.gitignore`).

## Instalacja

Walidator bez instalacji, przypięty do commita:

```sh
uvx --from git+https://github.com/PioxolotlHermes/maszynownia@<sha> masz check --base origin/master
```

Plugin Claude Code z repozytorium git albo z lokalnego klonu (marketplace jest w `.claude-plugin/marketplace.json`):

```sh
claude plugin marketplace add PioxolotlHermes/maszynownia     # albo: claude plugin marketplace add ./maszynownia
claude plugin install maszynownia@maszynownia
```

W repo docelowym skopiuj [templates/config.toml](templates/config.toml) do `.masz/config.toml` i dopisz
`.masz/tmp/` do `.gitignore`.

## `masz check`

Sprawdza reguły układu L1-L6 ([ADR 0002](docs/adr/0002-reguly-masz-check.md)). Wypisuje linie `KOD ścieżka: opis`
i podsumowanie; `--json` daje wynik maszynowy, `--base <ref>` włącza reguły o nowych plikach. Kod wyjścia 1 przy
każdym błędzie i przy każdej regule `UNMEASURED` - „nie zmierzono” nigdy nie znaczy „zaliczono”.

## Rozwój

```sh
uv sync
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q && uv run masz check
```

Licencja: [MIT](LICENSE).
