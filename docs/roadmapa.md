# Plan uproszczenia maszynowni

Sześć kroków do [ADR 0019](adr/0019-uproszczenie.md), każdy to jeden PR od `main`. Kroki idą po kolei, bo dotykają tych
samych plików. Wydanie jest jedno, po kroku 6, żeby repozytoria usług podnosiły wersję raz.

## Zasady dla każdego kroku

- Przeczytaj `AGENTS.md`, ADR 0019 i pliki wymienione w kroku. Numery linii są ze stanu 0.3.0: szukaj po nazwie funkcji.
- W tym samym PR popraw wiersze reguł w [ADR 0002](adr/0002-reguly-masz-check.md) (opis reguły najwyżej trzy zdania),
  README, `commands/*.md`, `agents/*.md` i [proces.json](reference/proces.json) w zakresie kroku.
  `tests/test_contract.py` porównuje reguły, komendy, agentki i ADR z `proces.json`.
- Usunięta funkcja nie zostawia testu ani importu; `tests/test_negative.py` ma w docstringu tabelę prób, której wiersze
  muszą wskazywać istniejące testy. Test sprawdzający coś jeszcze poza usuwaną rzeczą przerób, nie kasuj.
- Kroki 2-5 osłabiają kontrolę, więc to klasa Z3: recenzja bezpieczeństwa na innym modelu niż autorka, a w opisie PR pole
  `Z3: co i dlaczego` z ryzykiem i wyzwalaczem powrotu z tabeli w ADR 0019.
- Gotowe dopiero, gdy przejdzie całość:
  `uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q --junitxml=.masz/tmp/junit.xml`
  i `uv run masz check --base origin/main --junit .masz/tmp/junit.xml`.

## Krok 1: scenariusz z odhaczonego zadania ma test

Zależy od: nic. Mały, tylko zaostrza (Z1).

- `src/maszynownia/trace/gates.py`: nowa funkcja `untested_scenarios(repo, change, docs, marked)`. Dla linii `- [x]`
  (`_task_lines`) zbiera identyfikatory (`_SCENARIO_REF`), zostawia te z delty tej zmiany (`doc.with_content()`)
  i zgłasza `U6` na `tasks.md`: `scenario X is on a ticked task but has no test with the marker; untick the task or add
  the test`. Każdy scenariusz raz. `check_tasks` dostaje parametr `markers: list[Marker]`.
- `src/maszynownia/trace/__init__.py`: `_raw_rules` przekazuje `markers`. U4 bez zmian: już sprawdza wynik każdego znacznika.
- `templates/openspec/config.yaml` i `openspec/config.yaml`: zdanie „mogą nie mieć testów aż do etapu budowy” zmień na
  „do odhaczenia zadania”. `commands/buduj.md`: zadanie odhaczasz dopiero z testem.
- Testy (`tests/test_trace.py`): odhaczone zadanie bez testu = U6; nieodhaczone bez testu = zielone; odhaczone z testem
  = zielone; odhaczone z testem pominiętym w JUnit = U4; brak nie trafia do pliku długu po `masz baseline --write`.
- Gotowe gdy: testy wyżej przechodzą, a kod uruchomiony na aktualnym `main` każdego repo usług z otwartymi zmianami
  (`masz check --root <klon> --base HEAD --local`) nie daje nowych błędów U6.

## Krok 2: nieużywane blokady znikają

Zależy od: 1.

- Usuń: `src/maszynownia/turn/`, `src/maszynownia/cli/turn.py`, `src/maszynownia/trace/hook.py`,
  `src/maszynownia/trace/described.py`, `hooks/`, `commands/opisz.md`, `agents/inwentaryzatorka.md`,
  `tests/test_turn.py`, `tests/test_described.py`.
- `cli/__init__.py`, `cli/commands.py`: bez podkomend `tura` i `hook`. `trace/accept.py`: bez `STAGE_SESSION_ENV`,
  `stage_session`, `_refuse_in_stage_session` i `description_problems`. `trace/__init__.py`: bez U8 i `pre_tool_use`.
- L2: usuń `check_no_new_legacy_specs` (`layout/docs.py`) i jej wywołanie w `layout/__init__.py`, a `docs/specs/**`
  z `DEFAULT_DOCS_ALLOW` (`common/config.py`) i z komentarza w `templates/config.toml`. Komentarza w `.masz/config.toml` nie
  ruszaj: to plik z listy U9.
- L5: usuń `_UNCERTAIN` (`layout/specs.py`).
- `common/config.py`: usuń `hooks/**` z `DEFAULT_GATES`. Musi być w tym samym PR, inaczej usunięcie `hooks/` razem z kodem
  obleje U9 w tym repo.
