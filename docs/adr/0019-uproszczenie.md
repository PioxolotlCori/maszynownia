---
status: amended by ADR-0020, ADR-0021
date: 2026-12-26
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check U2-U7, U9 i masz akceptuj w nowej postaci, masz zamknij (po scaleniu kroków z docs/roadmapa.md); recenzja na innym modelu niż autorka
---

# ADR 0019: Uproszczenie - mała zmiana, recenzja jako notatka, mniej blokad

Zmieniony przez [ADR 0021](0021-inny-model-wystarcza.md) (2026-12-30): `.masz/zalegle-recenzje.md` zostaje tam, gdzie jest, nazwy
modeli porównuje się dokładniej, a notatka przy Z3 mówi o wyniku recenzji bezpieczeństwa.

Zastępuje w całości [ADR 0008](0008-kontrakt-tury.md) (tury), [ADR 0013](0013-opis-stanu-zastanego.md) (opis stanu
zastanego) i [ADR 0015](0015-recenzja-zastepcza.md) (recenzja zastępcza). Zmienia częściowo
[0002](0002-reguly-masz-check.md) (L1, L2, L5, U5, U6, U8, U9), [0006](0006-akceptacja.md) (dowód, haki, sesja etapu),
[0010](0010-kontrakt-danych-procesu.md) (`proces.json`), [0012](0012-role-i-sesja-etapu.md) (sesja etapu, tura
analityczki), [0014](0014-samodzielnosc-i-klasy-z.md) (N4, N8, kto recenzuje), [0017](0017-z3-przyjmuje-agentka.md)
(kto recenzuje Z3) i [0018](0018-godot-gut-i-skaner-gdscript.md) (bramki Godota). Gdzie starsze ADR mówią „inny
dostawca”, czytaj „inny model niż autorka”. Kod przechodzi na te zasady krokami z [planu](../roadmapa.md); do scalenia
kroku obowiązuje to, co sprawdza kod.

Decyzja właściciela repo z 2026-12-26, dosłownie:

> „uprościć całość (krótka droga dla małych zmian, zapis »kto sprawdził« jako zwykła notatka, reguła »ustawienia
> kontroli osobno od kodu« tylko dla najważniejszych plików, nieużywane blokady znikają; recenzja na innym modelu
> zostaje)”

## Context and Problem Statement

Numery, znaczniki, wynik testu i sumy przyjętych plików działają i są tanie. Reszta kosztuje więcej, niż daje. Pomiar
z 2026-12-26 na 10 repozytoriach usług (48 zmian, otwarte i zamknięte):

- mała zmiana ma tyle samo plików co duża: 2-4 scenariusze to 9-10 plików i 194-373 linie dokumentów;
- werdykt i wiersze `ZGODNE` pisze ta sama strona, którą mają kontrolować (często z dopiskiem „samokontrola”), a ich
  składnię sprawdza prawie 600 linii kodu (`provenance.py`, `verdict.py`);
- U9 ma 584 linie w trzech plikach, a skrypt wołany z CI i `allow` w kodzie i tak ją omijają;
- opisu stanu zastanego, `docs/specs/`, pliku długu i dowiązań symbolicznych nie używa żadne repo, a tur tylko stare
  zapisy dwóch zamkniętych zmian; haki nie działają, bo wtyczki nie ma na komputerze, na którym pracują agentki.

## Decision Outcome

### Mała zmiana

- **Znak:** linia `**Tryb**: mała` w `proposal.md`. Bez niej zmiana jest pełna, więc istniejące zostają pełne.
- **Pliki:** `proposal.md` (po co, `**Klasa**:`, `Autorka:`), delta `specs/<zdolność>/spec.md`, `tasks.md`
  i `akceptacja.yaml` od `masz`. Bez `design.md`, `stan.md`, werdyktów i retrospektywy. Delta i zadania zostają osobno,
  bo
  tak czytają je OpenSpec, U1, U6 i sumy.
