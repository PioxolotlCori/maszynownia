---
description: Budowa zaakceptowanego planu zadanie po zadaniu - wykonawczyni, masz check, weryfikatorka zgodności; na końcu przegląd jakości
argument-hint: <id zmiany> [zadania, np. 1.1-1.4]
---

# Budowa zmiany

Zmiana i zakres: $ARGUMENTS

1. `masz stan`: jeśli zmiana nie ma etapu `plan accepted` albo ma problemy z sumami, przerwij.
2. Odczytaj z `.masz/config.toml` i paczki językowej (`packs/<język>/pack.toml` w pluginie) polecenia testów
   z raportem JUnit i polecenie `check`.
3. Dla każdego nieodhaczonego zadania z `tasks.md`, po kolei:
   1. Uruchom agentkę `wykonawczyni` z treścią zadania, identyfikatorami scenariuszy, plikami z planu i decyzjami
      z `design.md`, które jej dotyczą.
   2. Uruchom testy z raportem JUnit i `masz check --base origin/master --junit <raport>`; czerwone = wróć do
      wykonawczyni z wynikiem.
   3. Uruchom agentkę `weryfikatorka-zgodnosci` dla tego zadania. Werdykt `NIEZGODNE` = wróć do wykonawczyni.
   4. Odhacz zadanie w `tasks.md` (`- [x]`; hak H2 to przepuszcza, bo odhaczenie nie zmienia sumy planu).
4. Po ostatnim zadaniu uruchom agentkę `recenzentka-jakosci` na całym diffie; znaleziska P1 popraw.
5. Jeśli okaże się, że specyfikacja albo plan są błędne: zatrzymaj się i poproś człowieka o wycofanie akceptacji
   (`!masz akceptuj <id> --etap spec|plan --wycofaj`). Nigdy nie obchodź haka H2.
