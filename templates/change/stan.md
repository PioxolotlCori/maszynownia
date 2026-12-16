# Stan: id-zmiany

Pamięć zmiany między sesjami (ADR 0001 maszynowni). Tworzy ją komenda `zmiana`, a na końcu swojego kroku
aktualizuje każda komenda (`plan`, `buduj` po każdym zadaniu, `zamknij` przed archiwizacją). Retrospektywa idzie do
`.masz/retro/`, nie tutaj. Akceptacje przepisuje z `masz stan` następna komenda; `masz akceptuj` tego pliku nie
zmienia. Plik nie jest objęty akceptacją, więc hak H2 go przepuszcza.

Klasa ryzyka: K? (z `proposal.md`).

| Etap | Stan | Kiedy | Kto |
| --- | --- | --- | --- |
| Propozycja i delta (`zmiana`) | w toku | RRRR-MM-DD | agent |
| Akceptacja specyfikacji (D3; zapis `masz akceptuj --etap spec` poza sesją etapu) | brak | - | właściciel |
| Plan: `design.md`, `tasks.md` (`plan`) | nie zaczęty | - | - |
| Akceptacja planu (K2: D2 z defaultem, K3: D3; zapis poza sesją etapu) | brak | - | właściciel |
| Budowa (`buduj`) | 0/N zadań | - | - |
| Zamknięcie: archiwum, ADR, PR (`zamknij`) | - | - | - |

Identyfikatory zajęte przez zmianę: PRE-001..PRE-00N (prefiks `PRE` nowy albo istniejący, zdolność `<zdolność>`).

Następny krok: jedno zdanie - co i kto robi teraz.

Pytania do człowieka (klasy decyzji D2/D3, ADR 0009 maszynowni; D2 po terminie zamyka default, D3 czeka):

| Pytanie | Klasa | Default (D2) | Termin | Odpowiedź |
| --- | --- | --- | --- | --- |
| brak | - | - | - | - |

Decyzje D1 podjęte przez agenta (krótko, z miejscem zapisu):

- brak

Ustalenia robocze (nie decyzje; decyzje idą do `design.md`):

- brak
