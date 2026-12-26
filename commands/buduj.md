---
description: Budowa zaakceptowanego planu zadanie po zadaniu - każda agentka w turze (masz tura), masz check, weryfikatorka zgodności; na końcu przegląd jakości
argument-hint: <id zmiany> [zadania, np. 1.1-1.4]
---

# Budowa zmiany

Zmiana i zakres: $ARGUMENTS

Komendę prowadzi główna sesja; zadania robią agentki. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo
przez `uvx`). Każde uruchomienie agentki to tura (ADR 0008 maszynowni): `masz tura start` przed, `masz tura
zamknij` po. Agentka nie robi `git commit`; commit tury robi `masz` po sprawdzeniu zakresu (hak H3 odmawia
`git commit` w otwartej turze). Do człowieka idą tylko pytania `[D3]` (ADR 0009, 0014
i 0017 maszynowni); D1 robisz sama i meldujesz w `stan.md`.

1. `masz stan`: jeśli zmiana nie ma etapu `plan accepted` albo ma problemy z sumami, przerwij. Akceptacja planu to
   krok między komendami (zapis orkiestratorki po werdykcie recenzentki, przy Z3 z recenzją bezpieczeństwa, albo po odpowiedzi właściciela przy produkcji klienta), więc etap
   ustawia dopiero ta komenda: w `stan.md` zapisz akceptację planu (kto, kiedy - z `masz stan`) i budowę „w toku,
   0/N zadań”; odczytaj klasę zmiany. Sprawdź tabelę „Pytania do człowieka” w `stan.md`: otwarte D3, które blokują
   budowę, = przerwij.
2. Odczytaj z `.masz/config.toml` i paczki językowej (`packs/<język>/pack.toml` w pluginie) polecenia testów
   z raportem JUnit i polecenie `check`. Drzewo musi być czyste (tura zaczyna się od HEAD): zmiany głównej sesji
   zacommituj przed pierwszą turą.
3. Dla każdego nieodhaczonego zadania z `tasks.md`, po kolei:
   1. Otwórz turę budowy z zakresem z planu (pliki zadania z `tasks.md` i sekcji „Pliki nowe i zmieniane”
      w `design.md`; globy możliwie wąskie):
      `masz tura start --rola wykonawczyni --zmiana <id> --zakres '<glob>' [--zakres ...]
      --narzedzia Read,Grep,Glob,Edit,Write,Bash --wynik "<zadanie N.M: co ma powstać>"` (opcjonalnie `--kroki`,
      `--koszt`). Zaakceptowanych artefaktów (`proposal.md`, delty, `design.md`) tura nie obejmie nigdy.
   2. Uruchom agentkę `wykonawczyni` z treścią zadania, identyfikatorami scenariuszy, plikami z planu, decyzjami
      z `design.md`, które jej dotyczą, i zleceniem wypisanym przez `masz tura start` (zakres, budżet, wynik).
   3. Uruchom testy z raportem JUnit w `.masz/tmp/` i `masz check --base --junit <raport>`; czerwone = wróć do
      wykonawczyni z wynikiem (ta sama tura). `masz stan --junit <raport>` pokazuje przy zmianie scenariusze delty
      z testami i wynikami: scenariusze zadania mają test `passed`.
   4. `masz tura zamknij -m "<typ>(<zakres>): <zadanie N.M>"` (conventional commits). Odrzucenie (kod != 0) wypisuje
      pliki spoza zakresu z powodem: wróć do wykonawczyni, żeby je cofnęła, i zamknij ponownie. Jeśli zadanie
      naprawdę potrzebuje pliku spoza planu, to odstępstwo od planu (krok 5), a nie szerszy zakres.
   5. Otwórz turę tylko do odczytu: `masz tura start --rola weryfikatorka-zgodnosci --zmiana <id>
      --narzedzia Read,Grep,Glob,Bash --wynik "werdykt dla zadania N.M"`, uruchom agentkę `weryfikatorka-zgodnosci`
      dla tego zadania, potem `masz tura zamknij` (każda zmiana w drzewie = tura odrzucona; cofnij zmiany i porzuć
      turę `masz tura porzuc`, werdykt takiej tury jest nieważny - uruchom weryfikację ponownie). Werdykt
      `NIEZGODNE` = nowa tura budowy dla poprawki.
   6. Odhacz zadanie w `tasks.md` (`- [x]`; hak H2 to przepuszcza, bo odhaczenie nie zmienia sumy planu) dopiero,
      gdy każdy jego scenariusz ma test ze znacznikiem (U6); bez testu zostaje nieodhaczone. Dopisz
      werdykt do `werdykty.md` zmiany (szablon `${CLAUDE_PLUGIN_ROOT}/templates/change/werdykty.md`: numer
      zadania, `ZGODNE`, commit tury budowy, `weryfikatorka-zgodnosci`), zaktualizuj w `stan.md` licznik zadań
      i następny krok i zacommituj te pliki sama (poza turą, przed następną).
4. Po ostatnim zadaniu otwórz turę tylko do odczytu `--rola recenzentka-jakosci` i uruchom agentkę
   `recenzentka-jakosci` na całym diffie, potem `masz tura zamknij`. Zawsze sprawdza klasę wobec diffu (wyzwalacz
   spoza propozycji albo za niska klasa = P1) i, gdy diff dotyka CI, wdrożenia albo bramek, czy nie luzują reguł;
   tryb bezpieczeństwa przy Z3, przy Z2 z siecią lub danymi osobowymi i przy każdej zmianie CI, wdrożenia albo
   bramek (ADR 0014). Znaleziska P1 i P2 popraw w turach budowy (D1), o P3 zdecyduj sama i zapisz decyzję (D1).
   Wynik przeglądu bez P1/P2 dopisz w `werdykty.md` jako wiersz `recenzja | brak P1/P2 | <commit> |
   recenzentka-jakosci`. W `stan.md` zapisz budowę jako zakończoną i wynik przeglądu.
   Zmiana z kompletem zadań jest zbudowana (`masz stan`: built) i `masz check` (U6) jest czerwone, dopóki nie
   zostanie zamknięta: `zamknij` idzie w tym samym PR, przed scaleniem.
5. Jeśli okaże się, że specyfikacja albo plan są błędne albo zadanie potrzebuje pliku lub decyzji spoza planu:
   zatrzymaj się. Orkiestratorka wycofuje przyjęcie poza sesją etapu (`masz akceptuj <id> --etap spec|plan
   --wycofaj`), a poprawione pliki przyjmuje od nowa recenzentka innego dostawcy (nowy werdykt, przy Z3 z recenzją
   bezpieczeństwa) albo właściciel na pytanie `[D3]` (produkcja klienta; brak odpowiedzi = budowa czeka). Nigdy nie obchodź haka H2 ani zakresu tury.
6. Recenzja znalazła P1 w commicie z etapu specyfikacji albo planu (nie z budowy, np. zmiana konfiguracji bramki
   albo poprawka narzędzia dorzucona przy pisaniu delty): zatrzymaj się. Nie zmieniaj zaakceptowanych plików
   i nie poprawiaj tego w PR zmiany. Poprawkę wynieś do osobnego PR z własną klasą wg ADR 0014 (np. poluzowanie
   bramki = Z3: scalasz po recenzji bezpieczeństwa innego dostawcy, z powodem, ryzykiem i wyzwalaczem powrotu
   w opisie PR, ADR 0017 maszynowni; zaostrzenie = Z1), a w `stan.md` opisz znalezisko, numer PR poprawki
   i to, na co budowa czeka. Budowa rusza dalej po scaleniu poprawki.
