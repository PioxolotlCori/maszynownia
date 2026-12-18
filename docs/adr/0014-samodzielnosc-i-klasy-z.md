---
status: accepted
date: 2026-12-18
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komendy zmiana, plan, buduj, zamknij, opisz; masz akceptuj (dowód); masz check L0 (brak [klasy]), U5 (dostawca werdyktu, ADR 0014 N4); recenzja innego dostawcy
---

# ADR 0014: Samodzielność i klasy Z1-Z3

Zastępuje [ADR 0007](0007-klasy-ryzyka.md) (klasy K1-K3 i delegacja `agent_scala_k3`). Zmienia
[ADR 0006](0006-akceptacja.md) (kto przyjmuje specyfikację i plan), [ADR 0009](0009-klasy-decyzji.md) (znika D2)
i [ADR 0011](0011-zgoda-i-scalanie.md) (zgoda właściciela tylko przy Z3, bez delegacji).

Decyzja właściciela repo w rozmowie 2026-12-18 (sesja planowania projektu, który przejmuje maszynownię, propozycja
„maszynownia w nowym projekcie”): Z1/Z2 przyjmuje recenzentka innego dostawcy, właściciel tylko Z3, odpowiedź: „ok, mniej pracy = lepiej”.
Wcześniej, w tej samej rozmowie: agent sam pisze kod i specyfikacje i sam scala; słowo właściciela potrzebne tylko
przy sekretach, migracjach danych, produkcji klienta, uprawnieniach i osłabianiu kontroli sprawdzających agenta.

## Context and Problem Statement

Do 18.12 właściciel akceptował każdą specyfikację (D3), plan K3 też, a plan K2 przechodził po terminie D2. Nazwa
K1-K3 zderza się z nazwami kroków roadmapy w projekcie, który przejmuje maszynownię (K0, K1, K2...). Właściciel ma odpowiadać tylko
tam, gdzie pomyłki nie da się tanio cofnąć albo agent mógłby poluzować kontrolę nad sobą. Jak podzielić zmiany, żeby
agent robił resztę sam, a akceptacja specyfikacji nie stała się podpisem autorki pod własną pracą?

## Decision Drivers

- Właściciel odpowiada tylko przy sekretach, migracjach danych, produkcji klienta, uprawnieniach i osłabianiu
  kontroli sprawdzających agenta (jego lista z decyzji 2026-12-18).
- Autorka nie przyjmuje własnej specyfikacji: przyjmuje ktoś z innymi ślepymi plamami.
- Klasa wynika z listy wyzwalaczy, którą da się sprawdzić w diffie i w propozycji (jak w ADR 0007).
- Bez terminów i domyślnych zgód: agent nie czeka, a cisza nigdy nie przepuszcza Z3.

## Considered Options

- Trzy klasy Z1-Z3; specyfikację i plan Z1/Z2 przyjmuje recenzentka innego dostawcy, Z3 właściciel.
- Zostawić K1-K3 i rozszerzać delegację `agent_scala_k3`.
- Specyfikację przyjmuje druga sesja tego samego dostawcy (osobny kontekst, ten sam model).

## Decision Outcome

Wybrana opcja: klasy Z1-Z3 z recenzentką innego dostawcy, bo zdejmuje właściciela ze wszystkiego poza jego listą,
a akceptacja zostaje oddzielona od autorki mocniej niż osobną sesją.

### Klasy

Klasę wyznacza najwyższy spełniony wyzwalacz; w razie wątpliwości wyższa.

| Klasa | Wyzwalacze (wystarczy jeden) |
| --- | --- |
| Z1 | brak zmiany zachowania: dokumentacja, testy, refaktor przy niezmienionych testach, narzędzia deweloperskie, **zaostrzenie** kontroli (nowa reguła, lint z `warn` na `deny`, spłata długu); brak wyzwalaczy Z2 i Z3 |
| Z2 | zmiana zachowania (delta w `openspec/changes/<id>/specs/`); nowa lub podbita zależność (także przypięte sha narzędzi bramek, gdy nowa wersja niczego nie luzuje); nowe połączenie sieciowe, port, endpoint, zmiana ekspozycji; nowe dane osobowe; migracja schematu bez zmiany istniejących danych; zmiana CI albo wdrożenia poza produkcją klienta, która niczego nie luzuje |
| Z3 | **sekrety** (nowy, zmiana zakresu albo miejsca); **migracja danych** (zmiana albo usunięcie istniejących danych, bez drogi wstecz); **produkcja klienta i jej zapas**; **uprawnienia** (strażnik, konta, tokeny, role w platformie git i w CI, uprawnienia procesu i kontenera); **osłabienie kontroli** sprawdzających agenta (bramki CI, lint, polityka zależności, reguły standardu, `.masz/config.toml`, haki, wzrost długu, odstępstwo, które zdejmuje istniejącą kontrolę) |

