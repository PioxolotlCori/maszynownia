---
status: accepted
date: 2026-12-20
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz akceptuj i U5 (werdykt przy Z3 tylko z polem bezpieczenstwo i sekcją Bezpieczeństwo; N4 bez zmian); komendy zmiana, plan, buduj, zamknij (krok właściciela, pole Z3 „co i dlaczego” w opisie PR, zgoda właściciela przy produkcji klienta); recenzja bezpieczeństwa innego dostawcy
---

# ADR 0017: Z3 przyjmuje i scala agentka, właściciel tylko do kroków, których agentka nie może zrobić

Zmienia [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (kto przyjmuje specyfikację i plan Z3 i kto zgadza się na
scalenie), [ADR 0015](0015-recenzja-zastepcza.md) (recenzja zastępcza przy Z3), [ADR 0006](0006-akceptacja.md),
[ADR 0009](0009-klasy-decyzji.md) (co jest pytaniem D3) i [ADR 0011](0011-zgoda-i-scalanie.md) (zgoda właściciela
już tylko przy produkcji klienta).

Decyzja właściciela repo w rozmowie 2026-12-20 (odpowiedź na pytanie, kto scala PR-y budowy jądra; opcja A: agentka
scala sama po zielonym CI i niezależnej recenzji, a właściciel dostaje tylko sekrety, uprawnienia, bramki i wdrożenia),
cytat dosłowny (bez numeru prośby na początku, bo repo nie trzyma numerów zadań):

> „A -> ale ja chce dostać tylko to co wymaga wpisania hasła żebyś żadnych nie miała. Uprawnienia, itp żeczy któe
> możesz sama to sobie zmerguj, czyli jeszcze luźniej i zapisz tak ogólnie w tej najwyższej klasie ryzyka. luzujemy
> trochę.”

## Context and Problem Statement

Po ADR 0014 właściciel przyjmował każdą specyfikację i plan Z3 i dawał zgodę na scalenie każdego PR Z3 (sekrety,
migracja danych, produkcja klienta, uprawnienia, osłabienie kontroli). Większość takich zmian agentka mogłaby
sprawdzić i scalić sama, a właściciel i tak tylko czytał opis i odpowiadał „tak”. Właściciel chce dostawać wyłącznie
to, czego agentka zrobić nie może, bo nie ma hasła i mieć go nie powinna. Jak zostawić Z3 najostrzejszą klasą,
a zdjąć z niej obowiązkową zgodę właściciela?

## Decision Drivers

- Właściciel dostaje tylko kroki, które wymagają jego hasła, konta albo uprawnień administratora.
- Z3 dalej znaczy „najwyższe ryzyko”: więcej kontroli niż przy Z2, nie mniej.
- Każde przyjęcie Z3 ma ślad w repo, sprawdzany w CI (`masz check`), jak przy Z1 i Z2.
- Produkcja klienta to nie system właściciela i nie jego dane: tam decyzja zostaje u człowieka.

## Considered Options

- A: Z3 przyjmuje i scala agentka po recenzji bezpieczeństwa innego dostawcy; właściciel tylko do kroków, których
  agentka nie może zrobić, i przy produkcji klienta.
- B: bez zmian (ADR 0014: Z3 zawsze przez właściciela).
- C: Z3 znika, wyzwalacze trafiają do Z2.

## Decision Outcome

Wybrana opcja: A.

### Co zostaje

- **Z3 zostaje najwyższą klasą** z tymi samymi wyzwalaczami (tabela w ADR 0014): sekrety, migracja danych, która
  zmienia lub usuwa dane albo nie ma drogi wstecz, produkcja klienta i jej zapas, uprawnienia, osłabienie kontroli
  sprawdzających agenta. Wątpliwość = wyższa klasa.
- Przegląd jak przy Z2 (weryfikatorka zgodności, recenzentka jakości) i tryb bezpieczeństwa każdej recenzji.

### Kto przyjmuje i kto scala Z3

- **Specyfikację i plan Z3** przyjmuje recenzentka innego dostawcy niż autorka, osobno specyfikację i osobno plan,
  tak samo jak przy Z2, i robi przy tym recenzję bezpieczeństwa (lista z ADR 0014, „Co sprawdza każda recenzja”).
  Gdy innego dostawcy nie ma, recenzja zastępcza według ADR 0015 (pola `niezaleznosc` i `proba`, wpis w
  `.masz/zalegle-recenzje.md`, później recenzja innego dostawcy).
- **PR Z3 scala agentka**, gdy są wszystkie warunki:
  - zielone CI na ostatnim commicie PR,
  - recenzja bezpieczeństwa całego diffu przez innego dostawcę niż autorka (albo zastępcza według ADR 0015,
    z wpisem `- pr-<numer>` w zaległych recenzjach),
  - werdykt recenzji bez P1 i P2,
  - przy migracji danych: próba na sucho na kopii danych (polecenie, liczba zmienionych rekordów, czas, droga
    wstecz), wynik w opisie PR,
  - przy osłabieniu kontroli: powód, ryzyko i wyzwalacz powrotu w opisie PR albo wiersz w rejestrze odstępstw repo;
    recenzja potwierdza, że poluzowanie jest tak wąskie, jak opisano, inaczej P1.
- **Właściciel jest informowany, nie pytany:** opis każdego PR Z3 ma pole `Z3: co i dlaczego` (jedno, dwa zdania:
  który wyzwalacz, co się zmienia, dlaczego), żeby dało się takie PR-y odszukać, a podsumowanie dnia wymienia
  scalone PR-y Z3.

### Kiedy właściciel jest potrzebny

1. **Krok właściciela:** krok wymaga czegoś, czego agentka nie ma i mieć nie powinna:
   - wpisania albo zmiany wartości sekretu (hasło, token, klucz),
   - zalogowania się na konto właściciela (ustawienia jego konta, zaproszenie wysłane z jego konta, panel
     urządzenia za jego hasłem),
   - polecenia z uprawnieniami administratora na hoście, na którym agentka nie może go uruchomić.

   Wtedy prośba do właściciela dotyczy **tylko tego kroku** (co wpisać, gdzie, jakim poleceniem), nie przyjęcia
   całej zmiany. Reszta zmiany idzie ścieżką Z3 wyżej.
2. **Produkcja klienta:** zmiana z wyzwalaczem „produkcja klienta i jej zapas” nadal wymaga jawnej zgody właściciela
   (pytanie `[D3]`, dowód w PR według ADR 0011), bo to nie jego system i nie jego dane. Specyfikację i plan takiej
   zmiany przyjmuje właściciel wiadomością (`--dowod "<ID wiadomości>: „<cytat>”, <RRRR-MM-DD>"`), jak dotąd.

Pozostałe pytania D3 bez zmian (sprzeczność bez zapisanej decyzji, czerwony test spoza listy znanych błędów
lokalnych, zmiana reguł procesu z retrospektywy). Wyzwalacz Z3 sam w sobie nie jest już pytaniem D3.

### Co sprawdza `masz`

- `masz akceptuj` i U5 przyjmują werdykt (`werdykt-spec.md`, `werdykt-plan.md`) także przy `**Klasa**: Z3`, ale
  tylko z recenzją bezpieczeństwa w tym samym pliku:
  - w nagłówku (przed pierwszą sekcją `##`) pole `- bezpieczenstwo: PRZYJMUJĘ`,
  - sekcja `## Bezpieczeństwo` z co najmniej jednym punktem listy poza blokiem kodu: co recenzentka sprawdziła
    dla każdego wyzwalacza Z3 (np. `- uprawnienia: rola sprawdzana w API, nie da się obejść`).
- Inna wartość pola `bezpieczenstwo` niż `PRZYJMUJĘ` (np. `ZASTRZEŻENIA`) odrzuca werdykt każdej klasy. Przy Z1 i Z2
  pole i sekcja są opcjonalne.
- N4 bez zmian: dostawca werdyktu inny niż autorki (albo recenzja zastępcza z ADR 0015), autorka w werdykcie zgodna
  z `stan.md`, sumy plików, decyzja `PRZYJMUJĘ`.
- Wiadomość właściciela dalej przyjmuje każdą klasę (produkcja klienta, zmiany przyjęte przed tym ADR).
- `masz` nie rozpozna z plików, że zmiana dotyczy produkcji klienta: tego pilnuje klasa w `proposal.md`
  z wyzwalaczami, komendy `zmiana`, `plan` i `zamknij` oraz każda recenzja (wyzwalacz widoczny w diffie, a brak
  zgody właściciela = P1).

### Consequences

- Dobre, bo właściciel dostaje tylko kroki z hasłem i decyzje o cudzej produkcji; reszta Z3 nie czeka na niego.
- Dobre, bo przyjęcie Z3 ma teraz ślad sprawdzany w CI (werdykt, sumy, recenzja bezpieczeństwa), a nie tylko cytat
  wiadomości, którego CI nie sprawdzi.
- Złe, bo agentka scala sama zmiany uprawnień i poluzowania kontroli, które sprawdzają ją samą. Ochrona: recenzja
  bezpieczeństwa innego dostawcy, warunek „powód, ryzyko, wyzwalacz powrotu” przy poluzowaniu, osobny PR bramek
  (U9), pole `Z3: co i dlaczego` w opisie PR i podsumowanie dnia, w którym właściciel widzi każdą taką zmianę.
- Złe, bo werdykt przy Z3 pisze orkiestratorka z odpowiedzi recenzentki, więc zmyślony werdykt z sekcją
  bezpieczeństwa przejdzie `masz check` tak samo jak zmyślona akceptacja (ADR 0006); łapie to przegląd śladu.
- Złe, bo przy recenzji zastępczej Z3 przechodzi bez innego dostawcy, dopóki zaległa recenzja się nie odbędzie.
- Wyzwalacz powrotu do zgody właściciela przy Z3: scalona zmiana Z3, która zepsuła coś, czego nie dało się tanio
  cofnąć, albo poluzowanie kontroli, którego recenzja nie zauważyła.

### Confirmation

`tests/test_z3_review.py`: werdykt Z3 z recenzją bezpieczeństwa przyjęty i U5 zielone; bez pola, bez sekcji,
z sekcją bez punktów listy albo w bloku kodu, z `ZASTRZEŻENIA` = odmowa; recenzja bezpieczeństwa dostawcy autorki
nie zdejmuje N4; U5 oblewa, gdy sekcja zniknie albo klasa wzrośnie do Z3 po przyjęciu; wiadomość właściciela dalej
przyjmuje Z3. `tests/test_substitute.py`: recenzja zastępcza przyjmuje Z3 tylko z recenzją bezpieczeństwa. Komendy
`zmiana`, `plan`, `buduj`, `zamknij`, `docs/reference/proces.json` (klasy, role, decyzje).

## Pros and Cons of the Options

### B: bez zmian

- Dobre, bo człowiek widzi każdą zmianę Z3 przed scaleniem.
- Złe, bo właściciel dostaje pracę, której nie chce, a jego „tak” nie dodaje kontroli, której nie robi recenzja.

### C: Z3 znika

- Dobre, bo prościej: dwie klasy.
- Złe, bo znika rozróżnienie zmian najgroźniejszych: recenzja bezpieczeństwa, próba na sucho i ślad w opisie PR
  przestają być obowiązkowe.
