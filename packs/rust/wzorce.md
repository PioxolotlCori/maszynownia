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

## Znacznik scenariusza

Testy leżą w osobnym pliku modułu (`src/<moduł>/tests.rs`, włączony przez `#[cfg(test)] mod tests;`) albo
w `tests/` (testy integracyjne). Znacznik stoi w komentarzu w treści testu, obok linii `Defect:`:

```rust
#[test]
fn child_cannot_approve() {
    // Defect: a child session approves a request.
    // spec: UPR-003.1
    assert!(approve(&child()).is_err());
}
```

- Kilka scenariuszy w jednym teście: `spec: UPR-003.1, UPR-003.2`.
- Znacznik może też stać w komentarzu tuż nad atrybutem `#[test]`; komentarze i atrybuty bezpośrednio nad testem
  należą do niego. Znacznik w funkcji pomocniczej należy do najbliższego testu nad nią.
- Działają `#[test]`, `#[tokio::test]` (też z argumentami), `#[sqlx::test]` i każdy `#[<ścieżka>::test]`, funkcje
  `pub`, `pub(crate)` i `async`.

## Dopasowanie do raportu (U4)

nextest nazywa przypadek ścieżką modułu i nazwą testu (`config::tests::child_cannot_approve`), a binarkę testową
podaje w `classname`: `crate` (biblioteka), `crate::bin/<nazwa>` (binarka), `crate::<plik>` (test integracyjny
`tests/<plik>.rs`). `masz` wylicza ścieżkę modułu z pliku: `src/config/tests.rs` i `src/config/tests/mod.rs`
= `config::tests`, `src/lib.rs` i `src/main.rs` = korzeń, `src/bin/x.rs` = binarka `bin/x`, `tests/api.rs` = binarka
`api`.

## Pułapki

- `#[ignore]` w teście ze znacznikiem daje U4 czerwone: nextest pomija taki test w raporcie, więc jest brakujący.
- Ta sama nazwa testu w module dzielonym przez bibliotekę i binarkę albo w dwóch modułach wewnątrz jednego pliku:
  U4 zgłasza niejednoznaczność. Zmień nazwę testu albo przenieś go do własnego pliku `tests.rs`.
- Test w module wewnątrz pliku (`mod tests { ... }` w `src/a.rs`) pasuje przez prefiks `a::`; jeśli test z poziomu
  pliku zniknie, a w module wewnętrznym jest test o tej samej nazwie, U4 go nie odróżni. Dlatego testy trzymaj
  w `tests.rs`, nie w module wewnątrz pliku z kodem.
- `cargo nextest run --profile ci` w kroku CI, który uruchamia testy; `masz check` czyta ten sam raport, bez
  drugiego przebiegu. Doctesty nextest pomija: scenariusz nie może zależeć tylko od doctestu.
- Lint i format: `cargo clippy --all-targets -- -D warnings` i `cargo fmt --check`, jak w standardzie kodu repo;
  paczka nie dubluje jego reguł.