- `proces.json`: schemat `masz-proces/3` (i w `tests/test_contract.py`), bez etapu `opisz`, roli `inwentaryzatorka`,
  bramek H1-H3 oraz reguł L2 i U8. W [ADR 0010](adr/0010-kontrakt-danych-procesu.md) dopisz, co zmienił `/3`.
- `commands/buduj.md`, `zmiana.md` i `agents/*.md`: bez tur, haków i sesji etapu. Agentka robi zadanie i commit sama.
- Testy do usunięcia: w `test_acceptance.py` `test_stage_session_cannot_accept` i wszystkie `test_h1_*`, `test_h2_*` oraz
  `test_protected_names_ignore_letter_case`; w `test_check.py` trzy `test_l2_*`.
- Testy do dodania: `docs/specs/x.md` = błąd L1; `masz tura` i `masz hook` = kod 2 (nieznana komenda).
- Łatwo pominąć: test U8 w `tests/test_rust_pack.py`, import `is_description` w `trace/accept.py`, import `commit_guard`
  w `cli/commands.py`, opis w `AGENTS.md`.
- Gotowe gdy: `grep -rnE "MASZ_SESJA_ETAPU|masz tura|masz hook|\bH[123]\b" src commands agents templates README.md AGENTS.md`
  znajduje tylko „H1 of proposal.md” (nagłówek pliku) w `trace/status.py`.

## Krok 3: zapis recenzji jako notatka

Zależy od: 2.

- Usuń: `trace/provenance.py`, `trace/verdict.py`, `templates/change/werdykt.md`, `templates/change/werdykty.md`,
  `tests/test_provenance.py`, `tests/test_substitute.py`, `tests/test_z3_review.py`.
- `trace/gates.py`: z `_sum_findings` wypada blok N4. `_verdict_findings` i `_rows` zastępuje sprawdzenie: w archiwum jest
  `recenzja.md` albo dawny `werdykty.md` i ma treść poza nagłówkami i pustymi liniami; inaczej błąd U6.
- `trace/status.py`: `_change` liczy `problems` tylko z `drift`. Pola i schemat `masz-stan/1` bez zmian.
- `trace/accept.py`: usuń `evidence_problems` i ich wzorce; `--dowod` to dowolny niepusty tekst. Nowe
  `author_problem(repo, change, kto)`: linia `Autorka:` ze `stan.md`, a gdy jej tam nie ma, z `proposal.md`; brak
  linii = odmowa; ten sam model = odmowa (bez backticków, wielkości liter i części przed `/`).
- `commands/zmiana.md`, `plan.md`, `buduj.md`, `zamknij.md`: recenzja na innym modelu niż autorka, wynik w `--dowod`; bez
  recenzji zastępczej, zaległych recenzji i weryfikatorki po każdym zadaniu. `buduj` kończy się jedną recenzją całego
  diffu, która sprawdza też zgodność ze scenariuszami. Szablon `stan.md` i `agents/weryfikatorka-zgodnosci.md` tak samo.
- Łatwo pominąć: werdykt w `tests/test_closing.py` i lista plików testów w ADR 0002.
- Testy: w `test_acceptance.py` usuń `test_verdict_*` i `test_acceptance_needs_message_quote_and_date`; w `test_negative.py`
  testy `test_n4_*`, a w tabeli zostaw jeden wiersz N4 na nowy test; w `tests/process.py` pomocników `verdict`
  i `accept_on_verdict` zastąp zwykłym przyjęciem z notatką. Fixtury (`tests/process.py`, `test_closing.py`,
  `test_contract.py`, `test_acceptance.py`) dostają linię `Autorka:`.
- Testy do dodania: ten sam model = odmowa, także zapisany z dostawcą po jednej stronie; brak `Autorka:` = odmowa; pusty
  `--dowod` = odmowa; wpis z dowodem `werdykt-spec.md` bez takiego pliku jest zielony w U5 (dawne zmiany); archiwum bez
  notatki = U6, z samym nagłówkiem = U6, z `recenzja.md` = zielone, z dawnym `werdykty.md` = zielone.
- Gotowe gdy: testy przechodzą, a `masz check --base HEAD --local` na `main` każdego repo usług jest zielony.

## Krok 4: U9 z krótką listą

Zależy od: 2 (nie od 3, ale nie rób ich równolegle: oba zmieniają ADR 0002 i `test_negative.py`).

- `LINT_TABLES`, `_parse` i `_table` z `trace/separation_toml.py` przenieś do `trace/separation.py` (punkt 5 niżej).
- Usuń `trace/separation_repair.py`, `trace/separation_toml.py`, `tests/test_separation_new_crate.py`,
  `tests/test_separation_unreadable_base.py`, `Repo.main_ref` (`common/repo.py`) i jego ustawienie w `cli/commands.py`.
