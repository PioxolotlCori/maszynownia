# Projekt: id-zmiany

Plan techniczny zaakceptowanej specyfikacji (komenda `plan`). Plik jest objęty akceptacją planu: po
`masz akceptuj <id> --etap plan` zmiana wymaga wycofania akceptacji (hak H2).

## Kontekst

Co jest dziś w kodzie i dlaczego delta tego wymaga; odnośniki do wymagań (`PREFIKS-NNN`) i ADR.

## Decyzje

### D1: krótki tytuł

- Decision: co robimy.
- Rationale: dlaczego tak.
- Binds: co wiąże dalszą pracę (wykonawczyni i weryfikatorka to sprawdzają).
- Prevents: czemu zapobiega.
- Alternatives: co odrzucono i czemu.

## Pliki

| Plik | Nowy/zmieniany | Po co | Scenariusze |
| --- | --- | --- | --- |
| `src/...` | zmieniany | ... | PREFIKS-NNN.n |

## Klasa po planie

Klasa z `proposal.md` i czy plan dokłada wyzwalacz (ADR 0007 maszynowni). Nowy wyzwalacz wyższej klasy =
zatrzymanie i prośba o wycofanie akceptacji specyfikacji, nie zmiana tutaj.

## Ryzyka

- Ryzyko - jak je ograniczamy.

## Plan wycofania

Jak cofnąć zmianę po wdrożeniu (revert, flaga, migracja wstecz) i co wtedy z danymi.

## Decyzje do `docs/adr/` przy zamknięciu

Które decyzje z tej listy mają obowiązywać dłużej niż zmiana (komenda `zamknij` przenosi je do ADR); albo „brak”.
