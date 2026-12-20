---
status: amended by ADR-0014, ADR-0017
date: 2026-12-16
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komenda zamknij (krok scalenia, dowód zgody w PR przy produkcji klienta); masz check L0 (odrzuca tabelę [klasy], ADR 0014); przegląd
---

# ADR 0011: Zgoda człowieka oddzielona od scalenia

Zmieniony przez [ADR 0017](0017-z3-przyjmuje-agentka.md) (2026-12-20): zgoda właściciela (pytanie `[D3]` i dowód
w PR niżej) dotyczy już tylko PR-ów z wyzwalaczem „produkcja klienta i jej zapas”. Pozostałe PR-y Z3 agentka scala po
zielonym CI i recenzji bezpieczeństwa innego dostawcy bez P1 i P2, z polem `Z3: co i dlaczego` w opisie PR.

Zmieniony przez [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (2026-12-18): zgoda właściciela (D3) dotyczy tylko PR
klasy Z3; delegacji `agent_scala_k3` nie ma, bo poza Z3 agentka scala sama, a Z3 nie jest do delegowania. Pytanie
o zgodę i dowód w PR niżej obowiązują dla Z3 bez zmian (w miejsce „K3” czytaj „Z3”, w miejsce „wyzwalacze K3” -
wyzwalacze Z3).

## Context and Problem Statement

[ADR 0007](0007-klasy-ryzyka.md) kazał człowiekowi samemu scalać każdy PR K3 bez delegacji i każdy PR, który zmienia
listę `[klasy] agent_scala_k3`. Człowiek był więc potrzebny w platformie git do kliknięcia, choć jego rzeczywistą
rolą jest decyzja. Decyzja właściciela repo (kanał rozmowy, 2026-12-16, wiadomość 1582706596155363331): „na
przyszłość więcej samodzielności mniej mojego mergowania. mogę tutaj co najwyżej odpowiadać na pytania. [obecny
kanał] przestanie być kanałem komunikacji za jakiś czas, przejedziemy na własną stronę/apkę.” Jak rozdzielić zgodę od
scalenia tak, żeby PR K3 nie przechodził bez jawnej decyzji człowieka, a kanał rozmowy mógł się zmienić?

## Decision Drivers

- Człowiek tylko odpowiada na pytania; nie musi wchodzić do platformy git.
- Bramka człowieka przy K3 zostaje: brak odpowiedzi nigdy nie jest zgodą ([ADR 0009](0009-klasy-decyzji.md), D3).
- Zgoda jest sprawdzalna po fakcie w samym PR, niezależnie od kanału, w którym padła.
- Agentka nie rozszerza sama swoich uprawnień.

## Considered Options

- Zgoda jako odpowiedź na pytanie D3 w kanale rozmowy, dowód w PR, scala zawsze agentka.
- Bez zmian: człowiek klika merge przy K3 (ADR 0007).
- Zatwierdzenie PR w platformie git (approve) jako zgoda.

## Decision Outcome

Wybrana opcja: zgoda D3 w kanale rozmowy z dowodem w PR, bo człowiek decyduje odpowiedzią, a ślad decyzji leży przy
zmianie. Zmienia części ADR 0007 i 0009 o scaleniu K3; klasy K1-K3, wyzwalacze i lista delegowalnych wyzwalaczy
zostają bez zmian.

- Scala zawsze agentka, przy każdej klasie. Zgoda człowieka to odpowiedź na pytanie D3, nie kliknięcie merge.
- Kanał rozmowy jest nieistotny (dziś komunikator, potem własna aplikacja). Dowodem jest link albo ID wiadomości,
  a gdy kanał ich nie daje, cytat z datą.
- K3 z delegacji (każdy wyzwalacz zmiany jest na liście `[klasy] agent_scala_k3` w gałęzi docelowej): agentka scala
  po zielonym CI na ostatnim commicie i recenzji K3 bez P1 i P2, bez pytania, i melduje po fakcie w kanale rozmowy
  i w opisie PR (jak w ADR 0007).
- K3 bez delegacji: wyzwalacze niedelegowalne (`sekrety`, `siec`, `uprawnienia`, `dane_uzytkownika`, `migracje`)
  i delegowalne spoza listy. Agentka zadaje pytanie `[D3]` z opisem ryzyka i diffem w skrócie. Po jawnym „tak”
  zapisuje dowód zgody w PR (format niżej) i scala po zielonym CI. Brak odpowiedzi = czeka, nigdy domyślna zgoda.
- Zmiana listy `agent_scala_k3` = K3 bez delegacji w trybie wyżej, niezależnie od zawartości listy w gałęzi
  docelowej. Agentka nie rozszerza sama swoich uprawnień: wpis na liście wymaga jawnej zgody właściciela.
- `masz check` (L0) dalej odrzuca niedelegowalne i nieznane wyzwalacze w `agent_scala_k3`; komunikat mówi, że taka
  zmiana wymaga jawnej zgody właściciela (D3, ADR 0011).

### Pytanie o zgodę

```text
[D3] Zgoda na scalenie PR <numer albo link> (K3: <wyzwalacze>)?
Ryzyko: <co może pójść źle i jak to cofnąć, 1-3 zdania>
Diff (commit <sha>): <pliki i istota zmiany, 2-6 linii>
Recenzja K3: <znaleziska i odpowiedzi albo „bez znalezisk”>
```

### Dowód zgody

Komentarz w PR przed scaleniem, jeden na zgodę:

```text
Zgoda na scalenie (D3, ADR 0011)
- kto: <imię i nazwisko właściciela>
- kiedy: <RRRR-MM-DD GG:MM ze strefą>
- wiadomość: <link albo ID wiadomości z odpowiedzią; bez nich: kanał rozmowy>
- cytat: „<dosłowna odpowiedź>”
- dotyczy: commit <sha z pytania>, wyzwalacze K3: <lista>
```

- Liczy się tylko odpowiedź właściciela repo (`decision-makers` ADR) na to pytanie: jednoznaczne „tak” do tego PR.
  Odpowiedź warunkowa albo niejasna = nowe pytanie.
- Zgoda dotyczy commita z pytania. Nowy commit w PR po zgodzie (poza scaleniem gałęzi docelowej bez konfliktów)
  wymaga nowego pytania i nowej zgody.
- Opis PR podaje „scalone przez agentkę po zgodzie właściciela (komentarz <link>)”.

### Consequences

- Dobre, bo człowiek decyduje odpowiedzią w rozmowie, a PR K3 nie przechodzi bez jego jawnego „tak”.
- Dobre, bo dowód zgody jest w PR i nie zależy od kanału, który się zmieni.
- Złe, bo agentka ma techniczne prawo scalania każdego PR, więc D3 przy K3 pilnują komenda `zamknij`, przegląd
  i ślad w PR, a nie uprawnienia platformy git. Każdy scalony PR K3 bez notki o delegacji albo komentarza zgody jest
  błędem procesu do retrospektywy.
- Złe, bo cytat bez linku jest słabszym dowodem niż ID wiadomości; dlatego ID wiadomości ma pierwszeństwo.

### Confirmation

Komenda `zamknij` (krok scalenia), tabela decyzji w ADR 0009, test komunikatu L0 w `tests/test_check.py`.

## Pros and Cons of the Options

### Bez zmian (człowiek klika merge)

- Dobre, bo bramkę wymusza platforma git, a nie proces.
- Złe, bo człowiek musi wchodzić do platformy git przy każdym PR K3, czego właściciel wprost nie chce.

### Approve w platformie git jako zgoda

- Dobre, bo platforma pilnuje zgody.
- Złe, bo też wymaga wejścia do platformy git, a pytania i odpowiedzi idą kanałem rozmowy.
