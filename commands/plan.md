---
description: Plan techniczny zaakceptowanej zmiany - design.md i tasks.md z identyfikatorami scenariuszy; kończy pytaniem o plan (K2 - D2 z defaultem „buduję po terminie”, K3 - D3)
argument-hint: <id zmiany>
---

# Plan zmiany

Zmiana: $ARGUMENTS

Komendę prowadzi główna sesja sama. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo przez `uvx`). Pytania do
człowieka podają klasę decyzji wg ADR 0009 maszynowni (`[D2, default: ..., termin: ...]` albo `[D3]`); decyzje
techniczne w granicach zaakceptowanej specyfikacji to D1: zapisujesz je w `design.md`, a człowiek widzi je przy
akceptacji planu.

1. `masz stan`: jeśli zmiana nie ma etapu `spec accepted` albo ma problemy z sumami, przerwij i powiedz, czego brakuje.
2. Przeczytaj `proposal.md`, `stan.md`, delty w `specs/`, dotknięty kod, testy i ADR.
3. Napisz `openspec/changes/<id>/design.md` z szablonu `${CLAUDE_PLUGIN_ROOT}/templates/change/design.md`, wszystkie
   sekcje: Kontekst; Decyzje (Decision, Rationale, Binds - co wiąże dalszą pracę, Prevents - czemu zapobiega,
   Alternatives); Pliki nowe i zmieniane; Klasa po planie; Ryzyka; Plan wycofania; Decyzje do `docs/adr/` przy
   zamknięciu. Sekcja bez treści dostaje „brak” z powodem, nie znika.
4. Napisz `tasks.md`: pola wyboru `- [ ] 1.1 ...`. Każde zadanie podaje pliki, identyfikatory scenariuszy, które
   pokrywa (np. `(ABC-001.1, ABC-001.2)`), i polecenie, które sprawdza wynik. Każdy scenariusz delty musi wystąpić
   w co najmniej jednym zadaniu (U6). Najpierw test, potem kod.
   - Identyfikatory scenariuszy stoją w linii zadania (`- [ ] ...`), nigdy w podpunkcie ani w opisie pod nim:
     U6 liczy tylko linie zadań, a identyfikator poza nimi zgłasza jako błąd.
5. Klasa: jeśli plan dokłada wyzwalacz wyższej klasy niż w `proposal.md` (ADR 0007 maszynowni), zatrzymaj się
   i zadaj pytanie `[D3]` o wycofanie akceptacji specyfikacji (`masz akceptuj <id> --etap spec --wycofaj` uruchamia
   orkiestratorka poza sesją etapu) i poprawę klasy.
6. `masz check --base origin/master --local` (U6 zielone). Nie zmieniaj plików specyfikacji: są zaakceptowane (hak H2).
   W `stan.md` zapisz raz, na końcu: akceptację specyfikacji (kto, kiedy - z `masz stan`), plan „gotowy, czeka na
   akceptację planu”, liczbę zadań i następny krok. Etap budowy ustawia dopiero `buduj` po akceptacji.
7. Zakończ pytaniem o plan wg klasy z `proposal.md` (ADR 0006 i 0009 maszynowni):
   - K2: `[D2, default: buduję, termin: <RRRR-MM-DD GG:MM, domyślnie 12 h po pytaniu>] Plan <id>: <liczba zadań>,
     <najważniejsze decyzje z design.md w 2-4 liniach>`. Po jawnym „tak” albo po terminie bez odpowiedzi
     orkiestratorka zapisuje akceptację planu z dowodem (ID wiadomości z pytaniem, cytat, data; przy defaulcie
     „default D2 po terminie”).
   - K3: `[D3]` o akceptację planu; tylko jawna odpowiedź.
   Akceptację zapisuje orkiestratorka poza sesją etapu (`masz akceptuj <id> --etap plan --kto ... --dowod ...`),
   nigdy ta sesja.
