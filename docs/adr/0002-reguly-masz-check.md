---
status: amended by ADR-0019
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check L0, L1, L3-L6, U0-U7, U9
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

Wybrana opcja: L0, L1, L3-L6 (E0), U0-U6 (E1), U7 (E2.2) i U9 (N8, [ADR 0014](0014-samodzielnosc-i-klasy-z.md)), `UNMEASURED` oblewa. Zasada: „nie zmierzono” nigdy nie znaczy „zaliczono”.

| Kod | Chroni przed | Mierzone |
| --- | --- | --- |
| L0 | fałszywym zaliczeniem, gdy nie da się czytać repo lub konfiguracji | `git rev-parse` w katalogu (poza repo: `UNMEASURED`) i poprawność `.masz/config.toml` (nieznany klucz = błąd; tabela `[klasy]` = błąd z odesłaniem do ADR 0014; `[repo] default_branch` musi być nazwą gałęzi; `[gates] paths` to lista globów) |
| L1 | zaśmiecaniem `docs/` treścią, której generator dokumentacji nie powinien widzieć | każdy plik w `docs/` pasuje do listy dozwolonych ścieżek (domyślne + `[layout] docs_allow`) |
| L3 | commitowaniem notatek roboczych jako dokumentacji | słowa segmentów ścieżek w `docs/` i `openspec/` (poza `openspec/changes/`) wobec wzorców `notatk*`, `szkic*`, `draft*`, `todo*`, `dziennik*`, `wip`, `scratch`, `tmp` (+ `[layout] scratch_words`) |
| L4 | wyciekiem pamięci roboczej sesji do git | brak plików `.masz/tmp/**` w indeksie git i `git check-ignore --no-index` dla `.masz/tmp/` |
| L5 | mieszaniem obowiązującego kontraktu z deltami i plikami pobocznymi oraz specyfikacją bez celu po archiwizacji | w `openspec/specs/` tylko pliki `<capability>/**/spec.md`. Nagłówek `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` w głównej specyfikacji to błąd. Błędem jest też tekst zastępczy `TBD - created by archiving`, który `openspec archive` wpisuje w `## Purpose` nowej zdolności. |
| L6 | ADR-ami, do których nie da się odwołać ani ufać | nazwa `NNNN-slug.md`, numer unikalny, `status:` z MADR (`proposed`, `rejected`, `accepted`, `deprecated`, `superseded by ADR-NNNN`, `amended by ADR-NNNN` przy częściowej zmianie) we frontmatter |

