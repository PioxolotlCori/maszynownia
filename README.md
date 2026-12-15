# maszynownia

Przenośny system SDLC: specyfikacje zgodne z [OpenSpec](https://github.com/Fission-AI/OpenSpec), komendy
(wywiad, plan, budowa, zamknięcie), role agentów (wykonanie, przegląd, pilnowanie zgodności), klasy ryzyka
([ADR 0007](docs/adr/0007-klasy-ryzyka.md)), bramki jakości i walidator `masz`. Ten sam walidator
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

W repo docelowym skopiuj [templates/config.toml](templates/config.toml) do `.masz/config.toml`,
[templates/openspec/config.yaml](templates/openspec/config.yaml) do `openspec/config.yaml` (dopisz opis projektu
w `context`) i dopisz `.masz/tmp/` do `.gitignore`. Szablon pamięci zmiany
[templates/change/stan.md](templates/change/stan.md) i projektu [templates/change/design.md](templates/change/design.md)
komendy pluginu kopiują same. Repo z lintem markdown, który wymaga H1 na początku pliku, wyłącza go dla delt
OpenSpec fragmentem [templates/standard.toml-snippet](templates/standard.toml-snippet) (osobny PR bramek, K3). Haki pluginu potrzebują `uv` (Pythona >= 3.13 dobiera sam); `masz akceptuj`
człowiek uruchamia przez `uvx` jak wyżej albo z zainstalowanego narzędzia (`uv tool install git+...@<sha>`).

## `masz`

- `masz check [--base <ref>] [--junit <raport.xml>] [--local]` - reguły układu L0-L6 i śledzenia ustaleń U0-U6
  ([ADR 0002](docs/adr/0002-reguly-masz-check.md)). Wypisuje linie `KOD ścieżka: opis` i podsumowanie; `--json`
  daje wynik maszynowy. Kod wyjścia 1 przy każdym błędzie i przy każdej regule `UNMEASURED` - „nie zmierzono”
  nigdy nie znaczy „zaliczono”. W CI zawsze z `--base` i `--junit` z przebiegu testów. `--local` (tylko
  lokalnie, nigdy w CI) działa jak `[trace] junit = "optional"`: bez `--junit` pomija U4 zamiast oblewać.
- `masz akceptuj <zmiana> --etap spec|plan --kto <imię> --dowod <link/cytat> [--wycofaj]` - akceptacja człowieka
  z sumami plików ([ADR 0006](docs/adr/0006-akceptacja.md)).
- `masz stan [--json] [--junit <raport.xml>]` - zdolność -> wymagania -> scenariusze -> testy -> wynik oraz otwarte
  zmiany: etap, zadania i pokrycie scenariuszy delty (scenariusz -> testy -> wynik z `--junit`).
- `masz baseline --write` - zapisuje istniejące naruszenia U2/U3 jako dług początkowy, który może tylko maleć.

Znacznik scenariusza w teście: `spec: ABC-123.1` ([ADR 0005](docs/adr/0005-identyfikatory-i-znacznik-w-tescie.md)).

## Plugin

- Komendy: `/maszynownia:zmiana` (wywiad albo brief, propozycja, delta), `/maszynownia:plan` (design i zadania),
  `/maszynownia:buduj` (zadanie po zadaniu), `/maszynownia:zamknij` (archiwizacja i PR). Każda aktualizuje
  `stan.md` zmiany.
- Agentki: `wykonawczyni`, `weryfikatorka-zgodnosci`, `recenzentka-jakosci` (przy K3 także recenzja
  bezpieczeństwa). `zmiana`, `plan` i `zamknij` prowadzi główna sesja sama, bez agentki analityczki: wywiad
  i propozycja to rozmowa z człowiekiem, a podagent z człowiekiem nie rozmawia; agentki są tam, gdzie potrzebny
  świeży kontekst (wykonanie zadania, weryfikacja, przegląd).
- `bin/masz`: Claude Code dodaje `bin/` pluginu do PATH powłoki agenta, więc `masz` działa bez instalacji
  (potrzebuje `uv`); poza pluginem `uvx` jak wyżej.
- Haki: H1 (agent nie uruchomi `masz akceptuj`), H2 (agent nie zmieni zaakceptowanego pliku); logika w
  `masz hook pre-tool-use`.
- Paczki językowe: [packs/python](packs/python/wzorce.md).

## Rozwój

```sh
uv sync
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q && uv run masz check
```

Licencja: [MIT](LICENSE).
