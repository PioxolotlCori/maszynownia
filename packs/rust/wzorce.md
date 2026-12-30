# Paczka rust: wzorce i pułapki

Polecenia są w [pack.toml](pack.toml). Raport JUnit pisze nextest (profil `ci`) do `target/nextest/ci/junit.xml`;
profil trzeba włączyć w `.config/nextest.toml`:

```toml
[profile.ci]
fail-fast = false

[profile.ci.junit]
path = "junit.xml"
```

Do `.masz/config.toml` repo kopiujesz tabele `[trace]` i `[repo]` z `pack.toml`.

## Gdzie leżą testy

- Domyślnie (`[trace] tests` z paczki): pliki modułów testowych `src/**/tests.rs` (włączone przez
  `#[cfg(test)] mod tests;`), katalogi `src/**/tests/` i testy integracyjne w `tests/`, także w członkach workspace.
- Testy w `mod tests { ... }` wewnątrz `src/lib.rs`, `src/main.rs` albo `src/bin/**` też są dopasowywane, ale tylko
  po dopisaniu tych plików do `[trace] tests`. Ma to dwa skutki: każdy znacznik w kodzie poza testem w tych plikach
  jest błędem, a U9 przestaje traktować te pliki jako kod (plik bramki może wtedy iść z nimi w jednym PR).
  Dlatego zalecane są osobne pliki `tests.rs`.

## Znacznik scenariusza

Znacznik stoi w komentarzu w treści testu albo w komentarzach tuż nad jego atrybutami, obok linii `Defect:`:

```rust
#[test]
fn child_cannot_approve() {
    // Defect: a child session approves a request.
    // spec: UPR-003.1
    assert!(approve(&child()).is_err());
}
```

- Kilka scenariuszy w jednym teście: `spec: UPR-003.1, UPR-003.2`.
- Znacznik poza testem (w funkcji pomocniczej, między testami) to błąd U4, a nie przypisanie do testu wyżej.
- Test to funkcja z atrybutem `#[test]`, `#[tokio::test]`, `#[sqlx::test]` albo innym `#[<ścieżka>::test]`, także
  z argumentami w wielu liniach, z kilkoma atrybutami w jednej linii i z komentarzem na końcu linii. `#[test_case]`
  i podobne makra spoza tej postaci nie są rozpoznawane.

## Dopasowanie do raportu (U4)

Dokładne, nigdy po prefiksie. nextest podaje binarkę testową w `classname` i ścieżkę modułu z nazwą testu w `name`.
`masz` wylicza obie wartości:

- binarka z najbliższego `Cargo.toml` z `[package]` nad plikiem: `<pakiet>` (biblioteka), `<pakiet>::bin/<nazwa>`
  (`src/main.rs` = nazwa pakietu, `src/bin/x.rs` i `src/bin/x/main.rs` = `x`, `[[bin]]`), `<pakiet>::<test>`
  (`tests/x.rs`, `tests/x/main.rs`, `[[test]]`); nazwa pakietu bez zamiany `-` na `_`, jak w nextest;
- moduł z pliku względem korzenia celu (`src/config/tests.rs` i `src/config/tests/mod.rs` = `config::tests`), potem
  moduły `mod nazwa { ... }` wewnątrz pliku, potem nazwa funkcji: `config::tests::deeper::shared`.

Plik modułu pod `src/` przypisuję bibliotece, gdy pakiet ją ma, inaczej binarce z `src/main.rs`.

## Testy przeglądarki obok testów Rusta

Scenariusz widoczny tylko w przeglądarce pokrywa test pytest (Playwright), jak w [paczce python](../python/wzorce.md).
Znacznik w teście Pythona stoi w treści testu (w docstringu albo w komentarzu), nie nad definicją ani nad dekoratorem.
`masz check` dostaje oba raporty:

```sh
pytest tests/browser --junitxml=target/browser/junit.xml
masz check --base --junit target/nextest/ci/junit.xml --junit target/browser/junit.xml
```

- Krok `masz` w potoku czeka na krok testów Rusta i na krok przeglądarki (`depends_on`).
- Brak któregoś pliku to U4 `UNMEASURED`; test, którego nie ma w raportach, pominięty albo oblany (także tylko
  w jednej z przeglądarek) to U4 czerwone.
- `masz` nie wie, jakie przeglądarki miały być w raporcie: pilnuje tego polecenie testów w potoku.
- Własne sprawdzenie pokrycia w repo (np. `tests/docs.rs`), jeśli czyta tylko `.rs`, trzeba rozszerzyć o testy
  Pythona.

## Pułapki

- `#[ignore]` (też `#[ignore = "powód"]` i `#[cfg_attr(..., ignore)]`) w teście ze znacznikiem daje U4 czerwone
  zawsze, nawet gdy CI uruchomiło go przez `--run-ignored`: pominięty test nie pokrywa scenariusza.
- Test wyłączony przez `#[cfg(feature = "...")]` nie trafia do raportu, gdy cechy nie ma w CI: U4 zgłosi go jako
  brakujący. Uruchamiaj testy z cechami, których wymagają scenariusze.
- Moduł włączony do biblioteki i do binarki naraz: liczy się wynik w bibliotece.
- Dwie definicje testu z tym samym oczekiwanym przypadkiem (np. `#[cfg(unix)]` i `#[cfg(windows)]` o tej samej
  nazwie, dwa bloki `#[cfg(feature)] mod sub`) U4 zgłasza jako niejednoznaczne, także gdy znacznik ma tylko jedna:
  wynik z raportu mógłby pochodzić z tej drugiej. Nadaj im różne nazwy.
- Testy generowane przez `macro_rules!` nie są rozpoznawane (ich ścieżka modułu zależy od miejsca wywołania):
  znacznik w szablonie makra to błąd „poza testem”. Scenariusz pokrywa test napisany wprost.
- `cargo nextest run --profile ci` w kroku CI, który uruchamia testy; `masz check` czyta ten sam raport, bez
  drugiego przebiegu. Doctesty nextest pomija: scenariusz nie może zależeć tylko od doctestu.
- Lint i format: `cargo clippy --all-targets -- -D warnings` i `cargo fmt --check`, jak w standardzie kodu repo;
  paczka nie dubluje jego reguł.
