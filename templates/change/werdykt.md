# Werdykt recenzentki: etap zmiany id-zmiany

Plik `werdykt-spec.md` albo `werdykt-plan.md` w katalogu zmiany (ADR 0014 maszynowni). Pisze go orkiestratorka poza
sesją etapu z ustrukturyzowanej odpowiedzi recenzentki innego dostawcy (sesja recenzentki tylko czyta); sumy liczy
orkiestratorka tak samo jak `masz akceptuj` (końce linii ujednolicone, w `tasks.md` odhaczone pola jak puste).
`masz akceptuj <id> --etap <etap> --dowod werdykt-<etap>.md` przyjmuje etap tylko przy decyzji `PRZYJMUJĘ` i sumach
zgodnych z bieżącymi plikami. Linie pól i tabelę sum zostaw w tym formacie: czyta je `masz`.

- dostawca: dostawca-modelu-recenzentki
- model: model-recenzentki
- data: RRRR-MM-DD
- autorka: dostawca/model-autorki
- decyzja: PRZYJMUJĘ albo ZASTRZEŻENIA

## Sumy

Etap `spec`: `proposal.md` i każda delta `specs/<zdolność>/spec.md`; etap `plan`: `design.md` (jeśli jest)
i `tasks.md`.

| Plik | sha256 |
| --- | --- |
| proposal.md | sha256-w-hex |

## Uwagi

Lista uwag recenzentki (waga P1-P3, plik, opis); przy `PRZYJMUJĘ` może być pusta („brak”).
