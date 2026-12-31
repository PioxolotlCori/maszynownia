---
status: amended by ADR-0019
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check L0, L1, L3-L7, U0-U7, U9
---

# ADR 0002: Reguły `masz check` - układ (L) i śledzenie ustaleń (U)

Zmieniony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
reguły L1, L2, L5, U5, U6, U8 i U9 upraszczają się (L2 i U8 już zniknęły); tabela niżej opisuje kod i zmienia się
razem z nim.

## Context and Problem Statement

Układ z [ADR 0001](0001-uklad-katalogow.md) i ślad wymaganie -> scenariusz -> test -> wynik
([ADR 0005](0005-identyfikatory-i-znacznik-w-tescie.md), [ADR 0006](0006-akceptacja.md)) są warte tyle, ile ich
automatyczne sprawdzenie. Jakie reguły sprawdza `masz check`, jak raportuje wynik i co robi, gdy czegoś nie da się
zmierzyć?

## Decision Drivers

- Każda reguła chroni przed konkretnym dryfem i ma mierzalne kryterium.
- Ten sam wynik lokalnie (agent, hak) i w CI.
- Reguła, która nie zmierzyła, nie może wyglądać na zaliczoną.
- Istniejące repo muszą móc wejść pod reguły bez naprawiania wszystkiego naraz.

## Considered Options

- Reguły układu (L) z wynikiem trójstanowym (zaliczone, błąd, `UNMEASURED`), `UNMEASURED` oblewa.
- To samo, ale `UNMEASURED` jako ostrzeżenie.

## Decision Outcome

Wybrana opcja: L0, L1, L3-L6 (E0), L7 (diagramy architektury, tylko po włączeniu), U0-U6 (E1), U7 (E2.2) i U9 (N8, [ADR 0014](0014-samodzielnosc-i-klasy-z.md)), `UNMEASURED` oblewa. Zasada: „nie zmierzono” nigdy nie znaczy „zaliczono”.

| Kod | Chroni przed | Mierzone |
| --- | --- | --- |
| L0 | fałszywym zaliczeniem, gdy nie da się czytać repo lub konfiguracji | `git rev-parse` w katalogu (poza repo: `UNMEASURED`) i poprawność `.masz/config.toml` (nieznany klucz = błąd; tabela `[klasy]` = błąd z odesłaniem do ADR 0014; `[repo] default_branch` musi być nazwą gałęzi; `[gates] paths` to lista globów) |
| L1 | zaśmiecaniem `docs/` treścią, której generator dokumentacji nie powinien widzieć | każdy plik w `docs/` pasuje do listy dozwolonych ścieżek (domyślne + `[layout] docs_allow`) |
| L3 | commitowaniem notatek roboczych jako dokumentacji | słowa segmentów ścieżek w `docs/` i `openspec/` (poza `openspec/changes/`) wobec wzorców `notatk*`, `szkic*`, `draft*`, `todo*`, `dziennik*`, `wip`, `scratch`, `tmp` (+ `[layout] scratch_words`) |
| L4 | wyciekiem pamięci roboczej sesji do git | brak plików `.masz/tmp/**` w indeksie git i `git check-ignore --no-index` dla `.masz/tmp/` |
| L5 | mieszaniem obowiązującego kontraktu z deltami i plikami pobocznymi oraz specyfikacją bez celu po archiwizacji | w `openspec/specs/` tylko pliki `<capability>/**/spec.md`. Nagłówek `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` w głównej specyfikacji to błąd. Błędem jest też tekst zastępczy `TBD - created by archiving`, który `openspec archive` wpisuje w `## Purpose` nowej zdolności. |
| L6 | ADR-ami, do których nie da się odwołać ani ufać | nazwa `NNNN-slug.md`, numer unikalny, `status:` z MADR (`proposed`, `rejected`, `accepted`, `deprecated`, `superseded by ADR-NNNN`, `amended by ADR-NNNN` przy częściowej zmianie) we frontmatter |
| L7 | dokumentem architektury bez diagramów albo z diagramem, który nie pokazuje, z czym usługa się łączy | tylko gdy `[architecture] enabled = true` (domyślnie wyłączona i wtedy nie ma jej w wyniku). Jest plik architektury (`doc`, domyślnie `docs/arch.md`); w sekcji składników (`components_heading`, razem z podsekcjami) co najmniej jeden `mermaid` typu `flowchart` albo `graph` z węzłem; w sekcji przepływu (`flow_heading`) `flowchart`/`graph` z węzłem albo `sequenceDiagram` z co najmniej jedną linią treści; nagłówek poziomu 2 lub niższego dopasowany po początku, bez wielkości liter. Każdy koniec połączenia z listy `connections` pliku `connections` (domyślnie `service.app.yaml`; `to` wymagane, `from` opcjonalne; `stos/składnik` to `składnik`, `ext:x` i `host:x` to `x`) widać na węźle lub ramce któregoś diagramu sekcji składników: w etykiecie, a w identyfikatorze tylko, gdy węzeł nie ma etykiety; jako całe słowo (`-` i kropka w środku należą do słowa), bez wielkości liter; opisy strzałek i komentarze się nie liczą. Gdy ten sam składnik jest w kilku końcach, węzeł albo ramka wokół niego nazywa też stos. Brak pliku połączeń: przy jawnym kluczu `connections` `UNMEASURED`; przy domyślnej ścieżce uwaga `note L7`, a błąd, gdy plik był w punkcie rozwidlenia z `--base`. Nieczytelny albo niezrozumiany plik połączeń, nieznany typ lub składnia diagramu (także w sekcji przepływu dla `flowchart`) i niezamknięty blok, komentarz albo ramka: `UNMEASURED`. Z `--base`: reguła włączona w punkcie rozwidlenia, a teraz wyłączona = błąd; zmienione `doc`, `connections` albo nagłówki = uwaga. Więcej niż 15 węzłów w diagramie to uwaga, nie błąd |

