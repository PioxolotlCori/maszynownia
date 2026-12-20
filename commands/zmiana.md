---
description: Wywiad (albo brief) o zmianie zachowania, potem proposal.md i delta specyfikacji OpenSpec z identyfikatorami (agentka analityczka w turze) oraz stan.md; kończy przyjęciem specyfikacji (werdykt recenzentki innego dostawcy, przy Z3 z recenzją bezpieczeństwa; produkcja klienta - pytanie D3)
argument-hint: <opis zmiany albo ścieżka do briefu>
---

# Zmiana: wywiad, propozycja, delta

Zmiana do opisania: $ARGUMENTS

Komendę prowadzi główna sesja: wywiad to rozmowa z człowiekiem, a podagent z człowiekiem nie rozmawia. Pliki
propozycji i delty pisze agentka `analityczka` w świeżym kontekście, w turze (ADR 0008 i ADR 0012 maszynowni);
główna sesja przekazuje jej brief i odpowiedzi, a jej pytania zadaje człowiekowi.

`masz` to polecenie z pluginu (Claude Code dodaje `bin/` pluginu do PATH powłoki agenta); bez niego
`uvx --from git+https://github.com/PioxolotlCori/maszynownia@<sha> masz` z tym samym sha co w CI repo albo
przypięta kopia przez `uv run --project <kopia>` z `UV_PROJECT_ENVIRONMENT=.masz/tmp/venv` (README maszynowni).

Klasy zmian Z1-Z3 i decyzji D1/D3 wg ADR 0014 i 0009 maszynowni. Decyzje D1 (klasa z wyzwalaczy, identyfikator
zmiany, prefiks, odpowiedź na pytanie bez odpowiedzi) podejmujesz sama i zapisujesz w `proposal.md` albo `stan.md`.
Do człowieka idą tylko pytania `[D3]` (ADR 0017): produkcja klienta, krok, którego agentka nie może zrobić (wartość
sekretu, konto właściciela, polecenie administratora; pytanie tylko o ten krok), sprzeczność bez zapisanej decyzji,
czerwony test spoza listy znanych błędów lokalnych w README repo, zmiana reguł procesu. Sam wyzwalacz Z3 nie jest
pytaniem do człowieka.

1. Przeczytaj `openspec/config.yaml`, `.masz/config.toml`, specyfikacje dotkniętych zdolności w `openspec/specs/` i ADR
   w `docs/adr/`. Uruchom `masz stan`, żeby zobaczyć otwarte zmiany i zajęte identyfikatory (a z nich prefiksy).
   - Pierwsza zmiana w repo (brak `openspec/changes/archive/` i innych otwartych zmian): jeśli `standard.toml` repo
     ma lint markdown z regułą „pierwszy nagłówek to H1” (R11), a jego `[markdown] skip` nie obejmuje delt, delta
     nie przejdzie bramki. Zrób osobną zmianę bramek ścieżką krótką (Z3: wąsko luzuje lint, fragment
     `${CLAUDE_PLUGIN_ROOT}/templates/standard.toml-snippet`; powód, ryzyko i wyzwalacz powrotu w opisie PR, recenzja
     bezpieczeństwa innego dostawcy, ADR 0017) do scalenia przed PR tej zmiany. Nie dopisuj
     wyłączenia w PR zmiany zachowania.