- **Jedno przyjęcie:** `masz akceptuj <id> --kto <model> --dowod "<notatka>"` bez `--etap` zapisuje naraz wpisy `spec`
  i `plan`. Format pliku i etapy bez zmian, więc U5, U7 i `masz-stan/1` też.
- **Próg:** najwyżej 8 scenariuszy w delcie (`MODIFIED` liczy się z całym blokiem). Próg 5 objąłby 3 z 48 zmian, 8
  obejmuje
  8, a 10 obejmuje 11. Liczba stoi w jednym miejscu w kodzie.
- **Niedozwolona**, gdy klasa to Z3 (każdy wyzwalacz z ADR 0014) albo linii klasy brak, gdy scenariuszy jest więcej niż
  8
  i gdy delta ma `REMOVED` albo `RENAMED` (usunięcie wymagania nie ma scenariuszy, więc próg by go nie widział). Pilnują
  tego `masz akceptuj` i U5. Recenzentka może zażądać pełnej drogi, np. gdy jedną zmianę pocięto na kilka.
- To pomoc dla uczciwej autorki, nie zabezpieczenie: klasę wpisuje autorka, próg liczy się na zmianę, a nie na PR, a
  pełna
  droga nie ma w CI dodatkowego wymogu. Nadużycie wyłapuje recenzja.
- PR bez zmiany zachowania idzie jak dotąd bez katalogu zmiany (ścieżka krótka z ADR 0014).

### Zamknięcie: `masz zamknij <id> --recenzja "<kto>: <wynik>"`

Dla małej i pełnej zmiany, w tym samym PR co budowa. Odmawia, gdy przyjęcie jest nieaktualne, zadanie nieodhaczone albo
scenariusz nie ma testu. Potem bez udziału agentki: nakłada deltę na specyfikację główną, przenosi katalog do
`archive/<data>-<id>`, poprawia linki względne w przeniesionych plikach, przelicza sumy (treść sprawdzona przed
przeniesieniem, `kto`, `kiedy`, `dowod` bez zmian) i zapisuje `recenzja.md`. Poprawka linków psuła dotąd sumy i
wymuszała
ponowne przyjęcie. U7 porównuje potem w CI treść: blok wymagania w specyfikacji głównej ma być taki jak w delcie z
archiwum
(poza linkami), a usunięte wymaganie ma zniknąć. Dotąd sprawdzało tylko, czy delta wymienia jego ID. Nowa zdolność
wymaga `--cel "<zdolność>: <zdanie>"` (`## Purpose`). `openspec archive` nadal wolno użyć i jest
potrzebne przy `RENAMED`, którego `masz zamknij` nie obsługuje.

Odmawia też, gdy wymaganie z `MODIFIED` albo `REMOVED` ma w specyfikacji głównej inny blok niż w ostatnim
commicie, który zmienił `akceptacja.yaml` zmiany (bez tego commita: niż w `HEAD`); po rebase, który przepisał ten
commit na nowszą specyfikację główną, takiej różnicy nie wykryje.

### Zapis recenzji

- **Recenzja na innym modelu niż autorka zostaje obowiązkowa**: specyfikacja i plan (w małej zmianie razem) oraz cały
  diff. Przy Z3 to recenzja bezpieczeństwa. Inny dostawca jest mile widziany, nie wymagany, także przy Z3.
- **Zapis to notatka, nie dowód:** `kto` i `dowod` w `akceptacja.yaml` (dowolny niepusty tekst: wynik, data, uwagi),
  a dla diffu `recenzja.md` w archiwum. Plików `werdykt-*.md` i `werdykty.md` nowe zmiany nie mają.
- `masz akceptuj` odmawia, gdy nie ma linii `Autorka:` (w `stan.md` albo `proposal.md`) lub gdy `--kto` to ten sam
  model.
  Porównuje nazwy bez dostawcy i wielkości liter. To ochrona przed pomyłką; w CI się nie powtarza.
- `.masz/zalegle-recenzje.md` znika: `masz` go nie czyta, a recenzja na innym modelu jest pełnoprawna. Repo usuwa
  plik po podniesieniu wersji; przy starej wersji U5 jeszcze go wymaga.
