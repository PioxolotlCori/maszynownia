# Stan: id-zmiany

Pamięć zmiany między sesjami (ADR 0001 maszynowni). Tworzy ją komenda `zmiana`, a na końcu swojego kroku
aktualizuje każda komenda (`plan`, `buduj` po każdym zadaniu, `zamknij` przed archiwizacją). Retrospektywa idzie do
`.masz/retro/`, nie tutaj. Akceptacje przepisuje z `masz stan` następna komenda; `masz akceptuj` tego pliku nie
zmienia. Plik nie jest objęty akceptacją, więc hak H2 go przepuszcza.

Klasa zmiany: Z? (z `proposal.md`, ADR 0014 maszynowni).

Autorka: `<dostawca>/<model>`

Tę linię czyta `masz` (N4, ADR 0014): recenzentka, której werdykt przyjmuje specyfikację i plan, musi być innego
dostawcy niż tu podany. Jedna linia, bez nawiasów `<>`.

| Etap | Stan | Kiedy | Kto |
| --- | --- | --- | --- |
| Propozycja i delta (`zmiana`) | w toku | RRRR-MM-DD | agent |
| Przyjęcie specyfikacji (Z1 stanu zastanego i Z2: `werdykt-spec.md`, Z3: D3; zapis `masz akceptuj --etap spec` poza sesją etapu) | brak | - | recenzentka innego dostawcy albo właściciel |
| Plan: `design.md`, `tasks.md` (`plan`) | nie zaczęty | - | - |
| Przyjęcie planu (Z2: `werdykt-plan.md`, Z3: D3; zapis poza sesją etapu) | brak | - | recenzentka innego dostawcy albo właściciel |
| Budowa (`buduj`) | 0/N zadań | - | - |
| Zamknięcie: archiwum, ADR, PR (`zamknij`) | - | - | - |

Identyfikatory zajęte przez zmianę: PRE-001..PRE-00N (prefiks `PRE` nowy albo istniejący, zdolność `<zdolność>`).

Następny krok: jedno zdanie - co i kto robi teraz.

Pytania do człowieka (tylko D3, ADR 0009 i 0014 maszynowni; bez odpowiedzi zmiana czeka):

| Pytanie | Co blokuje | Odpowiedź |
| --- | --- | --- |
| brak | - | - |

Decyzje D1 podjęte przez agenta (krótko, z miejscem zapisu):

- brak

Ustalenia robocze (nie decyzje; decyzje idą do `design.md`):

- brak
