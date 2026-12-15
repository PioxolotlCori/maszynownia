---
description: Budowa zaakceptowanego planu zadanie po zadaniu - wykonawczyni, masz check, weryfikatorka zgodności; na końcu przegląd jakości
argument-hint: <id zmiany> [zadania, np. 1.1-1.4]
---

# Budowa zmiany

Zmiana i zakres: $ARGUMENTS

Komendę prowadzi główna sesja; zadania robią agentki. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo
przez `uvx`).

1. `masz stan`: jeśli zmiana nie ma etapu `plan accepted` albo ma problemy z sumami, przerwij. Akceptacja planu to
   krok człowieka między komendami, więc etap ustawia dopiero ta komenda: w `stan.md` zapisz akceptację planu (kto,
   kiedy - z `masz stan`) i budowę „w toku, 0/N zadań”; odczytaj klasę ryzyka.
2. Odczytaj z `.masz/config.toml` i paczki językowej (`packs/<język>/pack.toml` w pluginie) polecenia testów
   z raportem JUnit i polecenie `check`.
3. Dla każdego nieodhaczonego zadania z `tasks.md`, po kolei:
   1. Uruchom agentkę `wykonawczyni` z treścią zadania, identyfikatorami scenariuszy, plikami z planu i decyzjami
      z `design.md`, które jej dotyczą.
   2. Uruchom testy z raportem JUnit i `masz check --base origin/master --junit <raport>`; czerwone = wróć do
      wykonawczyni z wynikiem. `masz stan --junit <raport>` pokazuje przy zmianie scenariusze delty z testami
      i wynikami: scenariusze zadania mają test `passed`.
   3. Uruchom agentkę `weryfikatorka-zgodnosci` dla tego zadania. Werdykt `NIEZGODNE` = wróć do wykonawczyni.
   4. Odhacz zadanie w `tasks.md` (`- [x]`; hak H2 to przepuszcza, bo odhaczenie nie zmienia sumy planu)
      i zaktualizuj w `stan.md` licznik zadań i następny krok.
4. Po ostatnim zadaniu uruchom agentkę `recenzentka-jakosci` na całym diffie (przy klasie K3 w trybie K3: także
   recenzja bezpieczeństwa); znaleziska P1 popraw. W `stan.md` zapisz budowę jako zakończoną i wynik przeglądu.
5. Jeśli okaże się, że specyfikacja albo plan są błędne: zatrzymaj się i poproś człowieka o wycofanie akceptacji
   (`!masz akceptuj <id> --etap spec|plan --wycofaj`). Nigdy nie obchodź haka H2.
6. Recenzja znalazła P1 w commicie z etapu specyfikacji albo planu (nie z budowy, np. zmiana konfiguracji bramki
   albo poprawka narzędzia dorzucona przy pisaniu delty): zatrzymaj się. Nie zmieniaj zaakceptowanych plików
   i nie poprawiaj tego w PR zmiany. Poprawkę wynieś do osobnego PR z własną klasą wg ADR 0007 (np. zmiana bramek
   = K3, chyba że `.masz/config.toml` deleguje ją agentowi), a w `stan.md` opisz znalezisko, numer PR poprawki
   i to, na co budowa czeka. Budowa rusza dalej po scaleniu poprawki.
