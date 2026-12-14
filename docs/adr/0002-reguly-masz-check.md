---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check L0-L6
---

# ADR 0002: Reguły układu w `masz check`

## Context and Problem Statement

Układ z [ADR 0001](0001-uklad-katalogow.md) jest wart tyle, ile jego automatyczne sprawdzenie. Jakie reguły
sprawdza `masz check` w etapie E0, jak raportuje wynik i co robi, gdy czegoś nie da się zmierzyć?

## Decision Drivers

- Każda reguła chroni przed konkretnym dryfem i ma mierzalne kryterium.
- Ten sam wynik lokalnie (agent, hak) i w CI.
- Reguła, która nie zmierzyła, nie może wyglądać na zaliczoną.
- Istniejące repo muszą móc wejść pod reguły bez naprawiania wszystkiego naraz.

## Considered Options

- Reguły układu L0-L6 z wynikiem trójstanowym (zaliczone, błąd, `UNMEASURED`), `UNMEASURED` oblewa.
- To samo, ale `UNMEASURED` jako ostrzeżenie.

## Decision Outcome

Wybrana opcja: L0-L6, `UNMEASURED` oblewa. Zasada: „nie zmierzono” nigdy nie znaczy „zaliczono”.

| Kod | Chroni przed | Mierzone |
| --- | --- | --- |
| L0 | fałszywym zaliczeniem, gdy nie da się czytać repo lub konfiguracji | `git rev-parse` w katalogu (poza repo: `UNMEASURED`) i poprawność `.masz/config.toml` (nieznany klucz = błąd) |
| L1 | zaśmiecaniem `docs/` treścią, której generator dokumentacji nie powinien widzieć | każdy plik w `docs/` pasuje do listy dozwolonych ścieżek (domyślne + `[layout] docs_allow`) |
| L2 | dopisywaniem nowych specyfikacji do legacy `docs/specs/` | pliki `docs/specs/**` w drzewie roboczym minus pliki w `--base` (`git ls-tree`); bez `--base` lub przy nieznanym `--base` `UNMEASURED`, chyba że `docs/specs/` nie istnieje |
| L3 | commitowaniem notatek roboczych jako dokumentacji | słowa segmentów ścieżek w `docs/` i `openspec/` (poza `openspec/changes/`) wobec wzorców `notatk*`, `szkic*`, `draft*`, `todo*`, `dziennik*`, `wip`, `scratch`, `tmp` (+ `[layout] scratch_words`) |
| L4 | wyciekiem pamięci roboczej sesji do git | brak plików `.masz/tmp/**` w indeksie git i `git check-ignore --no-index` dla `.masz/tmp/` |
| L5 | mieszaniem obowiązującego kontraktu z deltami i plikami pobocznymi | w `openspec/specs/` tylko pliki `<capability>/**/spec.md`; nagłówek `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` w głównej specyfikacji = błąd |
| L6 | ADR-ami, do których nie da się odwołać ani ufać | nazwa `NNNN-slug.md`, numer unikalny, `status:` z MADR (`proposed`, `rejected`, `accepted`, `deprecated`, `superseded by ADR-NNNN`) we frontmatter |

Doprecyzowania względem pierwszej propozycji:

- L2 porównuje listę plików z `--base`, a nie wynik `git diff --diff-filter=A`: łapie też pliki niedodane do indeksu
  i przeniesione do `docs/specs/` pod nową nazwą.
- L3 dopasowuje słowa ścieżki (podział na znakach innych niż litery i cyfry), a nie podciągi: `*todo*` jako podciąg
  trafia w „metodologia”, `*budowa*` w zwykłe howto o budowaniu obrazu. Dziennik budowy łapie `dziennik*`.
- L5 dopuszcza zagnieżdżone capability (`<cap>/<sub>/spec.md`), bo OpenSpec je wykrywa, i nie dopuszcza
  `design.md`: OpenSpec czyta w `specs/` wyłącznie pliki `spec.md` (inne pomija bez ostrzeżenia), a `design.md`
  jest w nim artefaktem zmiany ([ADR 0004](0004-format-specyfikacji.md)).

Wyjście: linia `KOD ścieżka: opis` na każde znalezisko (`UNMEASURED` wypisane w opisie), potem podsumowanie
`masz check: P/N rules passed, E errors, U unmeasured`. `--json` daje to samo maszynowo (`ok`, `summary`, `rules`).
Kod wyjścia 1 przy każdym błędzie lub `UNMEASURED`, inaczej 0.

### Dług początkowy (E1)

Repo, które wchodzi pod reguły z istniejącymi naruszeniami, zapisuje je w pliku bazowym `.masz/baseline.json`
(kod reguły + ścieżka). `masz check` nie zgłasza znalezisk z pliku bazowego, ale zgłasza błąd, gdy plik bazowy
rośnie względem `--base` (nowy wpis) albo zawiera wpis, którego naruszenie już nie występuje (trzeba go usunąć).
Plik może więc tylko maleć. `UNMEASURED` nie może trafić do pliku bazowego. Implementacja w E1.

### Consequences

- Dobre, bo brak `--base` w CI od razu widać jako czerwony wynik, a nie cichy brak sprawdzenia.
- Dobre, bo każdą regułę pokrywa test, który pokazuje, że łapie naruszenie.
- Złe, bo lokalne uruchomienie w repo z `docs/specs/` wymaga podania `--base`.

### Confirmation

Testy w `tests/test_check.py`: każda reguła ma test łapiący naruszenie, a `UNMEASURED` ma test, że oblewa.
Repo maszynowni sprawdza samo siebie w CI (`uv run masz check`).

## Pros and Cons of the Options

### `UNMEASURED` jako ostrzeżenie

- Dobre, bo mniej czerwonych przebiegów przy niepełnej konfiguracji.
- Złe, bo brak pomiaru wygląda na zgodność, a ostrzeżenia z czasem przestają być czytane.
