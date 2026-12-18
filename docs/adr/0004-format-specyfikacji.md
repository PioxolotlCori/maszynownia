---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: openspec validate --strict (OpenSpec 2.4.1); masz check L5
---

# ADR 0004: Format specyfikacji - OpenSpec z linią `**ID**:` i treścią po polsku

## Context and Problem Statement

Śledzenie dryfu (wymaganie -> scenariusz -> test -> wynik) wymaga stałego identyfikatora wymagania, do którego
odwołują się testy i wyniki. Specyfikacje piszemy po polsku. Czy format OpenSpec przyjmuje identyfikator jako linię
metadanych, własną sekcję powiązań, dodatkowe pliki w katalogu zmiany i polską treść - tak, żeby
`openspec validate --strict` i `openspec archive` działały bez zmian w OpenSpec?

## Decision Drivers

- Zgodność z OpenSpec bez forka i bez własnego parsera formatu.
- Identyfikator wymagania przetrwa zmianę nazwy wymagania i archiwizację zmiany.
- Treść w języku zespołu, słowa kluczowe w formie, którą sprawdza OpenSpec.

## Considered Options

- Linia metadanych `**ID**: UPR-003` pod `### Requirement: <nazwa>`.
- Identyfikator w nazwie wymagania: `### Requirement: UPR-003 Zatwierdzanie wniosku`.

## Decision Outcome

Wybrana opcja: linia metadanych `**ID**:`, bo wszystkie cztery hipotezy przeszły na przypiętej wersji, a nazwa
wymagania pozostaje czytelna i może się zmieniać niezależnie od identyfikatora. Wariant zapasowy (ID w nazwie) nie
był potrzebny i nie był sprawdzany.

Format:

```markdown
## Powiązania

- ...

## Requirements

### Requirement: Zatwierdzanie wniosku

**ID**: UPR-003

Przełożony MUST mieć możliwość zatwierdzenia wniosku urlopowego pracownika.

#### Scenario: Zatwierdzenie złożonego wniosku

- **GIVEN** pracownik złożył wniosek o urlop
- **WHEN** przełożony kliknie „Zatwierdź”
- **THEN** status wniosku zmienia się na „zatwierdzony”
```

Zasady wynikające z badania:

- Delta `MODIFIED` zastępuje cały blok wymagania: musi powtarzać linię `**ID**:`, inaczej `archive` usuwa ID bez
  ostrzeżenia (sprawdzone). Pilnowanie tego to reguła `masz check` w E1.
- `MUST`/`SHALL` wielkimi literami w treści wymagania (przed pierwszym nagłówkiem `####`); słowo tylko w nagłówku
  albo tylko w linii metadanych się nie liczy. Brak słowa to ostrzeżenie, które `--strict` zamienia w błąd.
- Własne sekcje `##` (np. `## Powiązania`) stoją przed `## Requirements`; wymaganie poza `## Requirements` to błąd.

### Consequences

- Dobre, bo testy i wyniki mogą odwoływać się do `UPR-003` niezależnie od nazwy wymagania.
- Dobre, bo `stan.md` i `akceptacja.yaml` leżą w katalogu zmiany i archiwizują się razem z nią.
- Złe, bo każda delta `MODIFIED` musi kopiować linię ID; bez reguły w `masz check` łatwo ją zgubić.
- Złe, bo delta zaczyna się od `## ADDED Requirements`, a lint markdown z regułą „pierwszy nagłówek to H1” ją
  odrzuca. Repo z taką regułą wyłącza ją wąsko dla plików delt
  ([templates/standard.toml-snippet](../../templates/standard.toml-snippet)); to poluzowanie bramki (Z3, ADR 0014),
  więc idzie osobnym PR przed pierwszą zmianą, a nie w PR zmiany zachowania.

### Confirmation

Komendy z sekcji niżej, powtarzane przy podbiciu wersji OpenSpec.

## More Information

Badanie: OpenSpec 2.4.1 (`latest` w npm i wersja w `package.json` źródeł; repo źródeł nie ma tagów), katalog
tymczasowy, `HOME` i cache npm w katalogu tymczasowym. Telemetria i sprawdzanie aktualizacji wyłączone zmiennymi
ze źródeł (`src/telemetry/index.ts`, `src/core/version-check.ts`):

```sh
export OPENSPEC_TELEMETRY=0 DO_NOT_TRACK=1 OPENSPEC_NO_UPDATE_CHECK=1
O="npx -y @fission-ai/openspec@2.4.1"
$O init --tools none --scope project --no-animation --no-copilot-cloud .
```

Hipoteza 1 - linia `**ID**:` i sekcja `## Powiązania` przed `## Requirements` przechodzą `--strict`: **PASS**.

```text
$ $O validate wnioski --type spec --strict --no-interactive
Specification 'wnioski' is valid
$ $O validate --specs --strict --no-interactive
✓ spec/wnioski  Totals: 1 passed, 0 failed
```

Hipoteza 2 - `archive` zachowuje linię `**ID**:` przy scalaniu delty (ADDED i MODIFIED): **PASS**. Wymaganie
UPR-003 (MODIFIED) zostało w miejscu z linią ID i nową treścią, UPR-005 (ADDED) dopisane na końcu z linią ID,
`## Powiązania` bez zmian; po archiwizacji `validate --all --strict` = 1 passed. Druga zmiana z MODIFIED bez linii
ID przeszła walidację i archiwizację, a ID zniknęło ze specyfikacji głównej.

```text
$ $O archive dodaj-anulowanie --yes
Applying changes to openspec/specs/wnioski/spec.md:
  + 1 added
  ~ 1 modified
Specs updated successfully.
Change 'dodaj-anulowanie' archived as '2026-12-14-dodaj-anulowanie'.
```

Hipoteza 3 - `stan.md` i `akceptacja.yaml` w katalogu zmiany nie dają ostrzeżeń: **PASS**; po archiwizacji
przeniesione razem ze zmianą do `changes/archive/<data>-<id>/`.

```text
$ $O validate dodaj-anulowanie --type change --strict --no-interactive
Change 'dodaj-anulowanie' is valid
$ $O validate --all --strict --no-interactive
✓ change/dodaj-anulowanie  ✓ spec/wnioski  Totals: 2 passed, 0 failed
```

Hipoteza 4 - treść po polsku (z polskimi znakami) z `MUST`/`SHALL` i `GIVEN`/`WHEN`/`THEN`/`AND` po angielsku
przechodzi `--strict`: **PASS** (wyniki jak w hipotezach 1-3). Przypadki brzegowe pod `--strict`:

| Treść wymagania | Wynik |
| --- | --- |
| linia ID, zdanie bez słowa kluczowego, w następnej linii `System MUST ...` | valid |
| linia ID, treść bez słowa kluczowego | `WARNING ... should contain SHALL or MUST`, exit 1 |
| `**ID**: UPR-003 MUST`, treść bez słowa kluczowego | ten sam WARNING (linie metadanych się nie liczą) |
| małe `must` | WARNING (sprawdzane tylko wielkie litery) |

Źródła reguł: `src/core/parsers/requirement-text.ts` (linia metadanych `^\*\*[^*]+\*\*:`, treść = linie do
pierwszego nagłówka, słowo `\b(SHALL|MUST)\b`), `src/core/parsers/spec-structure.ts` (nagłówki delty w specyfikacji
głównej = błąd), `src/utils/spec-discovery.ts` (w `specs/` czytane są tylko pliki `spec.md`, także zagnieżdżone).
