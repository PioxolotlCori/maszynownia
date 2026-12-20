# Werdykt recenzentki: etap zmiany id-zmiany

Plik `werdykt-spec.md` albo `werdykt-plan.md` w katalogu zmiany (ADR 0014 maszynowni). Pisze go orkiestratorka poza
sesją etapu z ustrukturyzowanej odpowiedzi recenzentki innego dostawcy (sesja recenzentki tylko czyta); sumy liczy
orkiestratorka tak samo jak `masz akceptuj` (końce linii ujednolicone, w `tasks.md` odhaczone pola jak puste).
`masz akceptuj <id> --etap <etap> --dowod werdykt-<etap>.md` przyjmuje etap tylko przy decyzji `PRZYJMUJĘ` i sumach
zgodnych z bieżącymi plikami. Linie pól i tabelę sum zostaw w tym formacie: `masz` czyta pola tylko przed pierwszą sekcją `##`, sumy tylko
z sekcji „Sumy” (sha256 w hex), a powtórzone pole albo wiersz sumy odrzuca. Plik w UTF-8.

- dostawca: dostawca-modelu-recenzentki
- model: model-recenzentki
- data: RRRR-MM-DD
- autorka: dostawca/model-autorki
- decyzja: PRZYJMUJĘ albo ZASTRZEŻENIA

Tylko przy recenzji zastępczej (ADR 0015: innego dostawcy nie było, recenzuje dostawca autorki innym modelem w świeżej
sesji; zmiana musi mieć linię `- <id>` w `.masz/zalegle-recenzje.md`) dopisz w nagłówku:

- niezaleznosc: zastepcza
- proba: RRRR-MM-DD narzędzie: błąd próby innego dostawcy

Przy zmianie Z3 (ADR 0017 maszynowni) werdykt zawiera też recenzję bezpieczeństwa: w nagłówku pole niżej, a pod
sumami sekcja „Bezpieczeństwo” z co najmniej jednym punktem listy z treścią (co sprawdzono; czy obejmuje każdy
wyzwalacz Z3, ocenia recenzja). Recenzja zastępcza nie przyjmuje Z3. Bez nich `masz akceptuj`
odmawia; pole z inną wartością niż `PRZYJMUJĘ` odrzuca werdykt każdej klasy.

- bezpieczenstwo: PRZYJMUJĘ albo ZASTRZEŻENIA

## Sumy

Etap `spec`: `proposal.md` i każda delta `specs/<zdolność>/spec.md`; etap `plan`: `design.md` (jeśli jest)
i `tasks.md`.

| Plik | sha256 |
| --- | --- |
| proposal.md | sha256-w-hex |

## Bezpieczeństwo

Tylko przy Z3: co najmniej jeden punkt listy z treścią, najlepiej po jednym na wyzwalacz, np. `- uprawnienia: rola sprawdzana w API, nie da się obejść`.

## Uwagi

Lista uwag recenzentki (waga P1-P3, plik, opis); przy `PRZYJMUJĘ` może być pusta („brak”).