- Delta stanu zastanego (`**Typ**: stan zastany`, tylko `ADDED`, bez kodu, [ADR 0013](0013-opis-stanu-zastanego.md))
  to Z1 z obowiązkowym przyjęciem specyfikacji (U8).
- Zmiana pliku bramki (potok CI, konfiguracja lintów i polityki zależności, `.masz/**`, `standard.toml`, pliki
  długu, haki) jest Z1, gdy tylko zaostrza, Z2, gdy zmienia kształt bez luzowania, Z3, gdy
  cokolwiek luzuje. Ocenę „zaostrza, zmienia czy luzuje” podaje autorka w propozycji albo w opisie PR i sprawdza
  recenzentka; wątpliwość = Z3.
- Klasa jest częścią przyjętej propozycji. Plan albo budowa, które dokładają wyzwalacz wyższej klasy, zatrzymują
  zmianę: przyjęcie specyfikacji jest wycofywane, klasa poprawiana i przyjmowana od nowa.

### Co klasa zmienia w procesie

| Klasa | Specyfikację i plan przyjmuje | Przegląd | Scala |
| --- | --- | --- | --- |
| Z1 | nikt (bez komendy `zmiana`; zwykły PR; U5 nie wymaga przyjęcia, gdy diff nie dotyka katalogu zmiany) | zielone CI, recenzja całego diffu przez innego dostawcę bez P1 i P2 | agentka |
| Z2 | recenzentka innego dostawcy, osobno specyfikację i plan, każde w osobnej sesji, która nie jest autorką | weryfikatorka zgodności po każdym zadaniu, recenzentka jakości na całym diffie; przy sieci i danych osobowych także recenzja bezpieczeństwa | agentka po zielonym CI, werdykcie `ZGODNE` i bez P1 i P2 |
| Z3 | właściciel, odpowiedzią `[D3]` w kanale rozmowy (dowód: ID wiadomości, cytat, data, jak w ADR 0006) | jak Z2 oraz recenzja bezpieczeństwa: recenzentka przechodzi wyzwalacze Z3 z tabeli | agentka po zielonym CI i jawnym „tak” właściciela do tego PR, z dowodem w PR ([ADR 0011](0011-zgoda-i-scalanie.md)); migracja danych dopiero po próbie na sucho |

- Z3 bez zmiany zachowania (np. tylko poluzowanie bramki albo nowy token): mały PR od gałęzi docelowej bez komend
  `zmiana`/`plan`/`buduj`, recenzja bezpieczeństwa diffu, pytanie `[D3]` o zgodę i scalenie jak wyżej. Nigdy jako
  commit na gałęzi zmiany Z2.
- Opis PR podaje klasę, spełnione wyzwalacze i podstawę scalenia (werdykty recenzentki albo komentarz ze zgodą).

### Recenzentka innego dostawcy

- Innego dostawcy niż autorka zmiany: inne dane treningowe, inne ślepe plamy. Autorkę (dostawca i model) zapisuje
  `stan.md` zmiany; dla PR bez katalogu zmiany opis PR.
- Uruchamia ją orkiestratorka narzędziem innego dostawcy w trybie wsadowym, tylko do odczytu, z werdyktem
  w ustalonym formacie (JSON). Model jest zawsze podany wprost, nie domyślny: jedno narzędzie bywa bramą do modeli
  kilku dostawców, a liczy się dostawca modelu, nie narzędzia.
- Werdykt leży w katalogu zmiany: `werdykt-spec.md` (propozycja i delty) i `werdykt-plan.md` (`design.md`
  i `tasks.md`). Pola: dostawca, model, data, autorka zmiany, sumy sha256 ocenianych plików, decyzja `PRZYJMUJĘ`
  albo `ZASTRZEŻENIA` z listą. Przy zastrzeżeniach autorka poprawia pliki i prosi o nowy werdykt (nowa sesja).
