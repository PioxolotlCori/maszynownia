---
description: Plan techniczny zaakceptowanej zmiany - design.md i tasks.md z identyfikatorami scenariuszy; kończy przyjęciem planu (recenzja na innym modelu niż autorka, przy Z3 recenzja bezpieczeństwa; produkcja klienta - pytanie D3)
argument-hint: <id zmiany>
---

# Plan zmiany

Zmiana: $ARGUMENTS

Komendę prowadzi główna sesja sama. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo przez `uvx`). Do
człowieka idą tylko pytania `[D3]` (ADR 0009, 0014 i 0017 maszynowni); decyzje techniczne w granicach przyjętej
specyfikacji i założenia to D1: zapisujesz je w `design.md`, a recenzentka (przy produkcji klienta człowiek) widzi je przy
przyjęciu planu.

Mała zmiana (`**Tryb**: mała` w `proposal.md`, ADR 0019 maszynowni) nie ma planu: `tasks.md` powstał razem z deltą,
a przyjęcie jest jedno (komenda `zmiana`). Powiedz to i skończ.

1. `masz stan`: jeśli zmiana nie ma etapu `spec accepted` albo ma problemy z sumami, przerwij i powiedz, czego brakuje.
2. Przeczytaj `proposal.md`, `stan.md`, delty w `specs/`, dotknięty kod, testy i ADR.
3. Napisz `openspec/changes/<id>/design.md` z szablonu `${CLAUDE_PLUGIN_ROOT}/templates/change/design.md`, wszystkie
   sekcje: Kontekst; Decyzje (Decision, Rationale, Binds - co wiąże dalszą pracę, Prevents - czemu zapobiega,
   Alternatives); Pliki nowe i zmieniane; Klasa po planie; Ryzyka; Plan wycofania; Decyzje do `docs/adr/` przy
   zamknięciu. Sekcja bez treści dostaje „brak” z powodem, nie znika.
4. Napisz `tasks.md`: pola wyboru `- [ ] 1.1 ...`. Każde zadanie podaje pliki, identyfikatory scenariuszy, które
   pokrywa (np. `(ABC-001.1, ABC-001.2)`), i polecenie, które sprawdza wynik. Każdy scenariusz delty musi wystąpić
   w co najmniej jednym zadaniu (U6). Najpierw test, potem kod.
   - Zadanie z linii `**Podgląd**: po zadaniu 1.<n>` w `proposal.md` musi istnieć i dawać coś do obejrzenia (działająca
     strona albo zrzut), a kolejność pierwszego kroku układasz pod nie (ADR 0020 maszynowni).
   - Sprawdzenie ręczne (telefon, przeglądarki, klawiatura, wydruk) to zadanie w tym kroku, którego dotyczy, nie jedno
     zbiorcze na końcu.
   - Identyfikatory scenariuszy stoją w linii zadania (`- [ ] ...`), nigdy w podpunkcie ani w opisie pod nim:
     U6 liczy tylko linie zadań, a identyfikator poza nimi zgłasza jako błąd.
5. Klasa (ADR 0014 maszynowni): plan ma tylko zmiana Z2 albo Z3. Jeśli plan zmiany Z2 dokłada wyzwalacz Z3,
   zatrzymaj się: orkiestratorka wycofuje przyjęcie specyfikacji (`masz akceptuj <id> --etap spec
   --wycofaj`), klasa jest poprawiana w nowej sesji `zmiana`, a specyfikację przyjmuje od nowa recenzja bezpieczeństwa
   na innym modelu niż autorka (przy produkcji klienta właściciel na pytanie `[D3]`). Nowy wyzwalacz Z2 (np. kolejna zależność) klasy nie zmienia: zapisz go w `design.md` („Klasa po planie”),
   recenzentka oceni go przy recenzji planu.
6. `masz check --base --local` (U6 zielone). Nie zmieniaj plików specyfikacji: są zaakceptowane (U5 sprawdza sumy).
   W `stan.md` zapisz raz, na końcu: akceptację specyfikacji (kto, kiedy - z `masz stan`), plan „gotowy, czeka na
   akceptację planu”, liczbę zadań i następny krok. Etap budowy ustawia dopiero `buduj` po akceptacji.
7. Zakończ przyjęciem planu wg klasy z `proposal.md` (ADR 0006 i 0014 maszynowni); podsumowanie: liczba zadań,
   najważniejsze decyzje z `design.md` w 2-4 liniach.
   - Z2 i Z3: prośba do orkiestratorki o recenzję planu na innym modelu niż autorka (osobna sesja, tylko do odczytu).
     Przy zastrzeżeniach poprawiasz plan i prosisz o ponowną recenzję. Po przyjęciu orkiestratorka zapisuje
     `masz akceptuj <id> --etap plan --kto <dostawca/model> --dowod "<wynik, data, uwagi>"` (odmawia przy
     modelu z linii `Autorka:`, także zapisanym inaczej, i gdy tej linii nie ma). Przy Z3 to recenzja bezpieczeństwa: notatka
     ma też `; bezpieczeństwo: <co sprawdzono i wynik>` (ADR 0021 maszynowni); właściciela nie pytasz.
   - Zmiana z produkcją klienta: pytanie `[D3]` o przyjęcie planu; tylko jawna odpowiedź właściciela, zapis z ID
     wiadomości, cytatem, datą i `; bezpieczeństwo: <wynik recenzji>`.
   Akceptację zapisuje orkiestratorka (albo człowiek), nigdy sesja, która pisała plan.
