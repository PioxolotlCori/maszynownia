---
description: Plan techniczny zaakceptowanej zmiany - design.md i tasks.md z identyfikatorami scenariuszy; kończy prośbą o akceptację planu
argument-hint: <id zmiany>
---

# Plan zmiany

Zmiana: $ARGUMENTS

Komendę prowadzi główna sesja sama. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo przez `uvx`).

1. `masz stan`: jeśli zmiana nie ma etapu `spec accepted` albo ma problemy z sumami, przerwij i powiedz, czego brakuje.
2. Przeczytaj `proposal.md`, `stan.md`, delty w `specs/`, dotknięty kod, testy i ADR. W `stan.md` zapisz akceptację
   specyfikacji (kto, kiedy - z `masz stan`) i etap planu „w toku”.
3. Napisz `openspec/changes/<id>/design.md`: kontekst; decyzje (Decision, Rationale, Binds - co wiąże dalszą pracę,
   Prevents - czemu zapobiega, Alternatives); pliki nowe i zmieniane; ryzyka; plan wycofania.
4. Napisz `tasks.md`: pola wyboru `- [ ] 1.1 ...`. Każde zadanie podaje pliki, identyfikatory scenariuszy, które
   pokrywa (np. `(ABC-001.1, ABC-001.2)`), i polecenie, które sprawdza wynik. Każdy scenariusz delty musi wystąpić
   w co najmniej jednym zadaniu (U6). Najpierw test, potem kod.
5. Klasa: jeśli plan dokłada wyzwalacz wyższej klasy niż w `proposal.md` (ADR 0007 maszynowni), zatrzymaj się
   i poproś człowieka o wycofanie akceptacji specyfikacji (`!masz akceptuj <id> --etap spec --wycofaj`) i poprawę klasy.
6. `masz check --base origin/master --local` (U6 zielone). Nie zmieniaj plików specyfikacji: są zaakceptowane (hak H2).
   W `stan.md` zapisz etap planu „gotowy, czeka na akceptację”, liczbę zadań i następny krok.
7. Zakończ prośbą o akceptację planu z poleceniem dla człowieka:
   `!masz akceptuj <id> --etap plan --kto <imię> --dowod "<link albo cytat zgody>"`.
