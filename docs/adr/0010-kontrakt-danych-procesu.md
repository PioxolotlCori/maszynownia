---
status: amended by ADR-0019
date: 2026-12-15
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: tests/test_contract.py (spójność proces.json z repo, schemat masz stan --json)
---

# ADR 0010: Kontrakt danych procesu dla konsumentów

Zmieniony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
`proces.json` przechodzi na `masz-proces/3`; `masz-stan/1` bez zmian. `/3` nie ma etapu `opisz`, roli
`inwentaryzatorka`, bramek H1-H3 (haki agenta) ani reguł L2 i U8 w bramce `masz check`; rola `recenzentka-innego-dostawcy` nazywa się
`recenzentka-innego-modelu`, a `weryfikatorka-zgodnosci` nie należy do żadnego etapu; pola i klucze bez zmian.

## Context and Problem Statement

Inne narzędzia (np. strona dokumentacji, która pokazuje proces i zmiany w toku) chcą wyświetlać proces maszynowni
i stan otwartych zmian w repo, które jej używają. Gdyby same parsowały README, ADR, `akceptacja.yaml` i `tasks.md`,
powielałyby logikę `masz` (etap, aktualność akceptacji, postęp) i rozjeżdżały się z nią po każdej zmianie. Jak
udostępnić te dane, żeby konsument tylko wyświetlał?

## Decision Drivers

- Konsument niczego nie liczy: etap, aktualność akceptacji, postęp i pokrycie liczy `masz`.
- Dane procesu nie dryfują od komend, agentek, ADR i kodu po cichu.
- Zmiana niekompatybilna jest widoczna dla konsumenta, zanim pokaże złe dane.
- Bez zależności runtime ([ADR 0003](0003-przenosnosc.md)).

## Considered Options

- Wersjonowany plik danych procesu w repo maszynowni i `masz stan --json` ze schematem.
- Konsument parsuje README, ADR i pliki zmian sam.
- Plik YAML zamiast JSON.

## Decision Outcome

Wybrana opcja: plik danych procesu i `masz stan --json`, decyzja właściciela z 2026-12-15 (odpowiedź 1b na pytania
zmiany zakładki procesu w atlasie).

- `docs/reference/proces.json` (schemat `masz-proces/3` od ADR 0019; `/2` od ADR 0014; `/1` miał klasy K1-K3
  i delegację K3):
  etapy (komenda, kto, co powstaje, co zamyka etap, akceptacja, ADR), role, akceptacje i pliki, które obejmują,
  etapy zmiany z etykietami, łańcuch dowodu, bramki, klasy zmian Z1-Z3, klasy decyzji D1 i D3, lista ADR z tytułem
  i statusem. JSON, bo stdlib nie czyta YAML.
  Leży w `docs/`, więc trafia do każdego klonu, który pobiera dokumentację.
- Plik jest pisany ręcznie (opisy nie wynikają z kodu), a `tests/test_contract.py` porównuje z repo wszystko, co da
  się wyliczyć: etapy z `commands/`, role z `agents/`, akceptacje i etapy zmiany z kodu, kody klas
  z tabel ADR 0014 i 0009, reguły z ADR 0002, listę ADR (numer, plik, tytuł, status)
  z `docs/adr/`. Nowa komenda, agentka, ADR albo reguła bez wpisu = czerwony test.
- `masz stan --json` (schemat `masz-stan/1`) zawsze wypisuje jeden dokument JSON: `schema`, `head` (commit repo
  albo `null`), `junit` (czy są wyniki testów), `errors` (repo lub konfiguracja nieczytelne, zły raport JUnit; kod
  wyjścia 1), `capabilities` (zdolność -> wymagania -> scenariusze -> testy z `result`) i `changes`: `id`, `title`
  (H1 `proposal.md`), `stage` (`draft`, `spec_accepted`, `plan_accepted`, `unreadable`), `stale`, `built` (wszystkie
  zadania odhaczone: zmiana czeka na `zamknij`; pole dodane 2026-12-17 bez zmiany numeru schematu), `acceptances`
  (`spec`/`plan`: `kto`, `kiedy`, `dowod`, `current`, `problems`), `acceptance_error`, `tasks` (`done`, `total`
  albo `null` bez `tasks.md`), `coverage` (`scenarios`, `with_test`, `passed` albo `null` bez JUnit), `scenarios`.
  Uszkodzony plik zmiany to dane (`unreadable` z `acceptance_error`), nie wyjątek.
- Wersjonowanie: `schema` to `<rodzaj>/<numer>`. Nowe pole nie zmienia numeru; usunięcie, zmiana nazwy albo
  znaczenia pola i zmiana zbioru wartości (`stage`, `result`) podnosi numer. Konsument ignoruje nieznane pola,
  a przy nieznanym rodzaju albo numerze pokazuje komunikat o nieobsługiwanej wersji zamiast danych.
- Kompatybilność: konsument przypina maszynownię do commita (jak CI repo), więc nowa wersja schematu dociera do niego
  dopiero po podbiciu pinu.

### Consequences

- Dobre, bo logika etapu jest w jednym miejscu, a konsument wyświetla ją bez kopiowania.
- Dobre, bo dryf pliku procesu od repo jest czerwonym testem w CI maszynowni.
- Złe, bo opisy w `proces.json` (kto, co powstaje) sprawdza tylko przegląd; test pilnuje tylko kluczy i list.
- Złe, bo konsument musi uruchomić `masz` na każdym repo z otwartymi zmianami (albo dostać gotowy wynik z CI).

### Confirmation

`tests/test_contract.py`: spójność `proces.json` z repo, `masz stan --json` na repo bez zmian, ze zmianą bez
akceptacji, z nieaktualną akceptacją, z uszkodzonym `akceptacja.yaml` i poza repo.

## Pros and Cons of the Options

### Konsument parsuje pliki sam

- Dobre, bo nic nie trzeba zmieniać w maszynowni.
- Złe, bo logika etapu i sum istnieje dwa razy i rozjeżdża się bez sygnału.

### YAML

- Dobre, bo wygodniejszy do pisania ręcznie.
- Złe, bo stdlib go nie czyta, a test spójności i konsumenci w Pythonie potrzebowaliby biblioteki.
