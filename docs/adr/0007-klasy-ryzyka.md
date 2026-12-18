---
status: superseded by ADR-0014
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komendy zmiana, plan, buduj, zamknij; zgoda D3 właściciela przy K3 bez delegacji (ADR 0011); masz check L0 ([klasy])
---

# ADR 0007: Klasy ryzyka zmiany K1-K3

Zastąpiony przez [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (2026-12-18): klasy Z1-Z3 zamiast K1-K3,
specyfikację i plan Z1/Z2 przyjmuje recenzentka innego dostawcy, właściciel tylko Z3; delegacja `agent_scala_k3`
znika. Treść niżej zostaje jako historia decyzji.

Zmieniony przez [ADR 0011](0011-zgoda-i-scalanie.md) (2026-12-16): scala zawsze agentka. Tam, gdzie niżej PR K3
„scala człowiek” (K3 bez delegacji i zmiana listy `agent_scala_k3`), obowiązuje teraz jawna zgoda właściciela
(pytanie D3) z dowodem w PR, a scala agentka. Klasy, wyzwalacze i delegowalne wyzwalacze bez zmian.

Poprawiony 2026-12-17 decyzją właściciela repo (kanał rozmowy, wiadomość 1582896817035550832, odpowiedź „2a”):
przy K2 jest jedna akceptacja D3 (specyfikacja), a plan to decyzja D2 z defaultem „buduję po terminie”; dwie
akceptacje D3 zostają tylko przy K3. Tabela niżej uwzględnia też ADR 0011 i opisuje ścieżkę K3 bez zmiany
zachowania oraz klasę przypięcia wersji narzędzia bramki.

## Context and Problem Statement

Komendy pluginu każą podać „klasę zmiany” w `proposal.md` i w opisie PR, ale klasy nie były zdefiniowane. Agent
zgadywał, a klasa nic nie zmieniała w procesie. Jakie są klasy, co przesuwa zmianę do wyższej i co klasa zmienia?

## Decision Drivers

- Klasa wynika z faktów w diffie i propozycji (lista wyzwalaczy), nie z oceny „czy to ryzykowne”.
- Wyższa klasa dodaje konkretne kroki, inaczej nikt jej nie podnosi ani nie obniża świadomie.
- Mało klas: ta sama decyzja u agenta, recenzenta i człowieka.

## Considered Options

- Trzy klasy z listą wyzwalaczy; najwyższy spełniony wyzwalacz wyznacza klasę.
- Ocena punktowa (prawdopodobieństwo x skutek).
- Bez klas: każda zmiana przechodzi ten sam proces.

## Decision Outcome

Wybrana opcja: trzy klasy z wyzwalaczami, bo da się je sprawdzić na liście plików i w propozycji, a każda klasa
dokłada znane kroki. Klasę wyznacza najwyższy spełniony wyzwalacz; w razie wątpliwości wyższa.

| Klasa | Wyzwalacze (wystarczy jeden) |
| --- | --- |
| K1 | brak zmiany zachowania: dokumentacja, testy, refaktor przy niezmienionych testach, narzędzia deweloperskie; brak wyzwalaczy K2 i K3 |
| K2 | zmiana zachowania (delta w `openspec/changes/<id>/specs/`); nowa lub podbita zależność runtime; migracja tylko dodająca (nowa tabela, kolumna z wartością domyślną), odwracalna bez utraty danych |
| K3 | **sekrety**: nowy sekret lub token, zmiana zakresu albo miejsca przechowywania; **sieć**: nowe połączenie wychodzące do nowego hosta, nowy port lub endpoint nasłuchujący, zmiana ekspozycji (publiczny dostęp, CORS, CSP, TLS); **uprawnienia**: uwierzytelnianie, autoryzacja, role, uprawnienia plików, procesu lub kontenera; **dane użytkownika**: nowe zbieranie, przechowywanie, udostępnianie lub usuwanie danych osobowych albo prywatnych; **migracje** zmieniające lub usuwające istniejące dane albo bez drogi wstecz; **CI i wdrożenie**: potok CI, obrazy bazowe, skrypty i manifesty wdrożenia, konfiguracja bramek (`.masz/config.toml`, pliki długu `baseline`) |

Delta zmiany opisującej stan zastany (`**Typ**: stan zastany`, tylko `ADDED`, bez kodu) nie jest wyzwalaczem K2:
to K1 z obowiązkową akceptacją specyfikacji ([ADR 0013](0013-opis-stanu-zastanego.md), pilnuje U8).

Klasy K1-K3 opisują ryzyko zmiany. Co agent robi przy pojedynczej decyzji w trakcie pracy (sam, pyta z defaultem,
czeka na jawną odpowiedź), mówią klasy decyzji D1-D3 z [ADR 0009](0009-klasy-decyzji.md).

Co klasa zmienia w procesie:

| Klasa | Specyfikacja i plan | Przegląd | Scalenie |
| --- | --- | --- | --- |
| K1 | bez komendy `zmiana`; zwykły PR (U5 nie wymaga akceptacji, gdy diff nie dotyka katalogu zmiany) | zielone CI | po zielonym CI |
| K2 | `zmiana` -> akceptacja spec (D3) -> `plan` -> plan (D2, default: buduję po terminie) -> `buduj` -> `zamknij` | weryfikatorka zgodności po każdym zadaniu, recenzentka jakości na całym diffie | agentka po zielonym CI i werdykcie `ZGODNE`, bez P1 |
| K3 | jak K2, ale plan to akceptacja D3 | jak K2 oraz recenzja bezpieczeństwa: recenzentka jakości w trybie K3 przechodzi wyzwalacze z tabeli; znaleziska i odpowiedzi w opisie PR | agentka: z delegacji `agent_scala_k3` po zielonym CI i recenzji K3 bez P1/P2, inaczej po jawnej zgodzie właściciela (D3) z dowodem w PR ([ADR 0011](0011-zgoda-i-scalanie.md)) |

- `proposal.md` ma sekcję „Klasa zmiany”: klasa, spełnione wyzwalacze (albo „brak wyzwalaczy K3” przy K2) i co
  podniosłoby klasę w planie.
- Klasa jest częścią zaakceptowanej propozycji. Jeśli plan albo budowa dokłada wyzwalacz wyższej klasy, agent
  zatrzymuje się i prosi człowieka o wycofanie akceptacji specyfikacji i poprawę klasy (hak H2 nie pozwala zmienić
  `proposal.md` po cichu).
- Opis PR podaje klasę; PR klasy K3 ma w tytule lub etykiecie `K3` i podstawę scalenia (delegacja albo zgoda D3).
- K3 bez zmiany zachowania (tylko konfiguracja: przypięcie wersji narzędzia, wąski wyjątek bramki, potok CI,
  `agent_scala_k3`): mały PR od gałęzi docelowej bez komend `zmiana`/`plan`/`buduj`, recenzja K3 diffu
  i scalenie jak wyżej. Nigdy jako commit na gałęzi zmiany K2.
- Przypięcie wersji narzędzia bramki w pliku CI (np. zmienna z sha maszynowni albo standardu kodu) to wyzwalacz
  `bramki`, nie `ci`, gdy PR zmienia wyłącznie to sha: zmienia wersję reguł, nie kształt potoku. Każda inna zmiana
  pliku CI to `ci`.

### Delegacja scalania K3

Decyzja właściciela repo (2026-12-15), po pilocie, w którym PR K3 zawierał tylko zmianę konfiguracji bramki
(wąskie wyłączenie reguły lintu markdown w `standard.toml` dla plików delt OpenSpec): „Kolejny razem sama merguj
takie rzeczy.”

- Repo może delegować agentowi scalanie wybranych PR K3 w `.masz/config.toml`:
  `[klasy] agent_scala_k3 = ["bramki"]`. Lista zawiera wyzwalacze K3; domyślnie jest pusta, czyli każdy PR K3
  wymaga jawnej zgody właściciela (D3, ADR 0011).
- Delegowalne wyzwalacze: `bramki` (konfiguracja bramek: `standard.toml`, `.masz/config.toml`, pliki długu,
  przypięte sha narzędzi bramek),
  `ci` (potok CI), `wdrozenie` (obrazy bazowe, skrypty i manifesty wdrożenia).
- Nigdy niedelegowalne: `sekrety`, `siec`, `uprawnienia`, `dane_uzytkownika`, `migracje`. `masz check` (L0)
  odrzuca konfigurację, która je wpisuje, i każdą nieznaną nazwę.
- Agent scala sam tylko wtedy, gdy każdy wyzwalacz K3 zmiany jest na liście w gałęzi docelowej (nie w samym PR),
  CI jest zielone, a recenzja K3 nie ma P1 ani P2. Opis PR podaje, z której delegacji agent skorzystał i jakie
  wyzwalacze miała zmiana.
- PR, który zmienia listę `agent_scala_k3`, wymaga zawsze jawnej zgody właściciela (D3, ADR 0011): agent nie
  rozszerza sam swoich uprawnień.

### Consequences

- Dobre, bo klasa wynika z listy, którą można sprawdzić w diffie, a K3 kończy się decyzją człowieka (poza
  jawną delegacją niżej).
- Dobre, bo zmiana konfiguracji bramek jest K3: agent nie poluzuje sam reguł, które go pilnują, chyba że właściciel
  repo wprost to zdelegował; delegacja jest jawna w `.masz/config.toml` i w opisie każdego PR, który z niej
  korzysta.
- Dobre, bo wyzwalacze dotykające bezpieczeństwa i danych (sekrety, sieć, uprawnienia, dane użytkownika, migracje)
  zawsze kończą się decyzją człowieka, a `masz check` pilnuje tego w konfiguracji.
- Złe, bo zdelegowany PR bramek scala agent, który sam z tych bramek korzysta; ogranicza to recenzja K3 („zmiana
  CI lub bramek nie luzuje reguł” ponad to, co opisuje PR) i jawność w opisie PR.
- Złe, bo `masz check` klasy dziś nie sprawdza; wyzwalacze ścieżkowe (CI, `.masz/`) da się kiedyś zamienić
  w regułę, wyzwalacze treściowe (sekrety, dane użytkownika) zostają przy przeglądzie.

### Confirmation

Komendy `zmiana` (klasa w `proposal.md`), `plan` (zatrzymanie przy nowym wyzwalaczu), `buduj` (tryb K3 recenzentki)
i `zamknij` (klasa w opisie PR, brak scalenia K3 przez agenta poza delegacją `[klasy] agent_scala_k3`); test
`masz check` L0 odrzucający niedelegowalne wyzwalacze w `tests/test_check.py`; pierwsza zmiana pilotowa sprawdza, czy wyzwalacze
wystarczają do jednoznacznej klasy.

## Pros and Cons of the Options

### Ocena punktowa

- Dobre, bo rozróżnia więcej odcieni ryzyka.
- Złe, bo dwie osoby dają różne liczby, a liczba nie mówi, jaki krok dołożyć.

### Bez klas

- Dobre, bo prostsze.
- Złe, bo albo każda zmiana dostaje pełny przegląd bezpieczeństwa i merge przez człowieka (drogo), albo żadna.