Doprecyzowania względem pierwszej propozycji:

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
| U0 | długiem, który rośnie albo udaje, że jest | `.masz/baseline.json`: poprawny format, tylko U2/U3, brak nieaktualnych wpisów, brak nowych wpisów względem pliku w `--base` (niepusty plik bez `--base`: `UNMEASURED`); brak pliku w `--base` to wejście pod reguły tylko wtedy, gdy w `--base` nie ma też `.masz/config.toml` (jak w U7), a w repo już objętym regułami każdy wpis nowego pliku jest wzrostem |
| U1 | specyfikacją bez identyfikatorów i literówkami w formacie | w `openspec/specs/**/spec.md` i deltach otwartych zmian (`ADDED`, `MODIFIED`): dokładnie jedna linia `**ID**: PREFIKS-NNN` na wymaganie, co najmniej jeden scenariusz na wymaganie (OpenSpec odrzuca wymaganie bez scenariusza), ID unikalne, scenariusze `ID.n` należące do swojego wymagania i unikalne; `MODIFIED` powtarza ID wymagania z głównej specyfikacji (ADR 0004); dwie otwarte zmiany nie dodają tego samego ID; prefiks ID należy do jednej zdolności (dwie różne `specs/<cap>` z tym samym prefiksem = błąd) |
| U2 | ustaleniem bez testu | każdy scenariusz z `openspec/specs/` ma znacznik `spec: ID` w plikach `[trace] tests` |
| U3 | testem osieroconym po usunięciu lub zmianie wymagania | każdy znacznik wskazuje scenariusz z głównej specyfikacji albo z delty otwartej zmiany |
| U4 | testem, który istnieje, ale nie działa albo jest wyłączony | test ze znacznikiem w raporcie `--junit` jako zaliczony (nie pominięty, nie oblany, nie brakujący); bez `--junit`: `UNMEASURED`, chyba że `[trace] junit = "optional"` albo `--local` (tylko lokalnie); nieczytelny raport: `UNMEASURED`. Dopasowanie przypadku: identyfikator w nazwie przypadku albo nazwa testu z tego samego pliku. Pliki `.rs` (decyzja właściciela 2026-12-19 po recenzji kroku 3): własny skaner źródła zamiast `[trace] test_def` (atrybuty w wielu liniach i po kilka w linii, komentarze na końcu linii, `mod nazwa { ... }` wewnątrz pliku); znacznik należy do testu, w którego treści albo w komentarzach tuż nad atrybutami stoi, a poza testem = błąd; przypadek musi mieć dokładnie `classname` = binarka testowa z najbliższego `Cargo.toml` z `[package]` (`<pakiet>` dla biblioteki, `<pakiet>::bin/<nazwa>`, `<pakiet>::<test integracyjny>`, nazwa pakietu bez zamiany `-` na `_`, jak w nextest) i dokładnie `name` = ścieżka modułu z pliku, moduły wewnątrz pliku i nazwa funkcji, nigdy prefiks; test ze statycznym `#[ignore]` (też `#[ignore = "..."]` i `#[cfg_attr(..., ignore)]`) jest oblany niezależnie od raportu (pominięty = oblany, N6); test, którego oczekiwany przypadek ma też inna definicja testu (oznaczona albo nie, np. bliźniak pod innym `#[cfg]`; liczone po wszystkich plikach `.rs` z `[trace] tests`) = błąd „niejednoznaczny”; testy w szablonach `macro_rules!` (ciało w `{}`, `()` albo `[]`) nie są definicjami (ich ścieżka zależy od miejsca wywołania), więc znacznik w szablonie jest poza testem; plik modułu pod `src/` w pakiecie z biblioteką i binarką należy do biblioteki; jawny `[[bin]]`/`[[test]]` zastępuje cel wykryty automatycznie dla tego samego pliku; plik bez pakietu albo poza celami Cargo = błąd. Test wyłączony przez `#[cfg(...)]` nie trafia do raportu, więc jest brakujący (oblany). Pliki `.gd` ([ADR 0018](0018-godot-gut-i-skaner-gdscript.md)): własny skaner; znacznik tylko w komentarzu w treści `func test_...` albo tuż nad nią, przypadek GUT musi mieć dokładnie `classname` = ścieżka skryptu od najbliższego `project.godot` (z klasą wewnętrzną) i `name` = funkcja, a zaliczony jest tylko `status="pass"` (test bez asercji = oblany); asercja w `before_each` albo `after_each` tej samej klasy = oblany, bo GUT dolicza ją do testu. `masz stan` pokazuje ten sam werdykt |
| U5 | budową przed akceptacją, cichą zmianą specyfikacji lub planu po akceptacji i zmianą wpisaną od razu do archiwum | sumy z `akceptacja.yaml` wobec plików zmiany; diff `--base` z kodem (`[trace] code`), który dotyka katalogu zmiany, wymaga wpisów `spec` i `plan` (ADR 0006); zmiana zarchiwizowana w tym diffie (bez `--base`: każda w archiwum) ma wpis `spec` (i `plan`, gdy ma `tasks.md`) zgodny z sumami, a z deltą i bez `tasks.md` (sprawdzane z `--base`) przechodzi tylko, gdy diff nie ma kodu, a delta wyłącznie dodaje wymagania; mała zmiana (`**Tryb**: mała`) spełnia warunki z ADR 0019, a inna wartość tej linii to błąd; otwarte zmiany bez `--base`: `UNMEASURED`. Treść `kto` i `dowod` nie jest sprawdzana ([ADR 0019](0019-uproszczenie.md)) |
| U6 | wymaganiem zgubionym między specyfikacją a planem, zbudowaną zmianą bez zamknięcia i zamknięciem niedokończonej zmiany albo bez notatki recenzji | każdy scenariusz z delty występuje w linii zadania `tasks.md` (gdy `tasks.md` istnieje); identyfikator scenariusza poza linią zadania (podpunkt, opis) = błąd, bo nie jest liczony; scenariusz z delty w linii `- [x]` otwartej zmiany ma test ze znacznikiem (poza plikiem bazowym); otwarta zmiana z kompletem odhaczonych zadań = błąd („zbudowana = do zamknięcia”: `zamknij` w tym samym PR co budowa); zmiana zarchiwizowana w tym diffie (bez `--base`: każda w archiwum) nie ma otwartych zadań i ma `recenzja.md` (albo dawny `werdykty.md`) z treścią poza nagłówkami i pustymi liniami |
| U7 | specyfikacją główną zmienioną albo dopisaną wprost, bez delty i akceptacji | wymaganie dodane, zmienione albo usunięte w `openspec/specs/` względem `--base` ma swój ID albo nazwę w delcie tej zdolności w zmianie zarchiwizowanej w tym diffie z wpisem `spec`; bez `--base` przy niepustej specyfikacji głównej: `UNMEASURED`; `--base` bez `.masz/config.toml` (repo wchodzi pod reguły w tym diffie): pomijana |
| U9 | poluzowaną bramką ukrytą w PR-ze z kodem (N8, N9) | diff `--base` nie dotyka naraz plików bramek i `[trace] code`. Pliki bramek: potoki CI w korzeniu (`.woodpecker*`, `.github/workflows/**`, `.gitlab-ci.yml`), w dowolnym katalogu konfiguracje narzędzi (`clippy.toml`, `deny.toml`, `rustfmt.toml`, `.cargo/config(.toml)`, `.config/nextest.toml`, `ruff*.toml`, `mypy.ini`, `eslint.config.*`, `eslint.standard.*`, `.eslintrc*`, `.markdownlint*`, `.gitleaks.toml`, `.gitleaksignore`, `security-ignore.toml`, `standard.toml`, `tests/docs.rs`, `gdlintrc`, `gdformatrc`, z kropką na początku też; dla Godota `override.cfg`, `.gutconfig.json`, `gut_post_run.gd` i `addons/gut/**`) oraz `.masz/config.toml`, `.masz/wersje.toml` (ADR 0016), plus `[gates] paths` (dopisuje, nie usuwa). Nie są bramkami pliki długu (`.masz/baseline.json`: spłata idzie razem z kodem, wzrost łapie U0; baseline standardu pilnuje sam standard) ani retrospektywy (`.masz/retro/**`, pisane w tym samym PR-ze co kod). Dowiązań symbolicznych U9 nie analizuje (decyzja właściciela 19.12.2026): każde zmienione dowiązanie (dodane, usunięte, przepięte, z indeksu albo z punktu rozwidlenia) i każda ścieżka, na którą albo w głąb której wskazuje jakiekolwiek dowiązanie (cele wewnątrz repo), jest bramką; dowiązanie zmienia się więc razem z kodem tylko w osobnym PR-ze (czasem fałszywy alarm, za to bez obejść przez łańcuchy i katalogi). Cel liczy się jak w systemie plików: `..` za dowiązanym katalogiem idzie w górę od jego celu, cel `.` (korzeń) albo ponad 8 skoków = całe repo jest bramką. Plik, który jest bramką, a pasuje do `[trace] code`, liczy się też jako kod (dowiązanie do `src` ani `[gates] paths` obejmujące kod nie chowają kodu); sam jeden taki plik, którego nie da się podzielić (nie manifest albo manifest, który jest bramką w całości), jest PR-em bramki i przechodzi. Konfiguracja i dowiązania są brane z punktu rozwidlenia i z `--base` (różnią się, gdy gałąź odbiła wcześniej). Pliki testów (`[trace] tests` obu konfiguracji naraz) nie są kodem, więc bramka może iść z własnym testem. Wyjątek: PR, który wchodzi pod reguły (ani w punkcie rozwidlenia, ani w `--base` nie ma `.masz/config.toml`), przechodzi U9, bo przeniesienie usługi na szablon zmienia bramki i kod naraz; `.masz` albo `.masz/config.toml` jako dowiązanie w punkcie rozwidlenia = `UNMEASURED`, nie wyjątek. Globy kodu i bramek to suma konfiguracji bieżącej i tej z punktu rozwidlenia (plik ze starszego formatu = jego `[trace] code`, `[trace] tests` i `[gates] paths`; nieczytelny TOML = wartości domyślne i `UNMEASURED`), więc PR nie zawęża ich sam dla siebie. `Cargo.toml` i `pyproject.toml` są bramką tylko, gdy zmienia się ich tabela lintów (`[lints]`, `[workspace.lints]`, `[tool.ruff]`, `[tool.mypy]`, porównanie z wersją w punkcie rozwidlenia; puste tabele nadrzędne nie liczą się jako reszta), a kodem tylko, gdy zmienia się reszta; zwykła zmiana zależności nie jest bramką. Wyjątek dla nowego crate'a: nowy `Cargo.toml` członka workspace'u, którego jedyną tabelą lintów jest dokładnie `[lints]` z jednym kluczem `workspace = true` (także zapisany jako `lints = { workspace = true }` albo `lints.workspace = true`), nie jest zmianą bramki, bo dziedziczy zatwierdzoną politykę lintów głównego workspace'u. Warunki: pliku nie ma ani w punkcie rozwidlenia, ani w `--base`; w tym samym diffie nie jest usuwany żaden inny `Cargo.toml` (przeniesienie crate'a, `git mv`); to nie jest korzeniowy `Cargo.toml`; manifest nie ma klucza `workspace` na najwyższym poziomie ani w `[package]`; między korzeniem repo a nim nie ma innego `Cargo.toml` z `[workspace]`; korzeniowy `Cargo.toml` jest czytelny i ma tabelę `[workspace.lints]`; korzeń albo `Cargo.toml` przodka, który jest dowiązaniem albo nieczytelny, wyłącza wyjątek; `Cargo.toml` zamieniony na katalog liczy się jak usunięty; plik ani katalog po drodze nie jest dowiązaniem; każda wersja pliku jest poprawnym UTF-8 i TOML. Każda zmiana `[workspace.lints]` (także dopisanie `allow`), zmiana `[lints]` w istniejącym manifeście, inne linty w nowym manifeście, ścieżka z `[gates] paths` i `pyproject.toml` zostają bramką. Nieczytelny TOML albo manifest, który nie jest poprawnym UTF-8 = jedno i drugie; wyjątek naprawy: PR, który zmienia wyłącznie manifesty (`Cargo.toml`, `pyproject.toml`; żaden inny plik, także README, żaden z `[gates] paths`), z których każdy istnieje w punkcie rozwidlenia i w `--base` jako poprawny UTF-8, ale niepoprawny TOML, a po zmianie jest zwykłym plikiem w poprawnym UTF-8 i TOML-u (nie dowiązaniem, nie pod dowiązanym katalogiem), jest PR-em bramki klasy Z3 (recenzja osobno) i przechodzi, gdy jego tabele lintów (te same, które U9 traktuje jako bramkę) są równe tabelom pierwszego rodzica commitu, który manifest zepsuł. Commit psujący jest szukany osobno od punktu rozwidlenia i od `--base` po głównej linii (`git log --first-parent --topo-order`, co najwyżej 50 commitów dotykających pliku): pierwszy, w którym manifest jest nieczytelny (niepoprawny TOML albo bajty spoza UTF-8), a u pierwszego rodzica czytelny (pusty poprawny manifest jest czytelny; brak pliku nie jest). Punkt rozwidlenia musi leżeć na głównej linii `origin/<[repo] default_branch>` (`git rev-list --first-parent`; CI podaje jako `--base` właśnie punkt rozwidlenia, który nie musi na niej leżeć, np. po commicie z gałęzi scalonej `--no-ff`); gdy nie leży albo ref nie da się odczytać, naprawa jest odmową, a komunikat to mówi. Manifest musi być nieczytelny także na końcówce `origin/<[repo] default_branch>` (main jest teraz zepsuty; gdy jest czytelny, to nie naprawa, tylko zwykła ocena U9: PR odbity od starego zepsucia nie może cofnąć zaostrzenia, które main dostał po naprawie). W przebiegu po pchnięciu (`--base` = poprzednia końcówka) HEAD jest świeżo scalonym commitem, a `origin/<default_branch>` wskazuje na niego; gdy HEAD leży na głównej linii, nie jest żadnym z porównywanych commitów (punkt rozwidlenia, `--base`), a manifesty w drzewie roboczym są takie jak w HEAD, końcówką do sprawdzenia „main zepsuty teraz” jest pierwszy rodzic HEAD, czyli main tuż przed scaleniem (także przy squashu); w przebiegu dla PR-a HEAD nigdy nie leży na głównej linii i nic się nie zmienia. Założenie o refie: w przebiegu dla PR-a gałąź docelowa jest zawsze pobrana (`fetch-target-branch`: `git fetch origin -- <gałąź>` tworzy `origin/<gałąź>`; krok bez niej i tak pada), a w przebiegu po pchnięciu plugin-git (2.12.1) pobiera `git fetch --no-tags origin +<ref>:` ze `<ref>` = `PLUGIN_REF` (`refs/heads/<gałąź>`), co zakłada `origin/<gałąź>` przy okazji (sprawdzone lokalnie na gitcie; nie sprawdzone w potoku Woodpeckera); gdy refu nie ma, naprawa jest odmową (komunikat to mówi), a potok powinien zawierać `git rev-parse --verify origin/<gałąź>`. Wyszukiwania od punktu rozwidlenia, od `--base` i od końcówki muszą znaleźć ten sam commit psujący, a nowa wersja musi mieć dokładnie tabele lintów jego pierwszego rodzica; tabele z różnych commitów nie mieszają się. Plik utworzony od razu zepsuty, przeniesiony, bez czytelnego przodka w zasięgu, linty inne niż przed zepsuciem (także te, które weszły przez scalenie gałęzi w już zepsuty plik albo przez commit pośredni scalonego PR-a), nowa wersja nadal nieczytelna, dowiązanie, usunięcie albo zamiana na katalog zostają bez zmian (bramka z kodem oblewa, a komunikat każe wziąć linty z commitu sprzed zepsucia i zmieniać je osobnym PR-em bramki). Założenie i granica zaufania: gwarancja dotyczy historii gałęzi domyślnej zbudowanej ze scaleń PR-ów (commit scalający, którego pierwszym rodzicem jest poprzedni koniec gałęzi, albo squash); bezpośrednie pchnięcia, fast-forward i rebase kładą commity PR-a na główną linię i leżą poza zakresem reguły, bo i tak omijają każdą bramkę (ochrony gałęzi nie da się włączyć w prywatnych repo bez płatnego planu, więc kto ma prawo zapisu, może wypchnąć cokolwiek; scalanie przez rebase jest wyłączone w ustawieniach repo). Wyzwalacz powrotu: włączenie ochrony gałęzi (wtedy regułę można zaostrzyć o weryfikację samych scaleń). Wyjście: wyjątek nie jest błędem ani znaleziskiem, ale `masz check` wypisuje wtedy linię `note U9 <ścieżka>: repair …`, a w JSON-ie pole `notes` reguły U9 (lista tekstów, puste, gdy nic nie ma), żeby recenzent widział, że to naprawa (zmiana klasy Z3, ADR 0014 i 0017); nieznany `--base`: `UNMEASURED`. Bez `--base` U9 porównuje zmiany niezatwierdzone z `HEAD` (to, co idzie do commita): lokalnie łapie mieszanie przed commitem, ale w CI bez `--base` po commicie przechodzi, dlatego CI zawsze podaje `--base` (punkt rozwidlenia PR-a albo poprzedni commit). Powód: poluzowanie bramki to Z3 i ma być widoczne w osobnym PR-ze; czy zmiana luzuje, ocenia recenzja |

