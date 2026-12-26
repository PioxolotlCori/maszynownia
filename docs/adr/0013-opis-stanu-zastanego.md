---
status: superseded by ADR-0019
date: 2026-12-17
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komenda opisz; masz check U8, L5, U7; masz akceptuj; masz tura (rola inwentaryzatorka)
---

# ADR 0013: Opis stanu zastanego - specyfikacja istniejących zdolności

Zastąpiony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
U8, komenda `opisz` i agentka `inwentaryzatorka` znikają.

Zmieniony przez [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (2026-12-18): specyfikację stanu zastanego (klasa Z1)
przyjmuje recenzentka innego dostawcy werdyktem `werdykt-spec.md`, nie właściciel; pytania z etykietami
`[do potwierdzenia]` i `[podejrzenie błędu]` są założeniami D1, nie pytaniami D2.

## Context and Problem Statement

Repo wchodzi pod maszynownię z kodem i testami, ale bez specyfikacji. Komenda `zmiana` obsługuje tylko zmianę
zachowania, a `.masz/baseline.json` zapisuje dług naruszeń U2/U3, nie treść wymagań ([ADR 0002](0002-reguly-masz-check.md)).
Pierwsza zmiana, która dotyka zdolności bez specyfikacji, nie ma czego modyfikować (`MODIFIED`). Jak opisać
istniejące zachowanie tak, żeby opis miał dowód i akceptację, nie udawał stanu pożądanego i nie przemycał zmiany
zachowania?

Właściciel wybrał tryb przyrostowy („spec przy dotknięciu”) z tanim inwentarzem repo. Docelowo opis ma służyć także
przy przepisywaniu systemów na inny język, co wymaga standardów i wizualizacji architektury (osobna decyzja).

## Decision Drivers

- Wymaganie bez przechodzącego testu nie jest kontraktem.
- Opis tego, co jest, nie jest zgodą na to, jak ma być.
- Właściciel decyduje raz na zdolność, nie raz na wymaganie.
- Żadna istniejąca reguła nie słabnie; dług w `baseline.json` nie rośnie.
- Specyfikacja zachowania niezależna od języka implementacji, żeby przeżyła przepisanie.
- Bez forka OpenSpec ([ADR 0004](0004-format-specyfikacji.md)).

## Considered Options

- Zmiana OpenSpec z samym `ADDED` (`opisz-<zdolność>`), akceptacja `spec`, archiwizacja.
- Zapis wprost do `openspec/specs/` z akceptacją w osobnym pliku.
- Status „niepotwierdzone” zwalniający scenariusz z U2 albo wpisy w `baseline.json`.
- Bez trybu: specyfikacja powstaje tylko przy zmianach zachowania.

## Decision Outcome

Wybrana opcja: zmiana z samym `ADDED`, bo używa istniejącej akceptacji, haków i archiwum.

- Komenda `opisz`: bez argumentu inwentarz zdolności repo (`.masz/zdolnosci.toml`), z argumentem jedna zdolność
  (partia: do 12 wymagań, 30 scenariuszy, około 1500 linii kodu).
- Inwentarz robi agentka `inwentaryzatorka` w turze tylko do odczytu. Dla każdej zdolności zapisuje globy kodu
  i testów oraz zależności od innych zdolności i systemów zewnętrznych: to materiał pod diagram komponentów, ale
  komenda diagramu nie buduje.
- Zmiana ma w `proposal.md` linię `**Typ**: stan zastany`, w delcie `## Purpose` i tylko `## ADDED Requirements`.
- Każde wymaganie ma pod `**ID**:` linie `**Status**: zastane` i `**Pochodzenie**:` z etykietą i ścieżką dowodu.
  Etykiety dowodu: `[z testu]`, `[z kodu]`, `[z dokumentacji]`. Etykiety `[do potwierdzenia]` i `[podejrzenie
  błędu]` zostają w `proposal.md` jako założenie D1 „poza specyfikacją” (do 2026-12-18: pytanie D2 z tym
  defaultem) i nie wchodzą do delty.
- Scenariusz powstaje tylko dla zachowania z przechodzącym testem; zachowanie bez testu trafia na listę luk.
- Wymaganie opisuje skutek widoczny na granicy systemu (CLI, plik, strona, HTTP), bez nazw funkcji, klas i struktur
  danych, tak żeby ta sama specyfikacja i te same scenariusze sprawdzały nową implementację po przepisaniu.
- Klasa Z1 (bez zmiany zachowania), z obowiązkowym przyjęciem specyfikacji: od [ADR 0014](0014-samodzielnosc-i-klasy-z.md)
  przyjmuje ją recenzentka innego dostawcy (`werdykt-spec.md`), wcześniej właściciel (D3). Akceptacja planu nie
  dotyczy (zmiana nie ma `design.md` ani `tasks.md`). Delta zmiany typu „stan zastany” nie jest wyzwalaczem Z2.
- Akceptacja znaczy „tak system działa dziś”, nie „tak ma działać”; dowód akceptacji to mówi. `**Status**: zastane`
  znika przy pierwszym `MODIFIED` tego wymagania przez `zmiana`.
- Tryb domyślny: `zmiana`, która dotyka zachowania zdolności bez specyfikacji, każe najpierw uruchomić `opisz` dla
  tej zdolności. Pełny opis repo tylko decyzją właściciela (repo małe, przekazanie, planowane przepisanie).

Reguły (szczegóły w [ADR 0002](0002-reguly-masz-check.md)):

| Kod | Chroni przed | Mierzone |
| --- | --- | --- |
| U7 | specyfikacją główną bez akceptacji | wymaganie dodane w `openspec/specs/` pochodzi ze zmiany zarchiwizowanej w tym diffie z wpisem `spec` (od E2.2) |
| U8 | zmianą kodu w opisie i wymaganiem bez dowodu | zmiana typu „stan zastany”: brak diffu w `[trace] code`, tylko `ADDED`, `**Status**: zastane`, jedna linia `**Pochodzenie**:` z etykietą dowodu i istniejącą ścieżką, brak etykiet niepewności |
| L5 | niepewnością jako kontraktem | `[do potwierdzenia]`, `[podejrzenie błędu]` w `openspec/specs/**` |

`masz akceptuj --etap spec` odmawia zmiany typu „stan zastany”, która ma znaleziska U8 w delcie.

### Consequences

- Dobre, bo opis zastany ma ten sam ślad co zmiana: kto, kiedy, sumy plików, archiwum.
- Dobre, bo U2 i U4 wiążą każdy scenariusz z testem, więc opis nie starzeje się po cichu.
- Dobre, bo specyfikacja bez nazw z kodu jest kontraktem dla przepisanej implementacji.
- Złe, bo zachowania bez testów pozostają nieopisane, dopóki ktoś nie dopisze testu charakteryzującego.
- Złe, bo test, który nie może oblać, nadal „dowodzi” scenariusza; pilnują tego weryfikatorka (mutacja próbki)
  i recenzentka.
- Złe, bo ścieżki w `**Pochodzenie**:` są sprawdzane, dopóki zmiana jest otwarta albo archiwizowana w diffie, nie
  po późniejszym przeniesieniu plików.
- `masz stan --pokrycie` (udział kodu w opisanych zdolnościach) jest odłożone: na razie miarą jest
  `.masz/zdolnosci.toml`.

### Confirmation

Testy U8 i L5 w `tests/test_described.py` (także pełna ścieżka: opis, akceptacja, archiwum, zielone `masz check`);
pilot na repo konsumenta z próbami negatywnymi (spec wprost, zmiana kodu w opisie, etykieta niepewności w delcie,
test bez asercji, znacznik nad dekoratorem).

## Pros and Cons of the Options

### Zapis wprost do `openspec/specs/`

- Dobre, bo mniej plików.
- Złe, bo `masz akceptuj` i hak H2 działają na katalogu zmiany; potrzebny byłby drugi mechanizm akceptacji, a U7
  odrzuca taki zapis.

### Status zwalniający z U2 albo wpisy w `baseline.json`

- Dobre, bo pozwala opisać także zachowania bez testów.
- Złe, bo tworzy trwałą furtkę w U2, a w repo z istniejącym plikiem długu każdy wpis to wzrost (U0).

### Bez trybu

- Dobre, bo zgodne z zaleceniem OpenSpec („You write specs only for what you're about to change”).
- Złe, bo `MODIFIED` nie ma czego modyfikować, gdy zmiana dotyka zachowania bez specyfikacji.
