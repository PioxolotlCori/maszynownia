---
description: Wywiad (albo brief) o zmianie zachowania, potem proposal.md i delta specyfikacji OpenSpec z identyfikatorami (agentka analityczka w turze) oraz stan.md; kończy pytaniem D3 o akceptację
argument-hint: <opis zmiany albo ścieżka do briefu>
---

# Zmiana: wywiad, propozycja, delta

Zmiana do opisania: $ARGUMENTS

Komendę prowadzi główna sesja: wywiad to rozmowa z człowiekiem, a podagent z człowiekiem nie rozmawia. Pliki
propozycji i delty pisze agentka `analityczka` w świeżym kontekście, w turze (ADR 0008 i ADR 0012 maszynowni);
główna sesja przekazuje jej brief i odpowiedzi, a jej pytania zadaje człowiekowi.

`masz` to polecenie z pluginu (Claude Code dodaje `bin/` pluginu do PATH powłoki agenta); bez niego
`uvx --from git+https://github.com/PioxolotlHermes/maszynownia@<sha> masz` z tym samym sha co w CI repo albo
przypięta kopia przez `uv run --project <kopia>` z `UV_PROJECT_ENVIRONMENT=.masz/tmp/venv` (README maszynowni).

Pytania do człowieka podają klasę decyzji wg ADR 0009 maszynowni: `[D2, default: <co zrobię>, termin: <kiedy>]`
albo `[D3]`. Decyzje D1 (np. klasa ryzyka z wyzwalaczy, identyfikator zmiany, prefiks) podejmujesz sama i zapisujesz
w `proposal.md` albo `stan.md`.

1. Przeczytaj `openspec/config.yaml`, `.masz/config.toml`, specyfikacje dotkniętych zdolności w `openspec/specs/` i ADR
   w `docs/adr/`. Uruchom `masz stan`, żeby zobaczyć otwarte zmiany i zajęte identyfikatory (a z nich prefiksy).
   - Pierwsza zmiana w repo (brak `openspec/changes/archive/` i innych otwartych zmian): jeśli `standard.toml` repo
     ma lint markdown z regułą „pierwszy nagłówek to H1” (R11), a jego `[markdown] skip` nie obejmuje delt, delta
     nie przejdzie bramki. Zgłoś to człowiekowi jako osobną zmianę bramek, pytanie `[D3]` o zgodę na jej scalenie (K3
     „bramki”; D1, gdy `[klasy] agent_scala_k3` zawiera `bramki`, fragment
     `${CLAUDE_PLUGIN_ROOT}/templates/standard.toml-snippet`) do scalenia przed PR tej zmiany. Nie dopisuj
     wyłączenia w PR zmiany zachowania.
2. Ustalenie zakresu. Jeśli argument to brief albo zlecenie (tekst lub plik), najpierw wypisz z niego odpowiedzi na
   pytania wywiadu: problem, kogo dotyczy, co się zmienia, poza zakresem, ryzyko (wyzwalacze klasy), jak sprawdzimy.
   - Pytania, na które brief odpowiada, pomiń; odpowiedzi zapisz jako założenia w `proposal.md` (sekcja
     „Założenia z briefu”, każde ze źródłem: cytat albo miejsce w briefie).
   - O resztę pytaj po jednym pytaniu, z klasą i rekomendowaną odpowiedzią. Pytanie wywiadu to zwykle D2: default
     = rekomendacja, termin = akceptacja specyfikacji (kto akceptuje propozycję z zapisanym defaultem, akceptuje
     default). D3 tylko wtedy, gdy żadna odpowiedź nie jest bezpieczna bez człowieka. Jeśli człowiek nie jest
     dostępny albo nie zna odpowiedzi, pytanie idzie do tabeli „Pytania otwarte” z klasą, rekomendacją (default
     przy D2), terminem i polem „co blokuje” (ID wymagania).
   - Zakończ podsumowaniem w 6 liniach: problem, kogo dotyczy, co się zmienia, poza zakresem, ryzyko, jak sprawdzimy.
     W trybie interaktywnym zapytaj `[D2, default: idę dalej, termin: akceptacja specyfikacji]`; w trybie z briefu
     idź dalej od razu, a potwierdzeniem jest akceptacja w kroku 6.
   - Spec przy dotknięciu (ADR 0013): jeśli zmiana zmienia zachowanie zdolności, która nie ma specyfikacji
     w `openspec/specs/`, a ma kod i testy, zatrzymaj się i powiedz, że najpierw trzeba ją opisać
     (`/maszynownia:opisz <zdolność>`, osobny PR K1 z akceptacją jako stan zastany); potem ta zmiana dostaje
     `MODIFIED`. Zdolność bez testów albo całkiem nowa: idź dalej z `ADDED`.
