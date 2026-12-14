---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komendy zmiana, plan, buduj, zamknij; przegląd człowieka przy K3
---

# ADR 0007: Klasy ryzyka zmiany K1-K3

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

Co klasa zmienia w procesie:

| Klasa | Specyfikacja i plan | Przegląd | Scalenie |
| --- | --- | --- | --- |
| K1 | bez komendy `zmiana`; zwykły PR (U5 nie wymaga akceptacji, gdy diff nie dotyka katalogu zmiany) | zielone CI | po zielonym CI |
| K2 | `zmiana` -> akceptacja spec -> `plan` -> akceptacja planu -> `buduj` -> `zamknij` | weryfikatorka zgodności po każdym zadaniu, recenzentka jakości na całym diffie | po zielonym CI i werdykcie `ZGODNE`, bez P1 |
| K3 | jak K2 | jak K2 oraz recenzja bezpieczeństwa: recenzentka jakości w trybie K3 przechodzi wyzwalacze z tabeli; znaleziska i odpowiedzi w opisie PR | tylko człowiek; agent nie scala |

- `proposal.md` ma sekcję „Klasa zmiany”: klasa, spełnione wyzwalacze (albo „brak wyzwalaczy K3” przy K2) i co
  podniosłoby klasę w planie.
- Klasa jest częścią zaakceptowanej propozycji. Jeśli plan albo budowa dokłada wyzwalacz wyższej klasy, agent
  zatrzymuje się i prosi człowieka o wycofanie akceptacji specyfikacji i poprawę klasy (hak H2 nie pozwala zmienić
  `proposal.md` po cichu).
- Opis PR podaje klasę; PR klasy K3 ma w tytule lub etykiecie `K3`, żeby człowiek widział, że scala sam.

### Consequences

- Dobre, bo klasa wynika z listy, którą można sprawdzić w diffie, a K3 zawsze kończy się decyzją człowieka.
- Dobre, bo zmiana konfiguracji bramek jest K3: agent nie poluzuje sam reguł, które go pilnują.
- Złe, bo `masz check` klasy dziś nie sprawdza; wyzwalacze ścieżkowe (CI, `.masz/`) da się kiedyś zamienić
  w regułę, wyzwalacze treściowe (sekrety, dane użytkownika) zostają przy przeglądzie.

### Confirmation

Komendy `zmiana` (klasa w `proposal.md`), `plan` (zatrzymanie przy nowym wyzwalaczu), `buduj` (tryb K3 recenzentki)
i `zamknij` (klasa w opisie PR, brak scalenia K3 przez agenta); pierwsza zmiana pilotowa sprawdza, czy wyzwalacze
wystarczają do jednoznacznej klasy.

## Pros and Cons of the Options

### Ocena punktowa

- Dobre, bo rozróżnia więcej odcieni ryzyka.
- Złe, bo dwie osoby dają różne liczby, a liczba nie mówi, jaki krok dołożyć.

### Bez klas

- Dobre, bo prostsze.
- Złe, bo albo każda zmiana dostaje pełny przegląd bezpieczeństwa i merge przez człowieka (drogo), albo żadna.
