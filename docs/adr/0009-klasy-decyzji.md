---
status: amended by ADR-0014, ADR-0017
date: 2026-12-15
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komendy zmiana, plan, buduj, zamknij (klasa przy każdym pytaniu, założenia D1 w proposal.md lub design.md); masz akceptuj i haki H1, H2; dowód zgody w PR (D3 zgody przy produkcji klienta, ADR 0011 i 0017)
---

# ADR 0009: Klasy decyzji D1-D3

Zmieniony przez [ADR 0017](0017-z3-przyjmuje-agentka.md) (2026-12-20): wyzwalacz Z3 sam nie jest już pytaniem D3.
Specyfikację, plan i scalenie Z3 przyjmuje agentka na werdykcie z recenzją bezpieczeństwa innego dostawcy (D1). D3
zostaje przy produkcji klienta i przy kroku, którego agentka nie może zrobić (wartość sekretu, konto właściciela,
polecenie administratora); wtedy pytanie dotyczy tylko tego kroku. Tabele niżej są już w wersji po ADR 0017.

Zmieniony przez [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (2026-12-18): **D2 znika**. Pytanie, które było D2
z defaultem, agent rozstrzyga sam (D1) i zapisuje założenie z powodem w `proposal.md` („Założenia”) albo
w `design.md`; recenzentka innego dostawcy widzi je przy przyjęciu specyfikacji lub planu. D3 to wyzwalacze Z3,
sprzeczność bez zapisanej decyzji, czerwony test spoza listy znanych błędów lokalnych w README repo i zmiana reguł
procesu. Delegacji `agent_scala_k3` nie ma. Tabele niżej są już
w wersji po ADR 0014; akapity o D2 i K1-K3 opisują historię decyzji.

Poprawiony 2026-12-17 decyzją właściciela repo (kanał rozmowy, wiadomość 1582896817035550832, odpowiedź „2a”):
akceptacja planu zmiany K2 to D2 z defaultem „buduję po terminie”; przy K3 zostaje D3. Akceptację zapisuje
orkiestratorka poza sesją etapu ([ADR 0006](0006-akceptacja.md)); scalenie PR nie jest odpowiedzią na pytanie.

## Context and Problem Statement

Klasy K1-K3 ([ADR 0007](0007-klasy-ryzyka.md)) mówią, jak ryzykowna jest zmiana. Nie mówią, co agent robi, gdy
w trakcie pracy staje przed decyzją: czy rozstrzyga sam, czy pyta, i co się dzieje, gdy człowiek nie odpowiada.
Agent albo pytał o drobiazgi i stał, albo milczenie traktował jak zgodę. Jakie są klasy decyzji i co znaczy brak
odpowiedzi w każdej z nich?

## Decision Drivers

- Agent nie czeka na człowieka tam, gdzie pomyłkę da się tanio cofnąć.
- Brak odpowiedzi nigdy nie jest zgodą tam, gdzie pomyłki nie da się cofnąć albo człowiek jest bramką.
- Klasa i default są znane w chwili pytania, a nie dobierane po fakcie.
- Osobna oś od K1-K3: ta sama zmiana K2 ma decyzje różnych klas.

## Considered Options

- Trzy klasy decyzji z regułą dla braku odpowiedzi.
- Każda decyzja przez człowieka.
- Klasa decyzji wyprowadzana z klasy zmiany (K1 - agent sam, K3 - człowiek).

## Decision Outcome

Wybrana opcja: trzy klasy decyzji, bo rozstrzygają jedyną sporną rzecz - co znaczy cisza.

| Klasa | Kiedy | Kto decyduje | Brak odpowiedzi |
| --- | --- | --- | --- |
| D1 | decyzja odwracalna tanio (commit, poprawka, wybór w granicach przyjętego planu, pytanie bez odpowiedzi rozstrzygnięte założeniem zapisanym w `proposal.md` albo `design.md`) | agent sam; melduje w raporcie, `stan.md` albo opisie PR | nie dotyczy |
| D3 | decyzja nieodwracalna albo bramka człowieka (produkcja klienta: przyjęcie specyfikacji i planu, zgoda na scalenie PR; krok, którego agentka nie może zrobić: wartość sekretu, konto właściciela, polecenie administratora; sprzeczność bez zapisanej decyzji; czerwony test spoza listy znanych błędów lokalnych w README repo; zmiana reguł procesu) | wyłącznie człowiek, jawną odpowiedzią | dalej czeka; nigdy domyślna zgoda |

- Pytanie do człowieka ma format `[D3] <pytanie>`. Pytań z defaultem i terminem nie ma: agent zapisuje założenie
  (D1) i idzie dalej, a recenzentka (przy produkcji klienta człowiek) widzi je przy przyjęciu.
- Otwarte pytania D3 zmiany są w `stan.md` (tabela „Pytania do człowieka”) i w `proposal.md` (tabela „Pytania
  otwarte”); założenia D1 w `proposal.md` („Założenia”) albo w `design.md`.
- Wątpliwość co do klasy = wyższa klasa.

Decyzje w komendach pluginu:

| Komenda | Decyzja | Klasa |
| --- | --- | --- |
| `zmiana` | pytanie wywiadu bez odpowiedzi w briefie (rekomendacja jako założenie w `proposal.md`) | D1 |
| `zmiana` | potwierdzenie podsumowania w 6 liniach | D1 |
| `zmiana` | klasa Z1-Z3 z wyzwalaczy ([ADR 0014](0014-samodzielnosc-i-klasy-z.md)) | D1 |
| `zmiana` | identyfikator zmiany, prefiks nowej zdolności | D1 |
| `zmiana` | wyłączenie lintu delt w `standard.toml` (osobny PR bramek: luzuje kontrolę, Z3 z powodem, ryzykiem i wyzwalaczem powrotu, ADR 0017) | D1 |
| `zmiana` | przyjęcie specyfikacji Z3 (werdykt innego dostawcy z recenzją bezpieczeństwa, ADR 0017) | D1 |
| `zmiana` | przyjęcie specyfikacji zmiany z produkcją klienta | D3 |
| `plan` | decyzje w `design.md` w granicach przyjętej specyfikacji | D1 |
| `plan` | plan dokłada wyzwalacz wyższej klasy (wycofanie przyjęcia specyfikacji) | D3 przy produkcji klienta, inaczej D1 z nowym werdyktem |
| `plan` | przyjęcie planu Z3 (werdykt innego dostawcy z recenzją bezpieczeństwa, ADR 0017) | D1 |
| `plan` | przyjęcie planu zmiany z produkcją klienta | D3 |
| `buduj` | poprawka po czerwonym teście, `masz check` albo `NIEZGODNE` | D1 |
| `buduj` | poprawka P1/P2 z przeglądu jakości | D1 |
| `buduj` | znalezisko P3 (poprawić albo zostawić) | D1 |
| `buduj` | potrzebny plik albo decyzja spoza planu, błędna specyfikacja lub plan (wycofanie przyjęcia) | D3 przy produkcji klienta, inaczej D1 z nowym werdyktem |
| `buduj` | P1 w commicie etapu specyfikacji lub planu: osobny PR poprawki | D1 (otwarcie PR); scalenie wg klasy poprawki |
| `zamknij` | treść nowych ADR i uzupełnień `docs/` | D1 |
| `zamknij` | czerwony test spoza listy znanych błędów lokalnych w README repo | D3 |
| `zamknij` | sprzeczność `proposal.md` i `design.md` bez decyzji z datą w `design.md` | D3 |
| `zamknij` | scalenie PR Z1/Z2 po zielonym CI na ostatnim commicie | D1 |
| `zamknij` | scalenie PR Z3 po zielonym CI i recenzji bezpieczeństwa innego dostawcy bez P1 i P2 ([ADR 0017](0017-z3-przyjmuje-agentka.md)) | D1 |
| `zamknij` | zgoda na scalenie PR z produkcją klienta ([ADR 0011](0011-zgoda-i-scalanie.md)) | D3 |
| `zamknij` | scalenie PR z produkcją klienta po zapisaniu dowodu zgody w PR i zielonym CI | D1 |
| każda | krok, którego agentka nie może zrobić (wartość sekretu, konto właściciela, polecenie administratora): prośba tylko o ten krok | D3 |
| `zamknij` | propozycje z retrospektywy (zmiana reguł lub komend; status zostaje `proponowane`) | D3 |

### Consequences

- Dobre, bo agent nie stoi na drobiazgach (D1), a cisza przy bramkach człowieka nie przepuszcza niczego (D3).
- Dobre, bo default D2 jest zapisany przed odpowiedzią, więc człowiek widzi, na co się godzi milczeniem.
- Złe, bo `masz check` nie sprawdza klas pytań; pilnują ich komendy i przegląd. Akceptacje zapisuje `masz akceptuj`
  z dowodem poza sesją etapu, a haki H1 i H2 nie pozwalają sesji etapu ich zapisać ani obejść
  ([ADR 0006](0006-akceptacja.md)), D3 zgody na K3 - dowód zgody w PR
  ([ADR 0011](0011-zgoda-i-scalanie.md)) i przegląd.
- Złe, bo termin D2 jako zdarzenie (akceptacja) działa tylko, gdy człowiek czyta propozycję przed akceptacją.

### Confirmation

Komendy `zmiana`, `plan`, `buduj` i `zamknij` podają klasę przy każdym pytaniu i default przy D2; pierwsza zmiana
po E2a sprawdza, czy tabela wyżej obejmuje wszystkie pytania, które padły.

## Pros and Cons of the Options

### Każda decyzja przez człowieka

- Dobre, bo pełna kontrola.
- Złe, bo agent stoi na każdej poprawce, a człowiek zaczyna zatwierdzać bez czytania.

### Klasa decyzji z klasy zmiany

- Dobre, bo jedna oś zamiast dwóch.
- Złe, bo akceptacja specyfikacji K1-K2 też musi być jawna, a poprawka testu w zmianie K3 nie potrzebuje człowieka.