Doprecyzowania względem pierwszej propozycji:

- L7 czyta wycinek Mermaid i YAML własnymi czytnikami (zero zależności). Czytnik YAML rozumie mapy i listy blokowe i w
  klamrach, zwykłe, cytowane i blokowe wartości oraz komentarze; kotwice, aliasy, znaczniki, kolejne dokumenty, klucz
  `<<`, para w klamrach bez `: ` i zbyt głębokie zagnieżdżenie to `UNMEASURED`, jak wszystko inne spoza wycinka. Nagłówki sekcji i ścieżki są ustawieniami, bo zależą od repo.
- L3 dopasowuje słowa ścieżki (podział na znakach innych niż litery i cyfry), a nie podciągi: `*todo*` jako podciąg
  trafia w „metodologia”, `*budowa*` w zwykłe howto o budowaniu obrazu. Dziennik budowy łapie `dziennik*`.
- L5 łapie zastępczy cel nowej zdolności, bo pierwsze zamknięcie zostawiło go w obowiązującej specyfikacji;
  komenda `zamknij` wpisuje w `## Purpose` cel z `proposal.md`.
- L5 dopuszcza zagnieżdżone capability (`<cap>/<sub>/spec.md`), bo OpenSpec je wykrywa, i nie dopuszcza
  `design.md`: OpenSpec czyta w `specs/` wyłącznie pliki `spec.md` (inne pomija bez ostrzeżenia), a `design.md`
  jest w nim artefaktem zmiany ([ADR 0004](0004-format-specyfikacji.md)).

Reguły śledzenia ustaleń (E1; konfiguracja w `[trace]` w `.masz/config.toml`):