3. Klasa ryzyka wg ADR 0007 maszynowni (`${CLAUDE_PLUGIN_ROOT}/docs/adr/0007-klasy-ryzyka.md`): sprawdź
   wyzwalacze K2 i K3 (sekrety, sieć, uprawnienia, dane użytkownika, migracje, CI i wdrożenie).
   Zmiana bez zmiany zachowania (K1) nie potrzebuje tej komendy - powiedz to i skończ.
4. Zmiana w `openspec/changes/<id>/` (id: krótki slug po angielsku, np. `add-logout`). Zacommituj zmiany głównej
   sesji (tura zaczyna się od czystego drzewa), otwórz turę
   `masz tura start --rola analityczka --zmiana <id> --zakres 'openspec/changes/<id>/**'
   --narzedzia Read,Grep,Glob,Edit,Write,Bash --wynik "proposal.md i delta <zdolność>"` i uruchom agentkę
   `analityczka` z briefem albo odpowiedziami z wywiadu, klasą z kroku 3, zajętymi ID i prefiksami oraz zleceniem
   tury. Potem `masz tura zamknij -m "docs(<id>): proposal and delta"`; pytania z jej raportu, na które człowiek
   może odpowiedzieć teraz, zadaj mu (krok 2) i uruchom ją ponownie w nowej turze. Pliki mają mieć:
   - `proposal.md`: Why, What Changes, Capabilities, Impact; do tego podsumowanie z kroku 2, założenia z briefu
     (jeśli były), „Klasa zmiany” (klasa, spełnione wyzwalacze, co podniosłoby klasę), poza zakresem (z powodem),
     „Pytania otwarte” jako tabela `| Pytanie | Klasa | Rekomendacja (default D2) | Termin | Co blokuje |`.
   - `specs/<zdolność>/spec.md`: wyłącznie delta (`## ADDED|MODIFIED|REMOVED Requirements`). Każde wymaganie ma pod
     nagłówkiem linię `**ID**: PREFIKS-NNN` (nowe: następny wolny numer; `MODIFIED` powtarza dotychczasowy ID i cały
     blok ze scenariuszami). Treść z `MUST`/`SHALL`, scenariusze `#### Scenario: PREFIKS-NNN.n Nazwa` z krokami
     `**GIVEN**`/`**WHEN**`/`**THEN**`. Przypadki brzegowe to osobne scenariusze. Testów jeszcze nie ma: powiązanie
     scenariusz -> test powstaje w budowie jako znacznik `spec: ID` w teście.
   - Prefiks nowej zdolności: 3 wielkie litery od jej nazwy (np. `repo-specs` -> `RSP`), nieużywane przez żadną inną
     zdolność w `openspec/specs/` ani w otwartych zmianach (`masz stan`); istniejąca zdolność zachowuje swój prefiks.
     `masz check` (U1) odrzuca prefiks dwóch zdolności.
   - `stan.md` pisze główna sesja po turze analityczki, z szablonu
     `${CLAUDE_PLUGIN_ROOT}/templates/change/stan.md` (katalog pluginu): etap propozycji, klasa, zajęte ID
     i prefiks, następny krok; commit.
   - Tryb zastępczy bez agentek pluginu (`--add-dir` zamiast `--plugin-dir`): pliki propozycji pisze główna sesja
     sama i zapisuje to w `stan.md`.
5. Sprawdź: `masz check --base origin/master --local` (U1 musi być zielone; `--local` pomija U4 bez raportu JUnit,
   nigdy w CI) oraz `openspec validate <id> --strict`, jeśli OpenSpec CLI jest dostępne.
6. Zakończ pytaniem `[D3]` o akceptację specyfikacji (bez jawnej odpowiedzi nie ma planu ani budowy): wymagania
   jako `ID + zdanie + liczba scenariuszy`, poza zakresem, pytania otwarte, które blokują akceptację. Akceptację
   daje właściciel odpowiedzią w kanale rozmowy; zapisuje ją orkiestratorka (albo człowiek we własnej powłoce) poza
   sesją etapu: `masz akceptuj <id> --etap spec --kto <imię> --dowod "<ID wiadomości>: „<cytat>”, <RRRR-MM-DD>"`
   (ADR 0006). Sesja etapu nigdy nie akceptuje: hak H1 odmówi, a `masz akceptuj` odmawia przy ustawionej zmiennej
   `MASZ_SESJA_ETAPU`. Odpowiedzi na pytania otwarte ani scalenie PR nie są akceptacją.
