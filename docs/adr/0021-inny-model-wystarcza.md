---
status: accepted
date: 2026-12-30
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz akceptuj i masz zamknij (src/maszynownia/trace/models.py i security.py), testy tests/test_review.py; recenzja na innym modelu niż autorka
---

# ADR 0021: Inny model tego samego dostawcy wystarcza, także przy Z3

Zastępuje w tej części [ADR 0015](0015-recenzja-zastepcza.md) (próba, wpis zaległości) i
[ADR 0017](0017-z3-przyjmuje-agentka.md) (Z3 czeka na innego dostawcę). Zmienia [ADR 0019](0019-uproszczenie.md): plik
zaległych recenzji zostaje, nazwy modeli porównuje się dokładniej, a notatka przy Z3 mówi o bezpieczeństwie.

Decyzja właściciela repo z 2026-12-30: inny dostawca dalej recenzuje, ale recenzje biorą najwyżej 70% jego tygodniowego
limitu, reszta zostaje na inne prace. Gdy limit się skończy albo dostawca nie odpowiada, wystarcza recenzja na innym modelu
dostawcy autorki, także przy najwyższej klasie ryzyka (tam jako recenzja bezpieczeństwa). Zmiana nie może na to czekać.

## Context and Problem Statement

ADR 0019 zniósł wymóg innego dostawcy od wersji 0.4.0, ale nie mówi, co z limitem i zaległymi recenzjami, a starsze ADR dalej
opisują próbę i czekanie przy Z3. Skoro jeden inny model wystarcza przy każdej klasie, liczą się dwie rzeczy, których
0.6.0 nie pilnuje: że to naprawdę inny model (`opus-5-5` zamiast `claude-opus-5-5` przechodziło) i że przy Z3 odbyła
się recenzja bezpieczeństwa (notatka mogła o niej nie wspomnieć).

## Decision Outcome

- **Kto recenzuje.** Inny model niż autorka; dostawca dowolny, przy każdej klasie. Innego dostawcę orkiestratorka prosi
  o recenzję, dopóki jest limit. Jego brak nie jest błędem: bez pola `proba`, bez wpisu zaległości, bez czekania.
- **Zaległe recenzje.** `.masz/zalegle-recenzje.md` jest dozwolony i `masz` go nie czyta. Istniejącego pliku nie kasuje się: zaległe
  recenzje robi się w miarę limitu, a przejrzana zmiana znika z listy. Nowych wpisów nikt nie wymaga.
- **Stare przyjęcia** (`werdykt-*.md` z polami `niezaleznosc` i `proba`) pozostają ważne; `masz check` ich nie ocenia.
- **Ten sam model.** `masz akceptuj` (`--kto`) i `masz zamknij` (`<kto>` w `--recenzja`) odmawiają przy modelu autorki także przy
  częstych innych zapisach nazwy: bez dostawcy albo z innym, bez marki, z kropką zamiast myślnika, z datą, z rozmiarem
  kontekstu, ze słownym dopiskiem. Nie jest to pełna lista zapisów: nietypowy dopisek liczbowy może przejść. Nazwa
  niejednoznaczna (`opus`, `Claude Sonnet 5.5`) też jest odmową: pisz `<dostawca>/<model>`. Starsza zmiana bez linii `Autorka:`
  dostaje ją w `stan.md`, którego przyjęcie nie obejmuje.
  Inna wersja tej samej linii (`opus-5-6` wobec `opus-5-5`) pozostaje innym modelem, jak w ADR 0019.
- **Z3.** `--dowod` w `masz akceptuj` i `--recenzja` w `masz zamknij` zawierają `bezpieczeństwo: <co sprawdzono i wynik>` własnymi
  słowami; wzór w `<...>`, samo „brak”, „ok” albo „nie sprawdzono” nie wystarcza. Dotyczy to też produkcji klienta, którą
  przyjmuje właściciel. Każde Z3 w linii zaczynającej się od „Klasa” w `proposal.md` (`Z2/Z3`, `Z2 (nie Z3)`, także w komentarzu)
  liczy się jak Z3, tak samo klasa nieczytelna albo pominięta (wątpliwość = wyższa klasa, ADR 0014).
- **Notatka recenzji diffu** bez zmian: co znaleziono i co poprawiono (ADR 0020).

### Consequences

- Dobrze: żadna zmiana nie czeka na jednego dostawcę ani na odnowienie limitu.
- Źle: przy Z3 autorka i recenzentka mogą mieć wspólne ślepe plamy jednej rodziny modeli. Chronią: inny model, recenzja
  bezpieczeństwa z wynikiem w notatce, zielone CI i pole `Z3: co i dlaczego` w PR.
- Źle: porównanie nazw czasem odmówi innemu modelowi (`gpt-5-mini` wobec `gpt-5`); wtedy recenzuje model innej linii.
- To dalej ochrona przed pomyłką: `masz` nie wie, kto naprawdę recenzował, a `masz check` w CI tego nie powtarza.
- Wyzwalacz powrotu: błąd w scalonej zmianie Z3, który inny dostawca wykazał po fakcie.

## Considered Options

- Inny model wystarcza zawsze (wybrane przez właściciela).
- Inny dostawca wymagany przy Z3: zmiany najwyższego ryzyka stoją do odnowienia limitu.
- Próba i lista zaległości przy każdym braku: ślad bez skutku, bo recenzja na innym modelu i tak jest pełnoprawna.