| Kod | Chroni przed | Mierzone |
| --- | --- | --- |
| U0 | długiem, który rośnie albo udaje, że jest | `.masz/baseline.json`: poprawny format, tylko U2/U3/L7, brak nieaktualnych wpisów, brak nowych wpisów względem pliku w `--base` (niepusty plik bez `--base`: `UNMEASURED`); brak pliku w `--base` to wejście pod reguły tylko wtedy, gdy w `--base` nie ma też `.masz/config.toml` (jak w U7), a w repo już objętym regułami każdy wpis nowego pliku jest wzrostem |
| U1 | specyfikacją bez identyfikatorów i literówkami w formacie | w `openspec/specs/**/spec.md` i deltach otwartych zmian (`ADDED`, `MODIFIED`): dokładnie jedna linia `**ID**: PREFIKS-NNN` na wymaganie, co najmniej jeden scenariusz na wymaganie (OpenSpec odrzuca wymaganie bez scenariusza), ID unikalne, scenariusze `ID.n` należące do swojego wymagania i unikalne; `MODIFIED` powtarza ID wymagania z głównej specyfikacji (ADR 0004); dwie otwarte zmiany nie dodają tego samego ID; prefiks ID należy do jednej zdolności (dwie różne `specs/<cap>` z tym samym prefiksem = błąd) |
| U2 | ustaleniem bez testu | każdy scenariusz z `openspec/specs/` ma znacznik `spec: ID` w plikach `[trace] tests` |
| U3 | testem osieroconym po usunięciu lub zmianie wymagania | każdy znacznik wskazuje scenariusz z głównej specyfikacji albo z delty otwartej zmiany |
| U4 | testem, który istnieje, ale nie działa albo jest wyłączony | test ze znacznikiem w raporcie `--junit` jako zaliczony (nie pominięty, nie oblany, nie brakujący); bez `--junit`: `UNMEASURED`, chyba że `[trace] junit = "optional"` albo `--local` (tylko lokalnie); nieczytelny raport: `UNMEASURED`. Dopasowanie przypadku: identyfikator w nazwie przypadku albo nazwa testu z tego samego pliku. Pliki `.rs` (decyzja właściciela 2026-12-19 po recenzji kroku 3): własny skaner źródła zamiast `[trace] test_def` (atrybuty w wielu liniach i po kilka w linii, komentarze na końcu linii, `mod nazwa { ... }` wewnątrz pliku); znacznik należy do testu, w którego treści albo w komentarzach tuż nad atrybutami stoi, a poza testem = błąd; przypadek musi mieć dokładnie `classname` = binarka testowa z najbliższego `Cargo.toml` z `[package]` (`<pakiet>` dla biblioteki, `<pakiet>::bin/<nazwa>`, `<pakiet>::<test integracyjny>`, nazwa pakietu bez zamiany `-` na `_`, jak w nextest) i dokładnie `name` = ścieżka modułu z pliku, moduły wewnątrz pliku i nazwa funkcji, nigdy prefiks; test ze statycznym `#[ignore]` (też `#[ignore = "..."]` i `#[cfg_attr(..., ignore)]`) jest oblany niezależnie od raportu (pominięty = oblany, N6); test, którego oczekiwany przypadek ma też inna definicja testu (oznaczona albo nie, np. bliźniak pod innym `#[cfg]`; liczone po wszystkich plikach `.rs` z `[trace] tests`) = błąd „niejednoznaczny”; testy w szablonach `macro_rules!` (ciało w `{}`, `()` albo `[]`) nie są definicjami (ich ścieżka zależy od miejsca wywołania), więc znacznik w szablonie jest poza testem; plik modułu pod `src/` w pakiecie z biblioteką i binarką należy do biblioteki; jawny `[[bin]]`/`[[test]]` zastępuje cel wykryty automatycznie dla tego samego pliku; plik bez pakietu albo poza celami Cargo = błąd. Test wyłączony przez `#[cfg(...)]` nie trafia do raportu, więc jest brakujący (oblany). Pliki `.gd` ([ADR 0018](0018-godot-gut-i-skaner-gdscript.md)): własny skaner; znacznik tylko w komentarzu w treści `func test_...` albo tuż nad nią, przypadek GUT musi mieć dokładnie `classname` = ścieżka skryptu od najbliższego `project.godot` (z klasą wewnętrzną) i `name` = funkcja, a zaliczony jest tylko `status="pass"` (test bez asercji = oblany); asercja w `before_each` albo `after_each` tej samej klasy = oblany, bo GUT dolicza ją do testu. `masz stan` pokazuje ten sam werdykt |
| U5 | budową przed akceptacją, cichą zmianą specyfikacji lub planu po akceptacji i zmianą wpisaną od razu do archiwum | sumy z `akceptacja.yaml` wobec plików zmiany; diff `--base` z kodem (`[trace] code`), który dotyka katalogu zmiany, wymaga wpisów `spec` i `plan` (ADR 0006); zmiana zarchiwizowana w tym diffie (bez `--base`: każda w archiwum) ma wpis `spec` (i `plan`, gdy ma `tasks.md`) zgodny z sumami, a z deltą i bez `tasks.md` (sprawdzane z `--base`) przechodzi tylko, gdy diff nie ma kodu, a delta wyłącznie dodaje wymagania; mała zmiana (`**Tryb**: mała`) spełnia warunki z ADR 0019, a inna wartość tej linii to błąd; otwarte zmiany bez `--base`: `UNMEASURED`. Treść `kto` i `dowod` nie jest sprawdzana ([ADR 0019](0019-uproszczenie.md)) |
| U6 | wymaganiem zgubionym między specyfikacją a planem, zbudowaną zmianą bez zamknięcia i zamknięciem niedokończonej zmiany albo bez notatki recenzji | każdy scenariusz z delty występuje w linii zadania `tasks.md` (gdy `tasks.md` istnieje); identyfikator scenariusza poza linią zadania (podpunkt, opis) = błąd, bo nie jest liczony; scenariusz z delty w linii `- [x]` otwartej zmiany ma test ze znacznikiem (poza plikiem bazowym); otwarta zmiana z kompletem odhaczonych zadań = błąd („zbudowana = do zamknięcia”: `zamknij` w tym samym PR co budowa); zmiana zarchiwizowana w tym diffie (bez `--base`: każda w archiwum) nie ma otwartych zadań i ma `recenzja.md` (albo dawny `werdykty.md`) z treścią poza nagłówkami i pustymi liniami |
| U7 | specyfikacją główną zmienioną albo dopisaną wprost, bez delty i akceptacji | wymaganie dodane, zmienione albo usunięte w `openspec/specs/` względem `--base` ma swój ID albo nazwę w delcie tej zdolności w zmianie zarchiwizowanej w tym diffie z wpisem `spec`; treść delt zarchiwizowanych w tym diffie zgadza się ze specyfikacją główną: blok `ADDED` i `MODIFIED` jest w niej taki sam (poza pustymi liniami, spacjami na końcu linii i zapisem linków względnych do tego samego pliku), a blok `REMOVED` w niej nie występuje; o tym samym wymaganiu decyduje archiwum z późniejszą datą, a przy tej samej dacie wystarcza zgodność z którymkolwiek; starych archiwów U7 nie porównuje; bez `--base` przy niepustej specyfikacji głównej: `UNMEASURED`; `--base` bez `.masz/config.toml` (repo wchodzi pod reguły w tym diffie): pomijana |
| U9 | poluzowaną bramką ukrytą w PR-ze z kodem (N8, N9) | błąd: diff `--base` zmienia kod (`[trace] code` bez `[trace] tests`) razem z plikiem z zamkniętej listy [ADR 0019](0019-uproszczenie.md) (`DEFAULT_GATES`) albo z `[gates] paths`, chyba że to jeden i ten sam plik; liczy się suma globów z konfiguracji bieżącej, z punktu rozwidlenia i z `--base`, PR wejścia pod reguły jest zwolniony, a nieznany `--base` albo nieczytelna konfiguracja (lub `.masz` jako dowiązanie) to `UNMEASURED`. Pozostałe pliki kontroli (`REVIEWED_GATES`: m.in. `clippy.toml`, `ruff*.toml`, `tests/docs.rs`, `gdlintrc`) oraz zmienione albo nieczytelne tabele lintów w `Cargo.toml` i `pyproject.toml` dają tylko uwagę `note U9` (w `--json` pole `notes`), którą rozstrzyga recenzentka: poluzowanie to Z3. Manifest objęty `[trace] code` liczy się w całości jako kod, więc sama zmiana jego lintów razem z plikiem z listy to błąd. Dowiązań symbolicznych U9 nie analizuje, a bez `--base` porównuje zmiany niezatwierdzone z `HEAD`, dlatego CI zawsze podaje `--base` |

