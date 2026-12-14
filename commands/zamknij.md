---
description: Zamknięcie zbudowanej zmiany - archiwizacja OpenSpec, ADR z trwałych decyzji, opis PR z klasą zmiany i dowodami akceptacji
argument-hint: <id zmiany>
---

# Zamknięcie zmiany

Zmiana: $ARGUMENTS

1. Sprawdź, że wszystkie zadania w `tasks.md` są odhaczone, a testy z raportem JUnit i
   `masz check --base origin/master --junit <raport>` są zielone. Inaczej przerwij i wypisz, czego brakuje.
2. Decyzje z `design.md`, które mają obowiązywać dłużej niż zmiana, przenieś do nowych ADR w `docs/adr/` (MADR,
   `enforced-by`). Uzupełnij `docs/` tylko tam, gdzie zmiana dotyka opisanego zachowania.
3. Zarchiwizuj: `openspec archive <id> --yes` (wersja OpenSpec przypięta w repo). Sprawdź, że linie `**ID**:`
   przetrwały w `openspec/specs/`, i uruchom ponownie `masz check --base origin/master --junit <raport>` (U1, U2, U6).
4. Przygotuj opis PR: podsumowanie w 6 liniach z `proposal.md`, klasa zmiany, akceptacje (kto, kiedy, dowód
   z `akceptacja.yaml`), lista scenariuszy z testami (`masz stan`).
5. Dopisz w katalogu zmiany w archiwum pięć linii retrospektywy: rundy poprawek po przeglądzie, co wykryła bramka,
   co dopiero człowiek, co było niejasne w specyfikacji, ile trwało.