Wyjście: linia `KOD ścieżka: opis` na każde znalezisko (`UNMEASURED` wypisane w opisie), linie `note KOD ścieżka: opis` z uwagami dla recenzenta (np. naprawa nieczytelnego manifestu w U9; to nie jest błąd ani `UNMEASURED`), potem podsumowanie
`masz check: P/N rules passed, E errors, U unmeasured`. `--json` daje to samo maszynowo (`ok`, `summary`, `rules`; każda reguła ma też `notes`, listę uwag).
Kod wyjścia 1 przy każdym błędzie lub `UNMEASURED`, inaczej 0. `--base` bez wartości oznacza `origin/<gałąź>`
z `[repo] default_branch` (domyślnie `main`); gdy git jej nie czyta, L0 (`UNMEASURED`) wskazuje ten klucz.

### Dług początkowy

Repo, które wchodzi pod reguły z istniejącymi naruszeniami U2 lub U3, zapisuje je w pliku bazowym
`.masz/baseline.json` (`masz baseline --write`): lista wpisów `{"code", "path", "key"}`, gdzie `key` to identyfikator
scenariusza. `masz check` nie zgłasza znalezisk z pliku bazowego, ale U0 zgłasza błąd, gdy plik bazowy rośnie
względem `--base` (nowy wpis) albo zawiera wpis, którego naruszenie już nie występuje (trzeba go usunąć). Plik może
więc tylko maleć. Inne reguły i `UNMEASURED` nie mogą trafić do pliku bazowego.