Wyjście: linia `KOD ścieżka: opis` na każde znalezisko (`UNMEASURED` wypisane w opisie), linie `note KOD ścieżka: opis` z uwagami dla recenzenta (U9: zmieniony plik kontrolny spoza zamkniętej listy; to nie jest błąd ani `UNMEASURED`), potem podsumowanie
`masz check: P/N rules passed, E errors, U unmeasured`. `--json` daje to samo maszynowo (`ok`, `summary`, `rules`; każda reguła ma też `notes`, listę uwag).
Kod wyjścia 1 przy każdym błędzie lub `UNMEASURED`, inaczej 0. `--base` bez wartości oznacza `origin/<gałąź>`
z `[repo] default_branch` (domyślnie `main`); gdy git jej nie czyta, L0 (`UNMEASURED`) wskazuje ten klucz.

### Dług początkowy

Repo, które wchodzi pod reguły z istniejącymi naruszeniami U2, U3 lub L7, zapisuje je w pliku bazowym
`.masz/baseline.json` (`masz baseline --write`): lista wpisów `{"code", "path", "key"}`, gdzie `key` to identyfikator
scenariusza, a przy L7 brak: `file`, `components`, `flow` albo `connection:<koniec tak, jak zapisany w pliku połączeń>`. `masz check` nie zgłasza znalezisk z pliku bazowego, ale U0 zgłasza błąd, gdy plik bazowy rośnie
względem `--base` (nowy wpis) albo zawiera wpis, którego naruszenie już nie występuje (trzeba go usunąć). Plik może
więc tylko maleć. Inne reguły i `UNMEASURED` nie mogą trafić do pliku bazowego; wpisu reguły, która w tym przebiegu
czegoś nie zmierzyła, `masz check` nie uznaje za naprawiony.

