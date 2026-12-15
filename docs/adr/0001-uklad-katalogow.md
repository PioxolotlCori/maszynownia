---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check L1-L6
---

# ADR 0001: Układ katalogów - docs/, openspec/, .masz/

## Context and Problem Statement

Repo używające maszynowni ma trzy rodzaje treści o różnym czytelniku i cyklu życia: dokumentację trwałą dla ludzi
(i generatora dokumentacji, który czyta `docs/`), kontrakt zachowania w formacie OpenSpec (czytany przez CLI OpenSpec
i agentów) oraz konfigurację i pamięć roboczą samej maszynowni. Gdzie co leży, żeby żaden z czytelników nie widział
cudzej treści, a notatki robocze nie udawały dokumentacji?

## Decision Drivers

- Generator dokumentacji i wyszukiwarka widzą tylko treść trwałą, bez duplikatów i archiwum zmian.
- CLI OpenSpec działa bez konfiguracji z katalogu głównego repo (szuka `openspec/`).
- Kontrakt zachowania nie miesza się z konfiguracją narzędzia.
- Działa tak samo na Linuksie, macOS i Windows.
- Układ da się sprawdzić maszynowo (`masz check`), lokalnie i w CI.

## Considered Options

- Trzy foldery: `docs/`, `openspec/`, `.masz/`.
- Wszystko w `docs/`, specyfikacje w `docs/openspec/`.
- Specyfikacje w `.masz/openspec/`.
- `openspec/specs` jako dowiązanie symboliczne do `docs/specs`.

## Decision Outcome

Wybrana opcja: trzy foldery, bo tylko ona oddziela trzech czytelników i nie wymaga konfigurowania CLI OpenSpec.

- `docs/` - treść trwała. Dozwolone: `README.md`, `arch.md` lub `arch/**`, `adr/NNNN-tytul.md` (MADR 4.0)
  i `adr/README.md`, `howto/**`, `reference/**`, `glossary.md`, `zmiany.md`, `roadmapa.md`, `business*.md`,
  `biznes/**`; `specs/**` tylko istniejące pliki (legacy, nowe zabronione). Lista jest rozszerzalna w
  `.masz/config.toml` (`[layout] docs_allow`). Notatki robocze, szkice, dzienniki budowy i listy TODO są zabronione.
- `openspec/` - kontrakt zachowania: `config.yaml`, `specs/<capability>/spec.md` (stan obowiązujący),
  `changes/<id>/{proposal.md,design.md,tasks.md,specs/<cap>/spec.md,stan.md,akceptacja.yaml}`, `changes/archive/`.
- `.masz/` - maszynownia repo: `config.toml` (walidator i bramki), `rules/` (lokalne wyjątki od ogólnych ról
  i zasad), `scripts/`, `retro/` (propozycje zmian reguł z retrospektyw, dopisane 2026-12-15 w E2a), `tmp/`
  (pamięć robocza sesji i podzadań, w tym zlecenie tury `tura.json`; w `.gitignore`, nigdy commitowana).

Reguły towarzyszące:

- **ADR z `design.md`.** OpenSpec nie ma ADR-ów; szkicem decyzji jest `design.md` zmiany. Decyzja, która ma
  obowiązywać dłużej niż zmiana, przy jej zamknięciu przechodzi do `docs/adr/` jako nowy ADR.
- **Pamięć robocza.** Stan potrzebny tylko w bieżącej sesji leży w `.masz/tmp/`. Stan, który ma przetrwać sesję
  lub nowy klon, leży w `openspec/changes/<id>/stan.md` i znika razem z archiwizacją zmiany.
- **Role w pluginie.** Komendy i agentki (wykonawczyni, weryfikatorka, recenzentka) są ogólne i żyją w pluginie;
  repo ich nie kopiuje, a w `.masz/rules/` trzyma tylko lokalne wyjątki.
- **Migracja.** Stare `docs/specs/NNN-*` jednorazowo przechodzą do `openspec/changes/archive/` (narzędzie w E1).

### Consequences

- Dobre, bo generator dokumentacji indeksuje tylko `docs/`, a archiwum zmian i delty nie trafiają do wyszukiwarki.
- Dobre, bo `openspec validate` i `openspec archive` działają z katalogu głównego bez opcji.
- Dobre, bo `.masz/tmp/` daje agentom jedno miejsce na brudnopis, które nigdy nie trafia do git.
- Złe, bo specyfikacje nie są widoczne w generatorze dokumentacji wprost; potrzebny będzie osobny widok.

### Confirmation

`masz check` (reguły L1-L6, [ADR 0002](0002-reguly-masz-check.md)) lokalnie przed commitem i w CI.

## Pros and Cons of the Options

### Wszystko w `docs/` (`docs/openspec/`)

- Dobre, bo jeden folder dla całej treści.
- Złe, bo delty i archiwum zmian (`changes/archive/`) trafiają do generatora i wyszukiwarki jako duplikaty
  obowiązujących specyfikacji.
- Złe, bo CLI OpenSpec trzeba kierować do niestandardowej ścieżki.

### `.masz/openspec/`

- Dobre, bo cała maszynownia w jednym ukrytym folderze.
- Złe, bo CLI OpenSpec trzeba uruchamiać z `.masz/`.
- Złe, bo ukryta ścieżka jest pomijana przez generatory dokumentacji i wiele narzędzi.
- Złe, bo kontrakt zachowania miesza się z konfiguracją narzędzia.

### Dowiązanie symboliczne `openspec/specs` -> `docs/specs`

- Dobre, bo specyfikacje widoczne w obu miejscach bez kopiowania.
- Złe, bo wykrywanie specyfikacji w OpenSpec (2.4.1, `discoverSpecFiles`) nie schodzi do dowiązanych katalogów
  capability, a pliki spoza katalogu specs podlegają osobnym regułom zawierania ścieżek; działanie zależałoby od
  szczegółów implementacji, nie od kontraktu.
- Złe, bo dowiązania symboliczne na Windows wymagają uprawnień albo trybu deweloperskiego.