- `common/config.py`: `DEFAULT_GATES` to dokładnie lista z ADR 0019; reszta dawnej listy (bez `hooks/**`) to nowe
  `REVIEWED_GATES`. Klucz `[gates] paths` zostaje i dopisuje do `DEFAULT_GATES`.
- `trace/separation.py` napisz od nowa, do ok. 120 linii:
  1. `changed = repo.changed_since(base or "HEAD")`; nieznany `--base` = `UNMEASURED`;
  2. brak `.masz/config.toml` w `--base` i w punkcie rozwidlenia = wejście pod reguły, zaliczone;
  3. globy kodu i bramek = suma bieżących i tych z obu commitów; nieczytelna konfiguracja w którymś = `UNMEASURED`;
     plik jest testem tylko, gdy mówią tak wszystkie konfiguracje;
  4. błąd na każdym pliku bramki, gdy zmienia się bramka i kod, chyba że to jeden i ten sam plik (nie da się go podzielić);
  5. `notes`: zmienione pliki z `REVIEWED_GATES` oraz `Cargo.toml` i `pyproject.toml`, których tabele lintów (`lints`,
     `workspace.lints`, `tool.ruff`, `tool.mypy`) różnią się od punktu rozwidlenia albo nie dają się odczytać. Tekst:
     `U9 <ścieżka>: control file changed, the reviewer judges whether it loosens (then Z3)`.
- `templates/config.toml` i `common/config.py`: komentarze o bramkach według nowej listy.
- `agents/recenzentka-jakosci.md` i `commands/buduj.md`: recenzentka dostaje wynik `masz check` i rozstrzyga każdą
  `note U9` w notatce recenzji (poluzowanie = Z3). Bez tego uwagi w logu zielonego CI nikt nie przeczyta.
- Testy: z `test_separation.py` zostaw nieznany `--base`, zawężenie kodu, `[gates] paths` z rozwidlenia, usuniętą bramkę
  z kodem, wejście pod reguły, gałąź sprzed wejścia, testy jako nie-kod, poszerzenie testów w tym samym PR; usuń testy
  dowiązań i manifestów. `test_u9_tool_configs_anywhere_are_gates` i `test_u9_godot_gates` podziel według
  listy z ADR (błąd albo zielone z uwagą), a `test_n8_manifest_*` i `test_n9_*` przerób na: zielone z uwagą.
- Testy do dodania: każdy plik z listy ADR 0019 z kodem = błąd; `clippy.toml` z kodem = zielone z uwagą; zepsuty `Cargo.toml`
  naprawiany razem z kodem = zielone z uwagą; zwykła zmiana zależności = bez uwagi.
- Gotowe gdy: testy przechodzą i `masz check` na PR z samym `clippy.toml` i kodem wypisuje `note U9`.

## Krok 5: mała zmiana

Zależy od: 3.

- Nowy `src/maszynownia/trace/small.py`: `SMALL_SCENARIOS = 8`, `is_small(repo, change)` (linia `**Tryb**: mała`
  w `proposal.md`, poza blokiem kodu) i `small_problems(repo, change, docs)`: dokładnie jedna linia
  `**Klasa**: Z1|Z2` (Z3 albo brak = problem), najwyżej 8 scenariuszy w `with_content()`, brak wymagań w sekcjach
  `REMOVED` i `RENAMED`. Inna wartość `**Tryb**:` niż `mała` = błąd U5, żeby literówka nie zmieniła drogi po cichu.
- `trace/accept.py` i `cli`: `--etap` opcjonalny. Mała zmiana: bez `--etap`, sprawdza warunki specyfikacji, planu
  i `small_problems`, zapisuje oba wpisy z tym samym `kto`, `kiedy`, `dowod`; błąd w jednym = nie zapisuje nic. Pełna
  bez `--etap` i mała z `--etap` = odmowa z podpowiedzią. `--wycofaj` małej zmiany usuwa oba wpisy.
- `trace/gates.py`: `check_acceptance` zgłasza `small_problems` jako U5 dla małych zmian otwartych i zarchiwizowanych
  w tym diffie (delta z archiwum: `parse_spec` na plikach `archive/<...>/specs/**`).
- Nowy szablon `templates/change/mala.md` (`proposal.md` małej zmiany, do 25 linii: po co, co się zmienia, poza zakresem,
  `**Tryb**: mała`, `**Klasa**: Z2`, `Autorka:`). `commands/zmiana.md`: na początku wybór drogi według ADR 0019;
  `plan` małej zmiany nie dotyczy, `tasks.md` powstaje razem z deltą.
