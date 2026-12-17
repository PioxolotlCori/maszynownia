---
description: Opis stanu zastanego - inwentarz zdolności repo albo specyfikacja jednej istniejącej zdolności z kodu i testów (delta tylko ADDED, znaczniki w testach); kończy pytaniem D3 o akceptację jako opis stanu zastanego
argument-hint: [zdolność albo ścieżka modułu; bez argumentu: inwentarz repo]
---

# Opis stanu zastanego

Zakres: $ARGUMENTS

Komendę prowadzi główna sesja; czytanie kodu robi agentka `inwentaryzatorka`, znaczniki w testach `wykonawczyni`,
sprawdzenie `weryfikatorka-zgodnosci` i `recenzentka-jakosci`, każda w turze (ADR 0008 i ADR 0013 maszynowni).
`masz` jak w komendzie `zmiana`. Komenda nie zmienia zachowania: żaden plik z `[trace] code` nie może się zmienić
(U8). Pytania do człowieka podają klasę decyzji wg ADR 0009 maszynowni (`[D2, default: ..., termin: ...]` albo
`[D3]`); kolejność partii, nazwę zdolności i prefiks ustalasz sama (D1) i zapisujesz w `stan.md`.

1. Przeczytaj `openspec/config.yaml`, `.masz/config.toml`, `.masz/zdolnosci.toml` (jeśli jest), istniejące
   specyfikacje w `openspec/specs/`, `AGENTS.md`, `README.md`, `docs/arch/`, ADR w `docs/adr/` i pliki opisu
   usługi, jeśli są. Uruchom `masz stan`: zajęte prefiksy i otwarte zmiany.
2. Bez argumentu - inwentarz. Otwórz turę tylko do odczytu `masz tura start --rola inwentaryzatorka --narzedzia
   Read,Grep,Glob,Bash --wynik "inwentarz zdolności repo"` i uruchom agentkę `inwentaryzatorka` w trybie
   inwentarza. Zamknij turę (`masz tura zamknij`). Zapisz `.masz/zdolnosci.toml` (format niżej) i zaproponuj
   kolejność partii: najpierw zdolności dotykane przez planowane zmiany, potem często zmieniane z testami,
   zdolności bez testów na koniec. Zapytaj `[D2, default: kolejność z propozycji, termin: pierwsza partia]`,
   zacommituj plik i skończ. Specyfikacji w tym trybie nie piszesz.
3. Z argumentem - jedna partia, jedna zdolność. Zdolność to zachowanie widoczne na granicy systemu (CLI, plik
   wyjściowy, strona, HTTP), nie moduł. Limit partii: 12 wymagań, 30 scenariuszy, około 1500 linii kodu. Większą
   podziel i zapisz podział w `stan.md`. Zdolność bez testów: zapisz w `.masz/zdolnosci.toml` stan `nieopisana`
   z powodem i skończ.
4. Testy zdolności z raportem JUnit na bieżącym HEAD (polecenie z `AGENTS.md` repo). Otwórz turę tylko do odczytu
   dla `inwentaryzatorka` (`--wynik "tabela zachowań <zdolność>"`) z globami zdolności i ścieżką raportu. Wynik:
   tabela zachowań, każde z dowodem `plik:linia`, testem (jeśli jest) i etykietą: `[z testu]`, `[z kodu]`,
   `[z dokumentacji]`, `[do potwierdzenia]`, `[podejrzenie błędu]`.
5. Zmiana w `openspec/changes/opisz-<zdolność>/` (piszesz sama, poza turą; zacommituj przed następną turą):
   - `proposal.md`: linia `**Typ**: stan zastany`; Why, What Changes („bez zmiany zachowania”), Capabilities,
     Impact; „Klasa zmiany: K1 (opis i testy), akceptacja specyfikacji wymagana (ADR 0013)”; tabele „Luki”
     (zachowania `[z kodu]` bez testu), „Pytania otwarte” i „Podejrzenia błędów” w formacie
     `| Pytanie | Klasa | Rekomendacja (default D2) | Termin | Co blokuje |`.
   - `specs/<zdolność>/spec.md`: `## Purpose` (jedno-dwa zdania) i wyłącznie `## ADDED Requirements`. Pod każdym
     nagłówkiem wymagania kolejno linie `**ID**: PREFIKS-NNN`, `**Status**: zastane` i jedna linia
     `**Pochodzenie**: [etykieta] ścieżka[::test albo :linie][; [etykieta] ścieżka ...]` (każda ścieżka istnieje;
     U8). Treść z `MUST`/`SHALL` opisuje skutek widoczny z zewnątrz, bez nazw funkcji, klas i struktur danych:
     ta sama specyfikacja ma sprawdzić implementację napisaną od nowa w innym języku. Scenariusz
     `#### Scenario: PREFIKS-NNN.n Nazwa` z `**GIVEN**`/`**WHEN**`/`**THEN**` powstaje tylko dla zachowania, które ma
     przechodzący test. Własnych sekcji `##` w delcie nie dodawaj: archiwizacja ich nie przenosi.
   - `[do potwierdzenia]` i `[podejrzenie błędu]` nie wchodzą do delty (U8, L5). Zadaj je jako `[D2, default: poza
     specyfikacją, zostaje w lukach albo idzie do zgłoszenia, termin: akceptacja specyfikacji]`.
   - `stan.md` z szablonu `${CLAUDE_PLUGIN_ROOT}/templates/change/stan.md`: etapy planu i budowy „nie dotyczy”.
