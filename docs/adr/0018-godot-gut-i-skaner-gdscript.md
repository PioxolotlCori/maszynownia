---
status: amended by ADR-0019
date: 2026-12-26
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check U4, U9; packs/godot
---

# ADR 0018: Godot - GUT i własny skaner GDScript

Zmieniony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
pliki Godota w U9 dają uwagę, nie błąd.

## Context and Problem Statement

Maszynownia ma obsługiwać gry w Godot 4.8 pisane w GDScript. Scenariusz trzeba powiązać z testem w pliku `.gd`
i z jego wynikiem w JUnit. Czym uruchamiać testy i jak dopasować wynik, żeby test pominięty, niewczytany albo bez
asercji nigdy nie pokrył scenariusza?

## Decision Drivers

- Działa z Godotem 4.8 bez okna i pisze JUnit XML.
- Wynik da się przypisać do dokładnie jednego testu.
- „Nie zmierzono” i „pominięto” nigdy nie znaczy „zaliczono”; jak najmniej własnego kodu.

## Considered Options

1. GUT 9.7.1.
2. gdUnit4 6.2.3 (i gałąź główna 7.0.0, commit `0cd4eb7`).
3. Mały własny program testowy.

Próba na Godot 4.8.stable (`6b1d9928d`), Windows, `--headless`, te same testy w obu narzędziach:

| Pytanie | GUT 9.7.1 | gdUnit4 6.2.3 i 7.0.0 |
| --- | --- | --- |
| Licencja, deklarowana zgodność | MIT, 4.7.x | MIT; 6.2.x do 4.7.1, 7.0.0 (niewydane) także 4.8.dev7 |
| Działa z 4.8 bez okna, JUnit XML | tak | tak |
| `classname` | `tests/sub/test_a.gd`, klasa wewnętrzna `tests/test_a.gd.TestInner` | sama nazwa pliku `test_a` (katalog tylko w `<testsuite package>`) |
| `name`, test z parametrami | nazwa funkcji, jeden przypadek | nazwa funkcji, przypadek na zestaw: `test_p:0 (1, 1)` |
| Test pominięty | `<skipped>`, kod 0 | `<skipped>` |
| Błąd w trakcie testu | `<failure>`, kod 1 | `<error>`, kod 100 |
| `push_error` w teście | `<failure>` | zaliczony |
| Test bez asercji | `status="no asserts"`, bez `<failure>`, kod 0 | nie do odróżnienia od zaliczonego |
| Skrypt się nie wczytuje | pominięty po cichu, reszta działa, kod 0 | nic się nie uruchamia, brak raportu, kod 105 |

## Decision Outcome

Opcja 1, GUT, i własny skaner `.gd` w `masz` (`trace/godot.py`).

- GUT, bo `classname` wskazuje dokładnie jeden skrypt i klasę, a test bez asercji widać (poza asercją w haku,
  niżej). W gdUnit4 dwa pliki o tej samej nazwie w różnych katalogach mają ten sam przypadek.
- Słabość GUT (cichy błąd wczytania) zamykają dwie rzeczy: U4 zgłasza brak przypadku dla testu ze znacznikiem,
  a hak `post_run.gd` z paczki daje kod wyjścia 1 dla każdego niewczytanego skryptu i dla przebiegu bez testów.
- Istniejące `test_def` nie wystarcza. Dopasowanie po nazwie pliku nie pasuje do `classname` GUT (testy w `tests/`
  byłyby zawsze „brakujące”), a wzorzec po tekście oddaje znacznik usuniętego testu testowi wyżej, nie widzi klas
  wewnętrznych i czyta `func test_...` z wieloliniowych napisów. Skaner zna tylko komentarze, napisy, nawiasy
  i wcięcia.
- Przypadek: `classname` = ścieżka od najbliższego `project.godot`, dla klasy wewnętrznej z `.Nazwa`; `name` =
  funkcja; zaliczony tylko przy `status="pass"`. Ta sama ścieżka i nazwa w dwóch projektach = „niejednoznaczny”.
- GUT dolicza asercje z `before_each` i `after_each` do testu, więc pusty test byłby zaliczony. Dlatego znacznik
  w klasie, której hak woła `assert_*`, `pass_test` albo `fail_test`, jest błędem U4.
- Bramki U9: `override.cfg` (sprawdzone na 4.8: nadpisuje poziomy ostrzeżeń z `project.godot`), `.gutconfig.json`,
  `gut_post_run.gd`, `addons/gut/**`, `gdlintrc`, `gdformatrc`. Paczka wpisuje
  `addons/gut/**` do `[trace] tests`, żeby aktualizacja dodatku nie była naraz kodem i bramką.

### Consequences

- Dobre: pominięty, brakujący, niewczytany i pusty test są czerwone, sprawdzone na prawdziwym przebiegu.
- Złe: asercji w haku odziedziczonym z innego pliku albo w funkcji, którą hak woła, `masz` nie widzi; pusty test
  jest wtedy zielony i wyłapuje to recenzja.
- Złe: przy globach zawężonych do jednego projektu raport innego projektu z imiennikiem testu przejdzie; do
  `--junit` idzie tylko raport swojego projektu.
- Złe: test może celowo sfałszować raport GUT przez `]]>` w `pending(...)`; wyłapuje to recenzja.
- Złe: oblane `before_all` nie zmienia statusu testów, więc krok `test` musi być w CI bramką obok `check`.
- Złe: zepsuty `gut_post_run.gd` i `use_parameters([])` wieszają przebieg; krok CI potrzebuje limitu czasu.
- Złe: test odziedziczony z bazy o nazwie bez `test_` jest w raporcie tylko pod skryptem potomnym, więc znacznik
  w bazie jest „brakujący”.
- Złe: GUT 9.7.1 nie deklaruje 4.8; nowe wydanie trzeba sprawdzić tą samą próbą i podbić osobno.
- Złe: `project.godot` nie jest bramką, choć trzyma poziomy ostrzeżeń GDScript. Zmienia się razem z grą, a U9 nie
  umie podzielić tego formatu na sekcje; poluzowanie `[debug]` wyłapuje na razie tylko recenzja.
- Złe: znacznik w napisie jest pomijany (U2 zgłosi brak testu), inaczej niż w Pythonie.

### Confirmation

`tests/test_godot_pack.py` (próbka raportu z prawdziwego przebiegu).

## Pros and Cons of the Options

### gdUnit4

- Dobre, bo błąd wczytania zatrzymuje cały przebieg i daje kod 105.
- Złe, bo przypadek nie zawiera katalogu, a `push_error` i test bez asercji są zaliczone.

### Własny program

- Dobre, bo bez zależności.
- Złe, bo trzeba by samemu odtworzyć izolację testów, przechwytywanie błędów silnika i raport.