- Zgoda właściciela przy produkcji klienta zostaje (ADR 0011 i 0017), z cytatem i datą w notatce.

### U9: zamknięta lista plików

Błędem jest zmiana kodu (`[trace] code` bez `[trace] tests`) razem z którymś z plików:

- `.woodpecker.yaml`, `.woodpecker.yml`, `.woodpecker/**`, `.github/workflows/**`, `.gitlab-ci.yml`,
- `.masz/config.toml`, `.masz/wersje.toml`,
- `**/.gitleaks.toml`, `**/.gitleaksignore`, `**/security-ignore.toml`, `**/deny.toml`, `**/.deny.toml`, `**/.trivyignore*`,
  `**/trivy.yaml` (wyłączają skan sekretów i podatności; plików trivy dotąd na liście nie było),
- `**/.config/nextest.toml`, `**/.cargo/config.toml`, `**/.cargo/config` (dawna nazwa, Cargo dalej ją czyta),
  `**/addons/gut/**`, `**/gut_post_run.gd`, `**/.gutconfig.json`
  (z nich powstaje wynik testów, na którym stoi U4),
- to, co repo samo dopisze w `[gates] paths`.

Pozostałe dzisiejsze pliki kontroli (`clippy.toml`, `ruff*.toml`, `tests/docs.rs`, `gdlintrc`, `override.cfg` itd.) i
zmiana tabel lintów w `Cargo.toml` albo `pyproject.toml` dają uwagę `note U9`, nie błąd: recenzentka ocenia,
czy to poluzowanie (wtedy Z3), i rozstrzyga każdą uwagę w notatce recenzji. Globy kodu i `[gates] paths` to dalej suma
konfiguracji bieżącej i tej z `--base`, żeby
PR nie zawęził ich sam dla siebie; PR wejścia pod reguły dalej jest zwolniony. Znikają: analiza dowiązań, wyjątek
nowego crate'a i wyjątek naprawy manifestu, bo manifest już nie blokuje.

### Scenariusz z odhaczonego zadania ma test (U6)

Scenariusz delty wymieniony w linii `- [x]` otwartej zmiany musi mieć test ze znacznikiem; że test przeszedł, sprawdza
już
U4, które obejmuje wszystkie znaczniki. Zadanie bez gotowego testu zostaje nieodhaczone; to nie zmienia sum. Reguła
należy do U6, nie U2, żeby takiego braku nie dało się wpisać do pliku długu.

### Co znika, co zostaje

| Reguła | Po zmianie |
| --- | --- |
| L0, L3, L4, L6 | bez zmian |
| L1, L2 | L2 znika; `docs/specs/**` wypada z listy L1, więc taki plik jest po prostu błędem L1 |
| L5 | bez etykiet niepewności (były tylko dla U8) |
| U0, U1, U2, U3, U4 | bez zmian; U0 zostaje jako wejście dla istniejącego repo |
| U7 | dochodzi porównanie treści z deltą z archiwum |
| U5 | sumy i „przyjęcie przed kodem” zostają; znika sprawdzanie werdyktu (N4); dochodzą warunki małej zmiany |
| U6 | dochodzi test dla odhaczonego zadania; w archiwum wystarczy niepusty `recenzja.md` albo dawny `werdykty.md` |
| U8 | znika razem z komendą `opisz` i agentką `inwentaryzatorka` |
| U9 | lista wyżej, reszta to uwagi |

Znikają też: haki H1-H3 i katalog `hooks/`, `masz hook`, `masz tura`, `MASZ_SESJA_ETAPU`. Weryfikatorka zgodności
przestaje być krokiem po każdym zadaniu; zgodność ze scenariuszami sprawdza recenzja całego diffu.
Kontrakt `masz-stan/1` zostaje bez zmian; `proces.json` traci etap, rolę i bramki, więc przechodzi na `masz-proces/3`.

### Które kontrole słabną