- Testy (`tests/test_small.py`): jedno przyjęcie daje zielone U5 z kodem; Z3, brak klasy, 9 scenariuszy i `REMOVED` = odmowa
  przyjęcia oraz U5 przy ręcznie wpisanym `akceptacja.yaml`; 8 scenariuszy = zielone; `**Tryb**: mala` = U5; zmiana bez
  linii `**Tryb**` działa jak dotąd; `masz stan --json` małej zmiany ma `stage` równe `plan_accepted`.
- Gotowe gdy: testy przechodzą, a `masz-stan/1` ma te same pola.

## Krok 6: `masz zamknij` i wydanie 0.4.0

Zależy od: 5.

- Nowy `src/maszynownia/trace/merge.py`, czysta funkcja `merge(main, delta, cel) -> str`: `REMOVED`, potem `MODIFIED` (blok
  w tym samym miejscu), potem `ADDED` na końcu `## Requirements`. Wymaganie znajduje po `**ID**`, a bez niego po nazwie.
  Brak wymagania do zmiany lub usunięcia, `ADDED` istniejącego i sekcja `RENAMED` = błąd (przy `RENAMED` z odesłaniem do
  `openspec archive`; dotąd nikt jej nie użył). Nowa zdolność: nagłówek, `## Purpose` z `--cel`, `## Requirements`.
- Nowy `src/maszynownia/trace/closing.py`: `close(repo, change, note, cel, today)`.
  1. Warunki: oba przyjęcia istnieją i `drift` jest pusty; wszystkie zadania odhaczone; `uncovered_scenarios`
     i `untested_scenarios` puste; notatka niepusta; katalog docelowy nie istnieje.
  2. Cały wynik policz w pamięci, dopiero potem zapisuj; błąd nie zostawia połowy zmian.
  3. Przenieś katalog do `openspec/changes/archive/<data>-<id>/`, popraw linki względne wychodzące poza katalog zmiany
     (także w blokach nakładanych na specyfikację główną), policz sumy od nowa i zapisz `recenzja.md`
     (`- <data> <kto>: <wynik>`).
  4. Wypisz zmienione pliki, pliki spoza zmiany, które linkują do starego katalogu (nie poprawiaj ich), i przypomnij
     o `masz check`. Commita nie rób.
- `trace/origin.py` (U7): dla archiwów z diffu porównaj treść, nie tylko ID. Blok `ADDED` albo `MODIFIED` ma być równy
  blokowi w specyfikacji głównej (po ujednoliceniu białych znaków i linków względnych), a blok `REMOVED` ma tam nie istnieć.
  Gdy kilka archiwów z jednego diffu zmienia to samo wymaganie, liczy się ostatnie. Testy: podmienione zdanie = U7,
  niewykonane `REMOVED` = U7, sam inny link = zielone.
- `cli`: `masz zamknij <id> --recenzja "<kto>: <wynik>" [--cel "<zdolność>: <zdanie>" ...] [--root]`.
- `commands/zamknij.md`: archiwizację zastępuje to polecenie; małej zmiany nie dotyczy retrospektywa.
- Testy (`tests/test_zamknij.py`): `ADDED`, `MODIFIED`, `REMOVED`, `REMOVED` z `ADDED` i nowa zdolność dają zielone
  `masz check --base`; link `../../../docs/x.md` dalej wskazuje ten sam plik, a U5 jest zielone; każdy niespełniony warunek =
  odmowa i czyste `git status`; mała i pełna zmiana.
- Próba na danych: skrypt w `.masz/tmp/` bierze co najmniej 10 zmian z archiwów repozytoriów usług, nakłada ich delty na
  specyfikację z commita sprzed archiwizacji i porównuje bloki wymagań (`_blocks` z `trace/origin.py`) ze stanem po niej.
  Wynik i każda różnica z wyjaśnieniem trafiają do opisu PR, bez nazw repozytoriów w plikach.
- Wersja 0.4.0 w `pyproject.toml`, `uv.lock`, `.claude-plugin/plugin.json` i `.claude-plugin/marketplace.json`.
  Tag `v0.4.0` po scaleniu.
- Gotowe gdy: próba na danych nie ma niewyjaśnionych różnic i ten sam `masz check` jest zielony.

## Po wydaniu: repozytoria usług

W każdym repo osobny mały PR: tag `v0.4.0` w `.masz/wersje.toml` i usunięcie `.masz/zalegle-recenzje.md`, jeśli jest. Nie
usuwaj tego pliku wcześniej: stara wersja wymaga go przy otwartej zmianie z recenzją zastępczą. Zmian otwartych ani
zarchiwizowanych się nie poprawia. Szablon usługi dostaje nowy tag tak samo.