2. Ustalenie zakresu. Jeśli argument to brief albo zlecenie (tekst lub plik), najpierw wypisz z niego odpowiedzi na
   pytania wywiadu: problem, kogo dotyczy, co się zmienia, poza zakresem, ryzyko (wyzwalacze klasy), jak sprawdzimy.
   - Pytania, na które brief odpowiada, pomiń; odpowiedzi zapisz jako założenia w `proposal.md` (sekcja
     „Założenia z briefu”, każde ze źródłem: cytat albo miejsce w briefie).
   - O resztę w trybie interaktywnym pytaj po jednym pytaniu, z rekomendowaną odpowiedzią. Pytanie bez odpowiedzi
     (człowiek niedostępny, brief milczy) rozstrzygasz sama (D1): rekomendacja trafia do sekcji „Założenia”
     w `proposal.md` z powodem, a recenzentka widzi ją przy przyjęciu. `[D3]` tylko wtedy, gdy żadna odpowiedź
     nie jest bezpieczna bez człowieka (produkcja klienta albo krok, którego agentka nie może zrobić); takie pytanie idzie do tabeli „Pytania otwarte” z polem
     „co blokuje” (ID wymagania).
   - Zakończ podsumowaniem w 6 liniach: problem, kogo dotyczy, co się zmienia, poza zakresem, ryzyko, jak sprawdzimy.
     Idź dalej od razu (D1); potwierdzeniem jest przyjęcie specyfikacji w kroku 6.
   - Spec przy dotknięciu (ADR 0013): jeśli zmiana zmienia zachowanie zdolności, która nie ma specyfikacji
     w `openspec/specs/`, a ma kod i testy, zatrzymaj się i powiedz, że najpierw trzeba ją opisać
     (`/maszynownia:opisz <zdolność>`, osobny PR Z1 z przyjęciem jako stan zastany); potem ta zmiana dostaje
     `MODIFIED`. Zdolność bez testów albo całkiem nowa: idź dalej z `ADDED`.
3. Klasa wg ADR 0014 maszynowni (`${CLAUDE_PLUGIN_ROOT}/docs/adr/0014-samodzielnosc-i-klasy-z.md`): sprawdź
   wyzwalacze Z2 (zmiana zachowania, zależność, sieć, dane osobowe, migracja schematu, CI i wdrożenie bez
   luzowania) i Z3 (sekrety, migracja danych, produkcja klienta, uprawnienia, osłabienie kontroli). Wątpliwość =
   wyższa klasa. Zmiana bez zmiany zachowania nie potrzebuje tej komendy - powiedz to i skończ: Z1 to zwykły PR,
   a Z2 albo Z3 bez zmiany zachowania (np. podbita zależność, zmiana CI lub wdrożenia, poluzowanie bramki) idzie
   ścieżką krótką z ADR 0014: mały PR od gałęzi docelowej z klasą, wyzwalaczami i oceną „zaostrza, zmienia czy
   luzuje” w opisie, recenzja całego diffu przez innego dostawcę, scalenie wg klasy (`zamknij`, krok 9).
4. Zmiana w `openspec/changes/<id>/` (id: krótki slug po angielsku, np. `add-logout`). Zacommituj zmiany głównej
   sesji (tura zaczyna się od czystego drzewa), otwórz turę
   `masz tura start --rola analityczka --zmiana <id> --zakres 'openspec/changes/<id>/**'
   --narzedzia Read,Grep,Glob,Edit,Write,Bash --wynik "proposal.md i delta <zdolność>"` i uruchom agentkę
   `analityczka` z briefem albo odpowiedziami z wywiadu, klasą z kroku 3, zajętymi ID i prefiksami oraz zleceniem
   tury. Potem `masz tura zamknij -m "docs(<id>): proposal and delta"`; pytania z jej raportu, na które człowiek
   może odpowiedzieć teraz, zadaj mu (krok 2) i uruchom ją ponownie w nowej turze. Pliki mają mieć:
   - `proposal.md`: Why, What Changes, Capabilities, Impact; do tego podsumowanie z kroku 2, założenia z briefu
     (jeśli były), „Założenia” (odpowiedzi D1 na pytania bez odpowiedzi, każda z powodem), „Klasa zmiany” (pierwsza linia sekcji
     dokładnie `**Klasa**: Z2` albo `**Klasa**: Z3` - czyta ją `masz` (N4: przy Z3 werdykt musi mieć recenzję bezpieczeństwa); dalej klasa,
     spełnione wyzwalacze, przy pliku bramki ocena „zaostrza, zmienia czy luzuje”, co podniosłoby klasę), poza
     zakresem (z powodem), „Pytania otwarte” (tylko D3) jako tabela `| Pytanie | Rekomendacja | Co blokuje |`.
   - `specs/<zdolność>/spec.md`: wyłącznie delta (`## ADDED|MODIFIED|REMOVED Requirements`). Każde wymaganie ma pod
     nagłówkiem linię `**ID**: PREFIKS-NNN` (nowe: następny wolny numer; `MODIFIED` powtarza dotychczasowy ID i cały
     blok ze scenariuszami). Treść z `MUST`/`SHALL`, scenariusze `#### Scenario: PREFIKS-NNN.n Nazwa` z krokami
     `**GIVEN**`/`**WHEN**`/`**THEN**`. Przypadki brzegowe to osobne scenariusze. Testów jeszcze nie ma: powiązanie
     scenariusz -> test powstaje w budowie jako znacznik `spec: ID` w teście.
   - Prefiks nowej zdolności: 3 wielkie litery od jej nazwy (np. `repo-specs` -> `RSP`), nieużywane przez żadną inną
     zdolność w `openspec/specs/` ani w otwartych zmianach (`masz stan`); istniejąca zdolność zachowuje swój prefiks.
     `masz check` (U1) odrzuca prefiks dwóch zdolności.
   - `stan.md` pisze główna sesja po turze analityczki, z szablonu
     `${CLAUDE_PLUGIN_ROOT}/templates/change/stan.md` (katalog pluginu): autorka (dostawca i model, np.
     `anthropic/<model>`), etap propozycji, klasa, zajęte ID i prefiks, następny krok; commit.
   - Tryb zastępczy bez agentek pluginu (`--add-dir` zamiast `--plugin-dir`): pliki propozycji pisze główna sesja
     sama i zapisuje to w `stan.md`.
