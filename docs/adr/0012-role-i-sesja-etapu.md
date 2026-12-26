---
status: amended by ADR-0019
date: 2026-12-17
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komenda zmiana (tura analityczki); masz tura (rola analityczka, ADR 0008); masz akceptuj (MASZ_SESJA_ETAPU, ADR 0006); przegląd
---

# ADR 0012: Role agentek, analityczka i sesja etapu

Zmieniony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
sesja etapu i tura analityczki znikają; role zostają.

## Context and Problem Statement

Komendy `zmiana`, `plan` i `zamknij` prowadziła główna sesja sama; agentki były tylko w `buduj`. Propozycję
i deltę pisała więc ta sama sesja, która rozmawiała z człowiekiem, w kontekście pełnym wywiadu. Etapy uruchamia
orkiestratorka (agent, który rozmawia z właścicielem) jako osobne sesje, ale bez ustalenia, jak ładuje się plugin
i jak `masz` rozpoznaje sesję etapu. Docelowa architektura agentów właściciela przewiduje role PM, analityk,
programista i pisarz; nie było zapisane, jak mają się do ról maszynowni. Właściciel repo zdecydował
(kanał rozmowy, 2026-12-17, wiadomość 1582896817035550832, odpowiedzi „5a” i „6b”): etapy z pluginem z kopii
przypiętej do sha z CI repo; agentka analityczka w `zmiana`; mapowanie ról zapisać jako propozycję do przeglądu,
bez kolejnych agentek.

## Decision Drivers

- Propozycja i delta powstają w świeżym kontekście, z briefu i odpowiedzi, a nie z całej rozmowy.
- Z człowiekiem rozmawia tylko główna sesja albo orkiestratorka; podagent nie rozmawia z człowiekiem.
- Sesja etapu ma te same komendy, agentki i haki, które sprawdza CI repo (ten sam sha).
- Mało ról: nowa agentka tylko tam, gdzie świeży kontekst albo osobne uprawnienia coś dają.

## Considered Options

- Analityczka w `zmiana` w turze, plugin z kopii przypiętej, mapowanie ról jako propozycja.
- Bez analityczki (`zmiana` prowadzi główna sesja sama, stan sprzed tej decyzji).
- Pełny zestaw ról docelowej architektury jako agentki maszynowni (PM, analityk, programista, pisarz).

## Decision Outcome

Wybrana opcja: analityczka w `zmiana`, plugin z kopii przypiętej, mapowanie ról jako propozycja.

- `agents/analityczka.md`: z briefu albo odpowiedzi z wywiadu pisze `proposal.md` i delty; pytania bez odpowiedzi
  zwraca w raporcie. Główna sesja prowadzi wywiad, zadaje jej pytania człowiekowi i pisze `stan.md`.
- Analityczka pracuje w turze (`masz tura start --rola analityczka --zakres 'openspec/changes/<id>/**'`). Jej tura
  może zmieniać `proposal.md` i delty (jeszcze niezaakceptowane), ale nigdy `akceptacja.yaml` ani archiwum. Po
  akceptacji zaakceptowane pliki chronią hak H2 i U5, jak u każdej roli.
- Sesja etapu: uruchamiacz etapu (orkiestratorka albo człowiek) ładuje plugin z kopii repo maszynowni przypiętej do
  sha z CI repo docelowego, w Claude Code `claude -p --plugin-dir <kopia>`, i ustawia `MASZ_SESJA_ETAPU=<etap>`.
  Wtedy działają komendy `/maszynownia:*`, agentki, haki H1-H3 i `masz` z `bin/` pluginu (sprawdzone w trybie
  `-p` z `bypassPermissions`). `${CLAUDE_PLUGIN_ROOT}` jest podstawiany w treści komend, ale nie jest zmienną
  środowiskową powłoki agenta. Gdy plugin nie może się załadować, tryb zastępczy to `--add-dir <kopia>`: bez haków
  i agentek pluginu, pilnują tylko `masz tura`, `masz akceptuj` i CI.

### Mapowanie ról (propozycja do przeglądu, nie decyzja)

| Rola docelowej architektury | Odpowiednik w maszynowni | Uwagi |
| --- | --- | --- |
| mózg (orkiestracja, rozmowa z właścicielem) | orkiestratorka | klasa zmiany, recenzentka innego dostawcy, pytania D3, zapis akceptacji z dowodem, scalenie (ADR 0006, 0011, 0014) |
| PM | uruchamiacz etapu + główna sesja etapu | uruchamiacz startuje sesję z pluginem i `MASZ_SESJA_ETAPU`, wznawia od punktu kontrolnego; główna sesja prowadzi komendę i tury |
| analityk | `analityczka` | `zmiana`: propozycja i delta |
| programista | `wykonawczyni` | `buduj`: jedno zadanie w turze |
| (kontrola jakości, brak osobnej roli) | `weryfikatorka-zgodnosci`, `recenzentka-jakosci` | `buduj`: werdykt po zadaniu, przegląd całego diffu, zawsze klasa wobec diffu, przy Z3, Z2 z siecią lub danymi osobowymi i zmianach CI, wdrożenia albo bramek bezpieczeństwo |
| pisarz | brak agentki | ADR i `docs/` pisze główna sesja w `zamknij`; osobna agentka dopiero, gdy pokaże się realna potrzeba |

Pytania do przeglądu: czy PM to proces uruchamiający (bez modelu) czy sesja z modelem; czy pisarz ma przejąć
`docs/` przy `zamknij`; czy weryfikatorka i recenzentka mają być jedną rolą „recenzent” w architekturze docelowej.

### Consequences

- Dobre, bo delta powstaje w świeżym kontekście, a jej pliki zmienia tylko tura z jawnym zakresem.
- Dobre, bo sesja etapu ma haki i agentki z tego samego sha, które sprawdza CI.
- Złe, bo `zmiana` ma jedną turę więcej (koszt i czas), a pytania analityczki idą do człowieka przez główną sesję.
- Złe, bo `MASZ_SESJA_ETAPU` i haki pilnują sesji etapu, nie procesu, który ją uruchamia.

### Confirmation

Test `tests/test_turn.py` (tura analityczki zapisuje propozycję, nie zapisuje `akceptacja.yaml`), test
`tests/test_contract.py` (rola i plik agentki w `docs/reference/proces.json`), testy `MASZ_SESJA_ETAPU`
w `tests/test_acceptance.py`; pierwsza zmiana po tej decyzji sprawdza, czy propozycja analityczki wymaga mniej
poprawek niż propozycja głównej sesji.

## Pros and Cons of the Options

### Bez analityczki

- Dobre, bo jedna sesja mniej i brak przekazywania pytań.
- Złe, bo delta powstaje w kontekście pełnym rozmowy, a jej pliki nie przechodzą przez turę.

### Pełny zestaw ról jako agentki

- Dobre, bo jeden do jednego z architekturą docelową.
- Złe, bo PM i pisarz nie mają dziś pracy, której nie robi główna sesja; każda agentka to tura, koszt i opis.
