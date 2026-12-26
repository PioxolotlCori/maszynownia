---
description: Plan techniczny zaakceptowanej zmiany - design.md i tasks.md z identyfikatorami scenariuszy; kończy przyjęciem planu (werdykt recenzentki innego dostawcy, przy Z3 z recenzją bezpieczeństwa; produkcja klienta - pytanie D3)
argument-hint: <id zmiany>
---

# Plan zmiany

Zmiana: $ARGUMENTS

Komendę prowadzi główna sesja sama. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo przez `uvx`). Do
człowieka idą tylko pytania `[D3]` (ADR 0009, 0014 i 0017 maszynowni); decyzje techniczne w granicach przyjętej
specyfikacji i założenia to D1: zapisujesz je w `design.md`, a recenzentka (przy produkcji klienta człowiek) widzi je przy
przyjęciu planu.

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
5. Klasa (ADR 0014 maszynowni): plan ma tylko zmiana Z2 albo Z3. Jeśli plan zmiany Z2 dokłada wyzwalacz Z3,
   zatrzymaj się: orkiestratorka wycofuje przyjęcie specyfikacji (`masz akceptuj <id> --etap spec
   --wycofaj`), klasa jest poprawiana w nowej sesji `zmiana`, a specyfikację przyjmuje od nowa recenzentka innego dostawcy
   z recenzją bezpieczeństwa (ADR 0017; przy produkcji klienta właściciel na pytanie `[D3]`). Nowy wyzwalacz Z2 (np. kolejna zależność) klasy nie zmienia: zapisz go w `design.md` („Klasa po planie”),
   recenzentka oceni go przy werdykcie planu.
6. `masz check --base --local` (U6 zielone). Nie zmieniaj plików specyfikacji: są zaakceptowane (U5 sprawdza sumy).
   W `stan.md` zapisz raz, na końcu: akceptację specyfikacji (kto, kiedy - z `masz stan`), plan „gotowy, czeka na
   akceptację planu”, liczbę zadań i następny krok. Etap budowy ustawia dopiero `buduj` po akceptacji.
7. Zakończ przyjęciem planu wg klasy z `proposal.md` (ADR 0006 i 0014 maszynowni); podsumowanie: liczba zadań,
   najważniejsze decyzje z `design.md` w 2-4 liniach.
   - Z2 i Z3: prośba do orkiestratorki o werdykt recenzentki innego dostawcy niż autorka (osobna sesja, tylko do odczytu)
     w `openspec/changes/<id>/werdykt-plan.md` (pola jak `werdykt-spec.md`, sumy `design.md` i `tasks.md`). Przy
     zastrzeżeniach poprawiasz plan i prosisz o nowy werdykt. Po `PRZYJMUJĘ` orkiestratorka zapisuje
     `masz akceptuj <id> --etap plan --kto <dostawca/model> --dowod werdykt-plan.md`.
     Gdy innego dostawcy nie ma (błąd narzędzia, limit), przy Z2 recenzja zastępcza wg [ADR 0015](../docs/adr/0015-recenzja-zastepcza.md):
     dostawca autorki innym modelem w świeżej sesji, pola `niezaleznosc` i `proba` w werdykcie, linia w
     `.masz/zalegle-recenzje.md`.
   - Z3 dodatkowo (ADR 0017): werdykt planu ma też recenzję bezpieczeństwa (`- bezpieczenstwo: PRZYJMUJĘ`
     i sekcja `## Bezpieczeństwo` z co najmniej jednym punktem z treścią; kompletność względem wyzwalaczy ocenia
     recenzja); bez innego dostawcy zmiana czeka (recenzji zastępczej przy Z3 nie ma); właściciela nie pytasz.
   - Zmiana z produkcją klienta: pytanie `[D3]` o przyjęcie planu; tylko jawna odpowiedź właściciela, zapis z ID
     wiadomości, cytatem i datą.
   Akceptację zapisuje orkiestratorka (albo człowiek), nigdy sesja, która pisała plan.