Pierwsze dodanie pliku razem z `.masz/config.toml` (w `--base` nie ma żadnego z nich) jest wejściem pod reguły
i nie jest wzrostem; w repo, które ma już `.masz/config.toml`, nowy plik bazowy z wpisami jest wzrostem. Usunięcie pliku
w jednym PR i dodanie większego w następnym obchodzi tę zasadę; taki PR zmienia dług i wymaga przeglądu człowieka.

### Consequences

- Dobre, bo brak `--base` albo `--junit` w CI od razu widać jako czerwony wynik, a nie cichy brak sprawdzenia.
- Dobre, bo każdą regułę pokrywa test, który pokazuje, że łapie naruszenie.
- Złe, bo lokalne uruchomienie w repo z otwartymi zmianami albo niepustym długiem wymaga `--base`.

### Confirmation

Testy w `tests/test_check.py` (L0, L1, L3-L6), `tests/test_trace.py` (U1-U4, U6), `tests/test_acceptance.py` (U0, U5)
`tests/test_closing.py` (U1 bez scenariusza, U5 w archiwum, U6 zbudowana zmiana i notatka recenzji, U7),
`tests/test_small.py` (U5 i `masz akceptuj` przy małej zmianie)
i `tests/test_negative.py` (U9, odmowa `masz akceptuj` przy modelu autorki oraz tabela
prób N1-N10 z testem dla każdej):
każda reguła ma test łapiący naruszenie, a `UNMEASURED` ma test, że oblewa. Repo maszynowni sprawdza samo siebie
w CI (`uv run masz check`).

## Pros and Cons of the Options

### `UNMEASURED` jako ostrzeżenie

- Dobre, bo mniej czerwonych przebiegów przy niepełnej konfiguracji.
- Złe, bo brak pomiaru wygląda na zgodność, a ostrzeżenia z czasem przestają być czytane.
