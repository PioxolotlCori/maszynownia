---
status: superseded by ADR-0019
date: 2026-12-19
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz akceptuj i U5 (pola niezaleznosc i proba w werdykcie, inny model niż autorki, wpis w .masz/zalegle-recenzje.md; Z3 nigdy, ADR 0017); komendy zmiana, plan, buduj, zamknij (kolejność recenzentek, zaległe recenzje)
---

# ADR 0015: Recenzja zastępcza, gdy innego dostawcy nie ma

Zastąpiony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
recenzja na innym modelu jest pełnoprawna, więc recenzji zastępczej i listy zaległości nie ma.

Według [ADR 0021](0021-inny-model-wystarcza.md) (2026-12-30) pole `proba` i wpis zaległości nie są wymagane przy żadnej klasie, także Z3;
istniejąca lista zostaje i jest odrabiana w miarę limitu innego dostawcy.

Zmienia [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (recenzentka innego dostawcy przy Z1/Z2 i N4 w U5).

Zmieniony przez [ADR 0017](0017-z3-przyjmuje-agentka.md) (2026-12-20): Z3 nie zostaje już u właściciela; przyjmuje
ją werdykt innego dostawcy z recenzją bezpieczeństwa. Werdykt zastępczy dalej nie przyjmuje Z3 nigdy: bez innego
dostawcy zmiana Z3 czeka (nie idzie do właściciela). Zdania niżej „Z3 zostaje u właściciela” i „Z3 u właściciela”
już nie obowiązują.

Decyzja właściciela repo w rozmowie 2026-12-19: recenzentka innego dostawcy jest wsparciem, nie wymogiem
(„a co jak Gemini nie będzie? Jako support spoko, ale nie wymagane”); z przedstawionych opcji wybrana A.

## Context and Problem Statement

ADR 0014 wymaga przy każdym przyjęciu Z1/Z2 werdyktu innego dostawcy niż autorka (N4). Awaria narzędzia
recenzentki, wyczerpany limit albo koniec konta zatrzymuje wtedy cały proces: nic poza Z3 nie może być przyjęte.
Jak zachować samodzielność, kiedy innego dostawcy chwilowo nie ma, nie tracąc śladu i niezależnej recenzji?

## Decision Drivers

- proces nie staje przez jednego zewnętrznego dostawcę,
- właściciel nie przejmuje pracy recenzentki (mniej pracy),
- każde przyjęcie bez innego dostawcy jest widoczne i później sprawdzone przez innego dostawcę,
- Z3 zostaje u właściciela.

## Considered Options

- A: kolejność recenzentek z recenzją zastępczą i zaległą recenzją innego dostawcy.
- B: bez innego dostawcy przyjmuje właściciel (jak Z3).
- C: bez innego dostawcy przyjęcia nie ma (stan z ADR 0014).

## Decision Outcome

Wybrana opcja: A.

1. **Kolejność:** najpierw recenzentka innego dostawcy (dziś Gemini przez Antigravity, później model otwarty na
   własnym GPU). Dopiero gdy próba się nie uda (błąd narzędzia, limit, brak odpowiedzi), **recenzja zastępcza**:
   recenzentka dostawcy autorki w osobnej, świeżej sesji (nie autorka, bez jej kontekstu), innym modelem niż
   autorka (np. autorka `claude-opus-*`, recenzentka `claude-sonnet-*`).
2. **Werdykt zastępczy** ma w nagłówku `- niezaleznosc: zastepcza` i `- proba: <RRRR-MM-DD> <narzędzie>: <błąd>`
   (nieudana próba innego dostawcy). `masz akceptuj` i U5 przyjmują werdykt dostawcy autorki tylko z tymi polami,
   tylko z innym modelem niż model autorki (`stan.md`) i tylko gdy zmiana ma linię `- <id>` w
   `.masz/zalegle-recenzje.md`. Bez pola `niezaleznosc` (albo z `inny-dostawca`) obowiązuje N4 jak dotąd; inna
   wartość to błąd. Z3 werdykt nie przyjmuje nigdy. Model recenzentki zastępczej to jedna nazwa znanej rodziny
   (bez prefiksu dostawcy, tagu i spacji, kropki tylko między cyframi) z **innej linii** niż model autorki: słowa
   nazwy (litery, co najmniej dwie, bez marki jak `claude`, `gpt`, `gemini` i bez `latest`, `preview`) muszą być
   niepuste i rozłączne ze słowami modelu autorki (`opus` → `sonnet` tak, `opus-5` → `opus-4` nie, sam `claude`
   albo `gpt-5` nie; autorka bez słowa linii, np. `gpt-5`, nie dopuszcza recenzji zastępczej). `proba` ma postać `<RRRR-MM-DD> <narzędzie>: <błąd>`.
3. **Zaległe recenzje:** `.masz/zalegle-recenzje.md` wymienia zmiany przyjęte zastępczo: linie `- <id>` (może być
   `- <id>: <etap>, <data>`) przed pierwszym nagłówkiem `##`, poza blokami kodu i komentarzami HTML; przejrzana
   zmiana znika z pliku (nie ma sekcji „zrobione”). Gdy inny dostawca wraca,
   orkiestratorka puszcza jego recenzję całego diffu każdej zaległej zmiany; P1/P2 = PR z poprawką (zwykła klasa),
   potem linia znika (w PR-ze z wynikiem recenzji w opisie). Dopóki zmiana jest otwarta, U5 nie pozwala usunąć jej
   linii. Zmiana zarchiwizowana ma id `archive/<data>-<nazwa>`: pasuje do niego linia z tym id oraz z samą
   `<nazwą>` sprzed archiwizacji, z datą albo bez (jeden segment `archive/`, bez głębszych ścieżek).
4. **Recenzja diffu przy scalaniu Z1/Z2** („bez P1 i P2”) idzie w tej samej kolejności; zastępczą zaznacza opis PR
   („recenzja zastępcza”, próba), a PR trafia do zaległych recenzji tak samo (`- pr-<numer>`).
5. **Widoczność:** podsumowanie dnia podaje liczbę przyjęć zastępczych i zaległości; zaległość starsza niż 7 dni
   albo więcej niż 10 pozycji to informacja do właściciela od razu.

### Consequences

- Dobre, bo awaria jednego dostawcy nie zatrzymuje pracy, a właściciel nie dostaje pracy recenzentki.
- Dobre, bo każde przyjęcie bez innego dostawcy zostaje w werdykcie (pola) i na liście zaległości, a inny dostawca
  i tak je później przegląda.
- Złe, bo przez czas awarii błędy wspólne dla rodziny modeli autorki przechodzą do `main` i są łapane dopiero przy
  zaległej recenzji. Ochrona: zielone CI, reguły `masz` bez zmian, Z3 u właściciela.
- Złe, bo świeżości sesji i prawdziwości próby `masz` nie sprawdzi (jak przy werdyktach, ADR 0006); łapie to
  przegląd śladu. Po archiwizacji zmiany linia zaległości nie jest już pilnowana przez U5: to sygnał, nie
  zabezpieczenie.
- Wyzwalacz powrotu do „tylko inny dostawca”: model otwarty na własnym GPU działa stabilnie (zawsze jest drugi
  dostawca na miejscu).

### Confirmation

`tests/test_substitute.py`: bez próby, z modelem autorki, bez wpisu zaległości = odmowa; sam wpis zaległości bez
pola `niezaleznosc` nie zdejmuje N4; Z3 nigdy; U5 oblewa, gdy linia zaległości zniknie przy otwartej zmianie;
literówka w `niezaleznosc` = błąd.

## Pros and Cons of the Options

### B: przyjmuje właściciel

- Dobre, bo zawsze niezależny człowiek.
- Złe, bo każda awaria dostawcy to praca właściciela, wbrew decyzji „mniej pracy”.

### C: bez przyjęcia

- Dobre, bo zawsze inny dostawca.
- Złe, bo proces stoi; właśnie tego dotyczy decyzja.