- Akceptację z werdyktem zapisuje orkiestratorka poza sesją etapu: `masz akceptuj <id> --etap spec|plan --kto
  <dostawca/model> --dowod werdykt-<etap>.md`. Sesja etapu nie akceptuje nigdy, haki H1 i H2 bez zmian.
- Specyfikację i plan przyjmuje recenzentka osobno, w tej samej kolejności co dotąd (plan powstaje na przyjętej
  specyfikacji, `masz akceptuj --etap plan` wymaga przyjętej i niezmienionej specyfikacji).
- Mechanicznie (N4, osobny krok): `masz akceptuj` przyjmuje dowód `werdykt-<etap>.md` tylko z decyzją
  `PRZYJMUJĘ` i sumami zgodnymi z plikami, a U5 odrzuca przy Z1/Z2 werdykt modelu tego samego dostawcy co autorka
  i przy Z3 dowód inny niż wiadomość właściciela. Do tego kroku pilnują tego komendy i przegląd.

### Klasy decyzji

- D1 i D3 zostają ([ADR 0009](0009-klasy-decyzji.md)); **D2 znika**. Pytanie bez odpowiedzi, które dotąd było D2
  z defaultem, agent rozstrzyga sam (D1): zapisuje założenie i powód w `proposal.md` („Założenia”) albo w
  `design.md`, a recenzentka widzi je przy przyjęciu. D3 to wyłącznie wyzwalacze Z3, sprzeczność bez zapisanej
  decyzji i zmiana reguł procesu z retrospektywy.
- Delegacja `[klasy] agent_scala_k3` znika: poza Z3 agent i tak scala sam, a Z3 z definicji nie jest do
  delegowania. `masz check` L0 odrzuca tabelę `[klasy]` w `.masz/config.toml` z komunikatem o tym ADR.
- Przejście: zmiany otwarte przed tym ADR z klasą K1/K2/K3 dostają klasę Z według tabeli wyżej przy następnym etapie;
  akceptacje zapisane przez właściciela zostają ważne.

### Consequences

- Dobre, bo właściciel odpowiada tylko przy swojej liście (Z3), a agent nie czeka na terminy D2.
- Dobre, bo specyfikację przyjmuje model innego dostawcy w osobnej sesji, z werdyktem i sumami w repo.
- Dobre, bo każde poluzowanie kontroli jest Z3, a zaostrzenie Z1: agent może sam dokręcać reguły, nigdy luzować.
- Złe, bo właściciel widzi specyfikacje Z1/Z2 dopiero w podsumowaniu dnia albo w repo, nie przed budową. Ochroną są
  inny dostawca jako przyjmujący, sumy plików (U5), haki H1 i H2 oraz specyfikacja w repo.
- Złe, bo „luzuje czy zaostrza” ocenia recenzja, nie reguła: mechanicznie da się wykryć tylko dotknięcie pliku
  bramki (N8, N9 częściowo).
- Złe, bo do kroku N4 dostawcę werdyktu sprawdza przegląd, nie `masz check`; zmyślony werdykt przejdzie CI tak samo
  jak dziś zmyślona akceptacja (ADR 0006).

### Confirmation

Komendy `zmiana` (klasa Z w `proposal.md`, sekcja „Założenia”), `plan` (zatrzymanie przy wyższej klasie, werdykt
planu), `buduj` (recenzja bezpieczeństwa przy Z2 z siecią lub danymi i przy Z3), `zamknij` (scalenie wg klasy,
zgoda przy Z3); `docs/reference/proces.json` (`risk_classes` = tabela klas tego ADR, test w `tests/test_contract.py`);
test L0 odrzucający `[klasy]` w `tests/test_check.py`; N4 i testy negatywne N1-N10 w osobnym kroku.

## Pros and Cons of the Options

### Zostawić K1-K3 i rozszerzać delegację

- Dobre, bo bez zmiany komend i danych procesu.
- Złe, bo specyfikację dalej akceptuje właściciel, czego decyzja K0 wprost nie chce, a nazwa K1-K3 myli się
  z krokami roadmapy.

### Druga sesja tego samego dostawcy

- Dobre, bo prostsze: bez drugiego narzędzia i konta.
- Złe, bo ten sam model ma te same ślepe plamy co autorka; osobny kontekst nie zmienia sposobu myślenia.
