---
status: accepted
date: 2026-12-15
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komendy zmiana, plan, buduj, zamknij (klasa i default przy każdym pytaniu); masz akceptuj i haki H1, H2 (D3 akceptacji); dowód zgody w PR (D3 zgody na K3, ADR 0011)
---

# ADR 0009: Klasy decyzji D1-D3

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
| D1 | decyzja odwracalna tanio (commit, poprawka, wybór w granicach zaakceptowanego planu) | agent sam; melduje w raporcie, `stan.md` albo opisie PR | nie dotyczy |
| D2 | decyzja, którą człowiek powinien zobaczyć, ale której default jest bezpieczny | człowiek; agent zapisuje przy pytaniu default i termin | po terminie obowiązuje default zapisany przy pytaniu; agent zapisuje, że go użył |
| D3 | decyzja nieodwracalna albo bramka człowieka (akceptacja specyfikacji, planu K3, zgoda na K3 bez delegacji, sprzeczność bez zapisanej decyzji) | wyłącznie człowiek, jawną odpowiedzią | dalej czeka; nigdy domyślna zgoda |

- Pytanie do człowieka ma format `[D2, default: <co zrobię>, termin: <data albo zdarzenie>] <pytanie>` albo
  `[D3] <pytanie>`. Termin D2 to data albo zdarzenie w procesie (np. „akceptacja specyfikacji”: kto akceptuje
  propozycję z zapisanym defaultem, akceptuje default).
- Otwarte pytania zmiany są w `stan.md` (tabela „Pytania do człowieka”) albo w `proposal.md` („Pytania otwarte”);
  komenda, która zaczyna pracę, sprawdza terminy D2 i zapisuje użyte defaulty.
- Wątpliwość co do klasy = wyższa klasa.
- Delegacja w `.masz/config.toml` (np. `[klasy] agent_scala_k3`, ADR 0007) zamienia wskazaną decyzję D3 w D1;
  bez wpisu w gałęzi docelowej delegacji nie ma.

Decyzje w komendach pluginu:

| Komenda | Decyzja | Klasa | Default (D2) |
| --- | --- | --- | --- |
| `zmiana` | pytanie wywiadu bez odpowiedzi w briefie | D2 | rekomendowana odpowiedź; termin: akceptacja specyfikacji |
| `zmiana` | potwierdzenie podsumowania w 6 liniach | D2 | idź dalej; termin: akceptacja specyfikacji |
| `zmiana` | klasa ryzyka K1-K3 z wyzwalaczy | D1 | - |
| `zmiana` | identyfikator zmiany, prefiks nowej zdolności | D1 | - |
| `zmiana` | wyłączenie lintu delt w `standard.toml` (osobny PR bramek, K3) | D3 | - (chyba że `agent_scala_k3` zawiera `bramki`: D1) |
| `zmiana` | akceptacja specyfikacji | D3 | - |
| `plan` | decyzje w `design.md` w granicach zaakceptowanej specyfikacji | D1 | - |
| `plan` | plan dokłada wyzwalacz wyższej klasy (wycofanie akceptacji specyfikacji) | D3 | - |
| `plan` | akceptacja planu zmiany K2 | D2 | buduję; termin: data i godzina w pytaniu (domyślnie 12 h po pytaniu) |
| `plan` | akceptacja planu zmiany K3 | D3 | - |
| `buduj` | poprawka po czerwonym teście, `masz check` albo `NIEZGODNE` | D1 | - |
| `buduj` | poprawka P1/P2 z przeglądu jakości | D1 | - |
| `buduj` | znalezisko P3 (poprawić albo zostawić) | D1 | - |
| `buduj` | potrzebny plik albo decyzja spoza planu, błędna specyfikacja lub plan (wycofanie akceptacji) | D3 | - |
| `buduj` | P1 w commicie etapu specyfikacji lub planu: osobny PR poprawki | D1 (otwarcie PR); scalenie wg klasy poprawki | - |
| `zamknij` | treść nowych ADR i uzupełnień `docs/` | D1 | - |
| `zamknij` | czerwony test spoza listy znanych błędów lokalnych w README repo | D3 | - |
| `zamknij` | sprzeczność `proposal.md` i `design.md` bez decyzji człowieka z datą w `design.md` | D3 | - |
| `zamknij` | scalenie PR K1/K2 po zielonym CI na ostatnim commicie | D1 | - |
| `zamknij` | scalenie PR K3 z delegacji `agent_scala_k3` | D1 | - |
| `zamknij` | zgoda na K3 bez delegacji, także PR zmieniający `agent_scala_k3` ([ADR 0011](0011-zgoda-i-scalanie.md)) | D3 | - |
| `zamknij` | scalenie PR K3 po zapisaniu dowodu zgody w PR i zielonym CI | D1 | - |
| `zamknij` | propozycje z retrospektywy (zmiana reguł lub komend) | D3 | status zostaje `proponowane` |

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
