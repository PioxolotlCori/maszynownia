# Stan: id-zmiany

Pamięć zmiany między sesjami (ADR 0001 maszynowni). Tworzy ją komenda `zmiana`, a na końcu swojego kroku
aktualizuje każda komenda (`plan`, `buduj` po każdym zadaniu, `zamknij` przed archiwizacją). Akceptacje przepisuje
z `masz stan` następna komenda; `masz akceptuj` tego pliku nie zmienia. Plik nie jest objęty akceptacją, więc hak
H2 go przepuszcza.

Klasa ryzyka: K? (z `proposal.md`).

| Etap | Stan | Kiedy | Kto |
| --- | --- | --- | --- |
| Propozycja i delta (`zmiana`) | w toku | RRRR-MM-DD | agent |
| Akceptacja specyfikacji (`masz akceptuj --etap spec`) | brak | - | człowiek |
| Plan: `design.md`, `tasks.md` (`plan`) | nie zaczęty | - | - |
| Akceptacja planu (`masz akceptuj --etap plan`) | brak | - | człowiek |
| Budowa (`buduj`) | 0/N zadań | - | - |
| Zamknięcie: archiwum, ADR, PR (`zamknij`) | - | - | - |

Identyfikatory zajęte przez zmianę: PRE-001..PRE-00N (prefiks `PRE` nowy albo istniejący, zdolność `<zdolność>`).

Następny krok: jedno zdanie - co i kto robi teraz.

Ustalenia robocze (nie decyzje; decyzje idą do `design.md`):

- brak
