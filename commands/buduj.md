---
description: Budowa zaakceptowanego planu zadanie po zadaniu - agentka robi zadanie i commit, masz check; na końcu jedna recenzja całego diffu na innym modelu niż autorka
argument-hint: <id zmiany> [zadania, np. 1.1-1.4]
---

# Budowa zmiany

Zmiana i zakres: $ARGUMENTS

Komendę prowadzi główna sesja; zadania robią agentki. `masz` jak w komendzie `zmiana` (z `bin/` pluginu albo
przez `uvx`). Do człowieka idą tylko pytania `[D3]` (ADR 0009, 0014 i 0017 maszynowni); D1 robisz sama i meldujesz
w `stan.md`.

Mała zmiana (`**Tryb**: mała` w `proposal.md`, ADR 0019 maszynowni) nie ma `design.md` ani `stan.md`: kroki o nich
pomijasz (decyzje bierzesz z `proposal.md`, a w kroku 1 nic nie zapisujesz), a jej przyjęcie wycofuje się jednym
`masz akceptuj <id> --wycofaj`, bez `--etap` (kroki 5 i 6).

1. `masz stan`: jeśli zmiana nie ma etapu `plan accepted` albo ma problemy z sumami, przerwij. Akceptacja planu to
   krok między komendami (zapis orkiestratorki po recenzji na innym modelu niż autorka, albo po odpowiedzi właściciela przy produkcji klienta), więc etap
   ustawia dopiero ta komenda: w `stan.md` zapisz akceptację planu (kto, kiedy - z `masz stan`) i budowę „w toku,
   0/N zadań”; odczytaj klasę zmiany. Sprawdź tabelę „Pytania do człowieka” w `stan.md`: otwarte D3, które blokują
   budowę, = przerwij.
2. Odczytaj z `.masz/config.toml` i paczki językowej (`packs/<język>/pack.toml` w pluginie) polecenia testów
   z raportem JUnit i polecenie `check`. Zmiany głównej sesji zacommituj przed pierwszym zadaniem.
3. Dla każdego nieodhaczonego zadania z `tasks.md`, po kolei:
   1. Uruchom agentkę `wykonawczyni` z treścią zadania, identyfikatorami scenariuszy, plikami z planu (`tasks.md`
      i sekcja „Pliki” w `design.md`) i decyzjami z `design.md`, które jej dotyczą. Agentka robi zadanie i sama
      commituje (conventional commits).
   2. Uruchom testy z raportem JUnit w `.masz/tmp/` i `masz check --base --junit <raport>`; czerwone = wróć do
      wykonawczyni z wynikiem. `masz stan --junit <raport>` pokazuje przy zmianie scenariusze delty z testami
      i wynikami: scenariusze zadania mają test `passed`.
   3. Sprawdź `git log` i `git show --stat` commitów zadania: plik spoza planu to odstępstwo (krok 5), a nie coś, co
      przechodzi po cichu.
   4. Odhacz zadanie w `tasks.md` (`- [x]`; odhaczenie nie zmienia sumy planu) dopiero, gdy każdy jego scenariusz ma
      test ze znacznikiem (U6); bez testu zostaje nieodhaczone. Zaktualizuj w `stan.md` licznik zadań i następny krok
      i zacommituj te pliki.
   5. Po zadaniu z linii `**Podgląd**` w `proposal.md` orkiestratorka pokazuje właścicielowi zrzut albo działający podgląd,
      z jednym pytaniem, co zmienić. Zadania, które nie zależą od wyglądu, robisz dalej; na kolejne ekrany czekasz
      na odpowiedź, a uwagi wchodzą do planu (krok 5 niżej). Datę i odpowiedź zapisz od razu w `stan.md` (mała zmiana:
      w `recenzja.md`); podasz je przy zamknięciu.
4. Po ostatnim zadaniu uruchom jedną recenzję całego diffu: agentkę `recenzentka-jakosci` (tylko czyta) na innym
   modelu niż autorka (model podany wprost; inny dostawca, dopóki jest jego limit; jego brak niczego nie wstrzymuje). Sprawdza zgodność kodu i testów
   ze scenariuszami i planem, klasę wobec diffu (wyzwalacz spoza propozycji albo za niska klasa = P1) i, gdy diff
   dotyka CI, wdrożenia albo bramek, czy nie luzują reguł; tryb bezpieczeństwa przy Z3, przy Z2 z siecią lub danymi
   osobowymi i przy każdej zmianie CI, wdrożenia albo bramek (ADR 0014). Recenzentka dostaje wynik `masz check --base`
   i rozstrzyga każdą linię `note U9` w notatce recenzji (poluzowanie = Z3). Znaleziska P1 i P2 popraw przez wykonawczynię
   (D1), o P3 zdecyduj sama i zapisz decyzję (D1). Wynik zapisz w `recenzja.md` w katalogu zmiany, np.
   `- <RRRR-MM-DD> <dostawca/model>: znaleziono: <co>; poprawiono: <co>, <commit>` (przy Z3 także `; bezpieczeństwo: <co sprawdzono i wynik>`) z rozstrzygnięciem każdej uwagi `note U9`
   (zwykła notatka; `masz` przy archiwum sprawdza tylko, że nie jest pusta). W `stan.md` zapisz budowę jako zakończoną.
   Zmiana z kompletem zadań jest zbudowana (`masz stan`: built) i `masz check` (U6) jest czerwone, dopóki nie
   zostanie zamknięta: `zamknij` idzie w tym samym PR, przed scaleniem.
5. Jeśli okaże się, że specyfikacja albo plan są błędne albo zadanie potrzebuje pliku lub decyzji spoza planu:
   zatrzymaj się. Orkiestratorka wycofuje przyjęcie (`masz akceptuj <id> --etap spec|plan --wycofaj`), a poprawione
   pliki przyjmuje od nowa recenzja na innym modelu niż autorka (przy Z3 bezpieczeństwa) albo
   właściciel na pytanie `[D3]` (produkcja klienta; brak odpowiedzi = budowa czeka). Nigdy nie zmieniaj przyjętych
   plików przed wycofaniem przyjęcia.
6. Recenzja znalazła P1 w commicie z etapu specyfikacji albo planu (nie z budowy, np. zmiana konfiguracji bramki
   albo poprawka narzędzia dorzucona przy pisaniu delty): zatrzymaj się. Nie zmieniaj zaakceptowanych plików
   i nie poprawiaj tego w PR zmiany. Poprawkę wynieś do osobnego PR z własną klasą wg ADR 0014 (np. poluzowanie
   bramki = Z3: scalasz po recenzji bezpieczeństwa na innym modelu, z powodem, ryzykiem i wyzwalaczem powrotu
   w opisie PR, ADR 0017 maszynowni; zaostrzenie = Z1), a w `stan.md` opisz znalezisko, numer PR poprawki
   i to, na co budowa czeka. Budowa rusza dalej po scaleniu poprawki.
