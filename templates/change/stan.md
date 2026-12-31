# Stan: id-zmiany

Pamięć zmiany między sesjami (ADR 0001 maszynowni). Tworzy ją komenda `zmiana`, a na końcu swojego kroku
aktualizuje każda komenda (`plan`, `buduj` po każdym zadaniu, `zamknij` przed archiwizacją). Retrospektywa idzie do
`.masz/retro/`, nie tutaj. Akceptacje przepisuje z `masz stan` następna komenda; `masz akceptuj` tego pliku nie
zmienia. Plik nie jest objęty akceptacją.

Klasa zmiany: Z? (z `proposal.md`, ADR 0014 maszynowni).

Autorka: `<dostawca>/<model>`

Tę linię czyta `masz akceptuj` (ADR 0019 i 0021): odmawia, gdy jej brak albo gdy `--kto` to ten sam model, także
zapisany inaczej (bez dostawcy, bez marki, z datą). Recenzja specyfikacji, planu i diffu idzie na inny model. Jeden model w linii,
bez nawiasów `<>`.

| Etap | Stan | Kiedy | Kto |
| --- | --- | --- | --- |
| Propozycja i delta (`zmiana`) | w toku | RRRR-MM-DD | agent |
| Przyjęcie specyfikacji (recenzja, przy Z3 bezpieczeństwa; produkcja klienta: D3; zapis `masz akceptuj --etap spec` przez orkiestratorkę) | brak | - | recenzentka na innym modelu albo właściciel (produkcja klienta) |
| Plan: `design.md`, `tasks.md` (`plan`) | nie zaczęty | - | - |
| Przyjęcie planu (recenzja, przy Z3 bezpieczeństwa; produkcja klienta: D3; zapis przez orkiestratorkę) | brak | - | recenzentka na innym modelu albo właściciel (produkcja klienta) |
| Budowa (`buduj`) | 0/N zadań | - | - |
| Recenzja całego diffu (`recenzja.md`) | - | - | recenzentka na innym modelu |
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