| Co słabnie | Ryzyko | Co chroni dalej | Wyzwalacz powrotu |
| --- | --- | --- | --- |
| Z3 bez wymogu innego dostawcy i bez sprawdzania sekcji bezpieczeństwa | wspólne ślepe plamy jednej rodziny modeli; brak recenzji bezpieczeństwa widać tylko w notatce | inny model, zielone CI, opis `Z3: co i dlaczego` w PR | błąd w scalonej zmianie Z3, który inny dostawca wykazał po fakcie |
| treść werdyktu i dowodu nie jest sprawdzana | notatka „przyjęte” bez recenzji | tak samo było przy zmyślonym werdykcie; recenzja i opis PR | zmiana scalona bez recenzji: wtedy recenzję uruchamia CI własnym kluczem, a nie wraca składnia |
| lint i `tests/docs.rs` razem z kodem | poluzowanie ukryte w dużym PR | uwaga `note U9`, którą recenzentka musi rozstrzygnąć | poluzowanie scalone mimo uwagi: plik wraca na listę błędów |
| dowiązania poza U9 | potok jako dowiązanie do pliku spoza listy | recenzja; dziś żadne repo ich nie ma | pierwsze dowiązanie do pliku kontroli |
| mała zmiana ma jedno przyjęcie i nie ma projektu technicznego | duża zmiana pocięta na małe | próg, zakaz Z3, recenzja diffu | dwie małe zmiany z rzędu poprawiane po scaleniu z powodu złego projektu |
| brak haków i tur | agentka zmieni przyjęty plik albo plik spoza zadania | U5 w CI (sumy), recenzja diffu | U5 zacznie często oblewać z tego powodu |
| sesja etapu może sama wpisać przyjęcie | autorka przyjmuje własną specyfikację | odmowa przy tym samym modelu, recenzja diffu | przyjęcie wpisane przez autorkę trafia na `main` |
| L5 bez etykiet niepewności | domysł zapisany w specyfikacji jak fakt | recenzja specyfikacji | takie zdanie wyłapane po scaleniu |
| brak wierszy `ZGODNE` | zadanie odhaczone bez zrobienia | U6 z testem scenariusza, recenzja diffu | odhaczone, a niezrobione zadanie na `main` |

### Zgodność z istniejącymi zmianami

Usunięcie sprawdzeń nie może zaczerwienić niczego, co jest zielone. Zaostrzenia są cztery: test dla odhaczonego zadania
(0 braków w 16 otwartych zmianach 10 repozytoriów i w 39 starszych stanach `main` siedmiu z nich), warunki małej
zmiany (linii `**Tryb**` nie ma żadna z 48 zmian), `docs/specs/` (nie ma w żadnym repo usługi) i treść w U7, która dotyczy
tylko
archiwów z bieżącego diffu. Ręcznych poprawek nie trzeba; pliki trivy na liście U9 działają od następnego PR-a.

### Consequences

- Dobre: mała zmiana ma 4 pliki do zamknięcia zamiast 9-10 i jedno przyjęcie; zamknięcie to jedno polecenie.
- Dobre: znika około 1,7 tys. z 5,3 tys. linii kodu (dojdzie kilkaset) i słownik modeli, który starzał się z każdym
  nowym modelem.
- Złe: `masz` nie dowodzi, że recenzja się odbyła. Nie dowodził i wcześniej, ale teraz pomija też brak jej szczegółów.
- Złe: `masz zamknij` nakłada deltę własnym kodem; błąd zepsułby specyfikację główną. Pilnują tego U1, U2 i U7
  oraz próba na prawdziwych archiwach przed wydaniem.

### Confirmation

Testy przy każdym kroku [planu](../roadmapa.md); `tests/test_contract.py` pilnuje zgodności reguł, ADR i `proces.json`.

## Considered Options

- Uproszczenie całości (wybrane przez właściciela).
- Bez zmian: koszt małych zmian i spór o składnię werdyktów zostają.
- Recenzja uruchamiana przez CI własnym kluczem: prawdziwy dowód, ale nowy sekret i więcej kodu; wraca z wyzwalaczem
  wyżej.