6. Znaczniki: `masz tura start --rola wykonawczyni --zmiana <id> --zakres 'tests/**' --narzedzia
   Read,Grep,Glob,Edit,Write,Bash --wynik "znaczniki spec: dla scenariuszy <lista>"`. Wykonawczyni dopisuje
   `spec: <ID scenariusza>` w docstringu albo nazwie istniejącego testu (nigdy w komentarzu nad dekoratorem: przypisze
   się do poprzedniego testu) i, tylko gdy to zlecisz, testy charakteryzujące dla zachowań `[z kodu]`; kodu nie
   rusza. Testy z raportem JUnit, `masz check --base <cel> --junit <raport>`, `masz tura zamknij -m
   "test(<zdolność>): spec markers"`.
7. Weryfikacja w świeżym kontekście: tura tylko do odczytu `--rola weryfikatorka-zgodnosci`. Sprawdza każdy
   scenariusz (test asertuje `THEN`), każdą ścieżkę z `**Pochodzenie**:` (mówi to, co wymaganie) i mutuje próbkę
   do 5 scenariuszy na kopii w `.masz/tmp/` (zmiana w kodzie ma oblać test scenariusza). `NIEZGODNE` = popraw deltę
   albo usuń scenariusz i powtórz. Werdykt zapisz w `stan.md`. Potem tura `recenzentka-jakosci` na diffie testów
   i delcie: testy, które nie mogą oblać; nazwy z kodu w specyfikacji.
8. Sprawdź: `masz check --base <cel> --junit <raport>`, `openspec validate <id> --strict`,
   `git diff --name-only <cel>...HEAD` nie zawiera plików z `[trace] code`. Push, draft PR.
9. Zakończ kartą akceptacji (jeden ekran: liczba wymagań i scenariuszy wg pochodzenia, werdykt weryfikatorki
   i wynik mutacji, trzy scenariusze do przeczytania, luki, pytania D2 z defaultami) i pytaniem `[D3]` o akceptację
   jako opis stanu zastanego: „tak system działa dziś”, nie „tak ma działać”. Akceptację zapisuje orkiestratorka
   poza sesją etapu: `masz akceptuj <id> --etap spec --kto <imię> --dowod "<ID wiadomości>: „<cytat>”,
   <RRRR-MM-DD>"` (ADR 0006); sesja etapu nigdy (hak H1, `MASZ_SESJA_ETAPU`).
10. Po akceptacji (osobne wywołanie albo orkiestratorka): `openspec archive <id> --yes`, sprawdź linie `**ID**:`,
    `**Status**:` i `**Pochodzenie**:` w `openspec/specs/`, `## Purpose` bez tekstu zastępczego (L5), stan
    `opisana` w `.masz/zdolnosci.toml`, ponownie `masz check`. PR klasy K1 z kartą akceptacji w opisie; scala
    orkiestratorka po zielonym CI (ADR 0011).

Format `.masz/zdolnosci.toml` (miara, nie bramka; materiał pod diagram komponentów):

```toml
[[zdolnosc]]
nazwa = "search"                     # kebab-case, po angielsku
prefiks = "SRC"                      # proponowany, wolny w masz stan
stan = "nieopisana"                  # opisana | nieopisana | poza-zakresem
kod = ["src/app/search.py"]
testy = ["tests/test_search.py"]
linie = 42
testow = 7
ze_znacznikiem = 0
zalezy_od = ["manifest"]             # inne zdolności tego repo
zewnetrzne = []                      # systemy i usługi poza repo (z kodu, nie z domysłu)
wyzwalacze_k3 = []                   # widoczne w kodzie (ADR 0007)
powod = ""                           # przy nieopisana / poza-zakresem
```