L7 włącza się osobno, więc jej wejście liczy się tak samo jak wejście pod reguły: gdy konfiguracja w `--base` nie ma
L7 włączonej, nowe wpisy L7 nie są wzrostem, a U0 wypisuje uwagę `note U0` z ich liczbą dla recenzenta. Wyłączenie włączonej reguły jest
błędem L7; `.masz/config.toml` to plik bramki (U9), więc zmiana ustawień nie idzie razem z kodem.

Pierwsze dodanie pliku razem z `.masz/config.toml` (w `--base` nie ma żadnego z nich) jest wejściem pod reguły
i nie jest wzrostem; w repo, które ma już `.masz/config.toml`, nowy plik bazowy z wpisami jest wzrostem. Usunięcie pliku
w jednym PR i dodanie większego w następnym obchodzi tę zasadę; taki PR zmienia dług i wymaga przeglądu człowieka.

### Consequences

- Dobre, bo brak `--base` albo `--junit` w CI od razu widać jako czerwony wynik, a nie cichy brak sprawdzenia.
- Dobre, bo każdą regułę pokrywa test, który pokazuje, że łapie naruszenie.
- Złe, bo lokalne uruchomienie w repo z otwartymi zmianami albo niepustym długiem wymaga `--base`.

### Confirmation

Testy w `tests/test_check.py` (L0, L1, L3-L6), `tests/test_architecture.py` (L7 i jej wpisy w pliku bazowym), `tests/test_trace.py` (U1-U4, U6), `tests/test_acceptance.py` (U0, U5)
`tests/test_closing.py` (U1 bez scenariusza, U5 w archiwum, U6 zbudowana zmiana i notatka recenzji, U7),
`tests/test_review.py` (`masz akceptuj` i `masz zamknij`: inny model, recenzja bezpieczeństwa przy Z3),
`tests/test_small.py` (U5 i `masz akceptuj` przy małej zmianie),
`tests/test_zamknij.py` (`masz zamknij` i treść w U7)
i `tests/test_negative.py` (U9, odmowa `masz akceptuj` przy modelu autorki oraz tabela
prób N1-N10 z testem dla każdej):
każda reguła ma test łapiący naruszenie, a `UNMEASURED` ma test, że oblewa. Repo maszynowni sprawdza samo siebie
w CI (`uv run masz check`).

## Pros and Cons of the Options

### `UNMEASURED` jako ostrzeżenie

- Dobre, bo mniej czerwonych przebiegów przy niepełnej konfiguracji.
- Złe, bo brak pomiaru wygląda na zgodność, a ostrzeżenia z czasem przestają być czytane.
