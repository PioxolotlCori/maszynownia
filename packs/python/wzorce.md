# Paczka python: wzorce i pułapki

Polecenia są w [pack.toml](pack.toml). Raport JUnit zawsze do `.masz/tmp/junit.xml` (w `.gitignore`).

## Znacznik scenariusza

Znacznik w teście Pythona stoi w treści testu (w docstringu albo w komentarzu), nie nad definicją ani nad dekoratorem.
Obok linii `Defect:`, na przykład:

```python
def test_child_cannot_approve() -> None:
    """Defect: a child session approves a request. spec: UPR-003.1"""
```

- Kilka scenariuszy w jednym teście: `spec: UPR-003.1, UPR-003.2`.
- Znacznik należy do najbliższej definicji `def test_...` nad nim.
- Test parametryzowany liczy się jako zaliczony, gdy przeszły wszystkie jego warianty.

## Pułapki

- `pytest.mark.skip`, `skipif`, `xfail` i `pytest.skip()` w teście ze znacznikiem dają U4 czerwone: scenariusz bez
  działającego testu nie jest pokryty.
- Testy klasowe (`class TestX`) działają, bo JUnit podaje nazwę metody i moduł w `classname`.
- `--junitxml` w kroku CI, który uruchamia testy; `masz check` czyta ten sam plik, bez drugiego przebiegu testów.
- Testy pytest w repo innego języka (np. testy przeglądarki w usłudze w Rust): drugi `--junit`, opis w
  [paczce rust](../rust/wzorce.md).
- Lint i typy: ruff i mypy w trybie `strict`, jak w standardzie kodu repo; paczka nie dubluje jego reguł.
