---
description: Wywiad o zmianie zachowania, potem proposal.md i delta specyfikacji OpenSpec z identyfikatorami; kończy prośbą o akceptację
argument-hint: <opis zmiany>
---

# Zmiana: wywiad, propozycja, delta

Zmiana do opisania: $ARGUMENTS

1. Przeczytaj `openspec/config.yaml`, `.masz/config.toml`, specyfikacje dotkniętych zdolności w `openspec/specs/` i ADR
   w `docs/adr/`. Uruchom `masz stan`, żeby zobaczyć otwarte zmiany i zajęte identyfikatory.
2. Wywiad: pytaj po jednym pytaniu, z rekomendowaną odpowiedzią, aż wiesz, co się zmienia i jak to sprawdzić.
   Zakończ podsumowaniem w 6 liniach: problem, kogo dotyczy, co się zmienia, poza zakresem, ryzyko, jak sprawdzimy.
   Poczekaj na potwierdzenie podsumowania.
3. Utwórz `openspec/changes/<id>/` (id: krótki slug po angielsku, np. `add-logout`):
   - `proposal.md`: Why, What Changes, Capabilities, Impact; do tego podsumowanie z kroku 2, klasa zmiany,
     poza zakresem (z powodem), pytania otwarte z polem „co blokuje”.
   - `specs/<zdolność>/spec.md`: wyłącznie delta (`## ADDED|MODIFIED|REMOVED Requirements`). Każde wymaganie ma pod
     nagłówkiem linię `**ID**: PREFIKS-NNN` (nowe: następny wolny numer; `MODIFIED` powtarza dotychczasowy ID i cały
     blok ze scenariuszami). Treść z `MUST`/`SHALL`, scenariusze `#### Scenario: PREFIKS-NNN.n Nazwa` z krokami
     `**GIVEN**`/`**WHEN**`/`**THEN**`. Przypadki brzegowe to osobne scenariusze.
4. Sprawdź: `masz check --base origin/master` (U1 musi być zielone) oraz `openspec validate <id> --strict`, jeśli
   OpenSpec CLI jest dostępne.
5. Zakończ prośbą o akceptację i podaj gotowe polecenie dla człowieka:
   `!masz akceptuj <id> --etap spec --kto <imię> --dowod "<link albo cytat zgody>"`.
   Nie uruchamiaj go sama: akceptuje człowiek (hak H1 odmówi).
