---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check U1-U4
---

# ADR 0005: Identyfikatory scenariuszy i znacznik `spec:` w teście

## Context and Problem Statement

[ADR 0004](0004-format-specyfikacji.md) daje wymaganiu stały identyfikator (`**ID**: ABC-123`). Żeby wykrywać dryf
wymaganie -> scenariusz -> test -> wynik, test musi wskazać scenariusz, który dowodzi, a walidator musi to znaleźć
w dowolnym języku, bez parsera tego języka. Jak numerujemy scenariusze i jak test niesie identyfikator?

## Decision Drivers

- Jeden znacznik dla Pythona, TypeScriptu i kolejnych języków; wyszukiwany tekstowo.
- Znacznik przeżywa zmianę nazwy testu i scenariusza.
- Wynik testu (JUnit) da się przypisać do scenariusza bez zgadywania.
- Istniejące testy dostają znacznik dopisaniem jednej linii, bez zmiany zachowania.

## Considered Options

- Scenariusz `#### Scenario: ABC-123.1 Nazwa`, w teście tekst `spec: ABC-123.1` (docstring, komentarz albo nazwa).
- Dekorator lub atrybut języka (`@pytest.mark.spec("ABC-123.1")`, `describe.meta`).
- Odwrotny kierunek: scenariusz wskazuje nazwę testu w treści.

## Decision Outcome

Wybrana opcja: `ABC-123.1` na początku nazwy scenariusza i znacznik `spec: ABC-123.1` w teście, bo jest jedynym
wariantem neutralnym językowo i działa bez wtyczek do frameworków testowych.

- Identyfikator wymagania: `PREFIKS-NNN` (`[A-Z][A-Z0-9]*-\d{3,}`), pod nagłówkiem wymagania, nie używany ponownie.
- Prefiks: jeden na zdolność. Nowa zdolność dostaje 3 wielkie litery od swojej nazwy (np. `repo-specs` -> `RSP`),
  nieużywane przez inną zdolność w `openspec/specs/` ani w otwartych zmianach; dłuższe prefiksy istniejących
  specyfikacji zostają. `masz check` U1 odrzuca prefiks użyty przez dwie zdolności, bo `RSP-001` ma wskazywać
  jedno miejsce.
- Identyfikator scenariusza: `<ID wymagania>.<n>` jako pierwsze słowo nazwy scenariusza.
- Znacznik: `spec:` (wielkość liter dowolna, `Spec:` też) i jeden lub więcej identyfikatorów po przecinku. Nie łapie
  `openspec:` ani `x-spec:`. Znacznik wskazuje scenariusz; sam identyfikator wymagania to błąd U3.
- Gdzie szukać: pliki z `[trace] tests` w `.masz/config.toml` (domyślnie `tests/**`).
- Przypisanie do testu: znacznik należy do najbliższej definicji testu nad nim; wzorce definicji to `[trace] test_def`
  (domyślnie `def test_*` i `it(`/`test(` z JS/TS; paczki językowe podają własne).
- Dopasowanie w JUnit: przypadek, którego nazwa zawiera identyfikator (styl JS: `it('spec: ABC-123.1 ...')`), albo
  przypadek o nazwie testu z tego samego pliku (moduł w `classname` lub atrybut `file`). Warianty parametryzowane
  liczą się razem: wszystkie muszą przejść.

Reguły w `masz check` ([ADR 0002](0002-reguly-masz-check.md)): U1 struktura i unikalność identyfikatorów i prefiksów, U2 każdy
scenariusz ze `specs/` ma test, U3 każdy znacznik wskazuje istniejący scenariusz (główny albo z delty otwartej
zmiany), U4 test ze znacznikiem jest w raporcie JUnit jako zaliczony.

### Consequences

- Dobre, bo `masz` nie zna żadnego języka; nowy język to wzorzec `test_def` w paczce.
- Dobre, bo `grep 'spec: ABC-123.1'` wystarcza człowiekowi i agentowi, żeby znaleźć dowód scenariusza.
- Złe, bo znacznik w komentarzu nad dekoratorem trafia do poprzedniego testu; paczka językowa mówi, gdzie go stawiać,
  ale walidator tego nie wykryje, jeśli poprzedni test przechodzi.
- Złe, bo przypisanie po nazwie testu w Pythonie zakłada, że `classname` w JUnit zawiera nazwę modułu (tak robi
  pytest).

### Confirmation

Testy w `tests/test_trace.py` (U1-U4); atlas jako pierwsze repo z identyfikatorami i znacznikami.

## Pros and Cons of the Options

### Dekorator lub atrybut języka

- Dobre, bo framework zna identyfikator i może go wpisać do raportu.
- Złe, bo każdy język i framework to osobna wtyczka, a walidator musiałby je znać.

### Scenariusz wskazuje test

- Dobre, bo specyfikacja sama mówi, gdzie jest dowód (tak robi dziś atlas).
- Złe, bo zmiana nazwy testu po cichu zrywa powiązanie, a test nie wie, czego dowodzi; w atlasie zostaje jako opis,
  znacznik w teście jest źródłem dla reguł.