5. Sprawdź: `masz check --base --local` (U1 musi być zielone; `--local` pomija U4 bez raportu JUnit,
   nigdy w CI) oraz `openspec validate <id> --strict`, jeśli OpenSpec CLI jest dostępne.
6. Zakończ przyjęciem specyfikacji wg klasy (ADR 0006 i 0014 maszynowni); bez niego nie ma planu ani budowy.
   Podsumowanie: wymagania jako `ID + zdanie + liczba scenariuszy`, założenia, poza zakresem, pytania otwarte D3.
   - Z2 i Z3: sesja kończy się prośbą do orkiestratorki o werdykt recenzentki innego dostawcy niż autorka (osobna sesja,
     tylko do odczytu, model podany wprost). Werdykt leży w `openspec/changes/<id>/werdykt-spec.md` (dostawca,
     model, data, autorka, sumy sha256 propozycji i delt, `PRZYJMUJĘ` albo `ZASTRZEŻENIA` z listą). Przy
     zastrzeżeniach poprawiasz pliki w nowej turze i prosisz o nowy werdykt. Po `PRZYJMUJĘ` orkiestratorka zapisuje
     `masz akceptuj <id> --etap spec --kto <dostawca/model> --dowod werdykt-spec.md`.
     Gdy innego dostawcy nie ma (błąd narzędzia, limit), przy Z2 recenzja zastępcza wg [ADR 0015](../docs/adr/0015-recenzja-zastepcza.md):
     dostawca autorki innym modelem w świeżej sesji, pola `niezaleznosc` i `proba` w werdykcie, linia w
     `.masz/zalegle-recenzje.md`.
   - Z3 dodatkowo (ADR 0017): recenzentka robi też recenzję bezpieczeństwa, a werdykt ma w nagłówku
     `- bezpieczenstwo: PRZYJMUJĘ` i sekcję `## Bezpieczeństwo` z co najmniej jednym punktem listy z treścią (co
     sprawdziła; kompletność względem wyzwalaczy ocenia recenzja); bez nich `masz akceptuj` odmawia. Recenzji
     zastępczej przy Z3 nie ma: bez innego dostawcy zmiana czeka. Właściciela nie pytasz.
   - Zmiana z produkcją klienta (wyzwalacz Z3 „produkcja klienta i jej zapas”): pytanie `[D3]` o przyjęcie
     specyfikacji; właściciel odpowiada w kanale rozmowy, orkiestratorka zapisuje
     `masz akceptuj <id> --etap spec --kto <imię> --dowod "<ID wiadomości>: „<cytat>”, <RRRR-MM-DD>"`.
   Zapis zawsze poza sesją etapu: hak H1 odmówi, a `masz akceptuj` odmawia przy ustawionej zmiennej
   `MASZ_SESJA_ETAPU`. Odpowiedzi na pytania otwarte ani scalenie PR nie są przyjęciem specyfikacji.
