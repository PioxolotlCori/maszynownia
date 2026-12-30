---
description: Wywiad (albo brief) o zmianie zachowania, potem proposal.md i delta specyfikacji OpenSpec z identyfikatorami (agentka analityczka) oraz stan.md; mała zmiana ma też tasks.md i jedno przyjęcie bez planu; kończy przyjęciem specyfikacji (recenzja na innym modelu niż autorka, przy Z3 recenzja bezpieczeństwa; produkcja klienta - pytanie D3)
argument-hint: <opis zmiany albo ścieżka do briefu>
---

# Zmiana: wywiad, propozycja, delta

Zmiana do opisania: $ARGUMENTS

Komendę prowadzi główna sesja: wywiad to rozmowa z człowiekiem, a podagent z człowiekiem nie rozmawia. Pliki
propozycji i delty pisze agentka `analityczka` w świeżym kontekście (ADR 0012 maszynowni);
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

## Wybór drogi (ADR 0019 maszynowni)

Przed pisaniem plików zdecyduj (D1), czy zmiana jest mała. Mała jest tylko, gdy spełnia wszystko: klasa Z2 (albo Z1;
każdy wyzwalacz Z3 = droga pełna), najwyżej 8 scenariuszy w delcie (`MODIFIED` liczy się z całym blokiem) i delta bez
`REMOVED` i `RENAMED`. Wątpliwość = droga pełna; `masz akceptuj` i `masz check` (U5) pilnują warunków.

Mała zmiana idzie przez kroki 1-5 z tymi różnicami, a zamiast kroku 6 ma „jedno przyjęcie”:

- `proposal.md` powstaje z szablonu `${CLAUDE_PLUGIN_ROOT}/templates/change/mala.md` (do 25 linii): po co, co się
  zmienia, poza zakresem, dokładnie `**Tryb**: mała`, jedna linia `**Klasa**: Z2` (albo `Z1`), `Autorka:`,
  `**Właściciel**:` i `**Podgląd**:` (krok 2).
  Sekcji z kroku 4 nie dodajesz, linii zaczynającej się od `Klasa:` nie powtarzasz.
- `tasks.md` (pola wyboru z identyfikatorami scenariuszy, jak w komendzie `plan` krok 4) powstaje razem z deltą.
  Bez `design.md`, `stan.md`, komendy `plan` i retrospektywy.
- Jedno przyjęcie specyfikacji i planu po recenzji na innym modelu niż autorka:
  `masz akceptuj <id> --kto <dostawca/model> --dowod "<wynik, data, uwagi>"` (bez `--etap`; zapisuje oba wpisy
  albo żaden; `--wycofaj` usuwa oba). Potem od razu `buduj`.
- Zmiana przestała być mała (Z3, więcej scenariuszy, usunięcie wymagania): wycofaj przyjęcie, usuń linię
  `**Tryb**: mała` i idź drogą pełną. Recenzentka może tego zażądać, np. gdy jedną zmianę pocięto na kilka.

## Kroki

1. Przeczytaj `openspec/config.yaml`, `.masz/config.toml`, specyfikacje dotkniętych zdolności w `openspec/specs/` i ADR
   w `docs/adr/`. Uruchom `masz stan`, żeby zobaczyć otwarte zmiany i zajęte identyfikatory (a z nich prefiksy).
   - Pierwsza zmiana w repo (brak `openspec/changes/archive/` i innych otwartych zmian): jeśli `standard.toml` repo
     ma lint markdown z regułą „pierwszy nagłówek musi być pierwszego poziomu” (R11), a jego `[markdown] skip` nie obejmuje delt, delta
     nie przejdzie bramki. Zrób osobną zmianę bramek ścieżką krótką (Z3: wąsko luzuje lint, fragment
     `${CLAUDE_PLUGIN_ROOT}/templates/standard.toml-snippet`; powód, ryzyko i wyzwalacz powrotu w opisie PR, recenzja
     bezpieczeństwa na innym modelu, ADR 0019) do scalenia przed PR tej zmiany. Nie dopisuj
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
   - Pytanie do właściciela przed budową (ADR 0020): wybierz założenia, od których zależy, co w ogóle powstanie (sprzęt,
     odbiorca, format wyniku, rzecz droga do odwrócenia), i zadaj je jedną krótką wiadomością: najwyżej trzy pytania, każde
     z rekomendacją. Założenia ze starej wersji programu sprawdź tak samo: to, że funkcja była, nie znaczy, że jest potrzebna.
     W `proposal.md` zapisz dokładnie jedną linię `**Właściciel**: zapytano <RRRR-MM-DD>: <pytanie - odpowiedź>` albo
     `**Właściciel**: bez pytań: <gdzie brief to rozstrzyga>`. Bez odpowiedzi rób części, które od niej nie zależą, a gdy takich nie ma,
     idź za rekomendacją i wpisz „bez odpowiedzi, przyjęto ...”.
   - Zmiana, którą właściciel zobaczy na ekranie: `**Podgląd**: po zadaniu 1.<n>` (zadanie z pierwszego kroku planu), inaczej
     `**Podgląd**: nie dotyczy: <powód>`.
   - Ponad 30 scenariuszy w delcie: podziel na mniejsze zmiany, każda osobno używalna i sprawdzona ręcznie przed zamknięciem.
     Gdy się nie da: linia `**Podział**: <powód>`. `masz akceptuj` pilnuje tych linii.
   - Zakończ podsumowaniem w 6 liniach: problem, kogo dotyczy, co się zmienia, poza zakresem, ryzyko, jak sprawdzimy.
     Idź dalej od razu (D1); potwierdzeniem jest przyjęcie specyfikacji w kroku 6.
   - Zdolność, która nie ma specyfikacji w `openspec/specs/`, dostaje w delcie `ADDED` dla zachowania, którego
     dotyczy zmiana.
3. Klasa wg ADR 0014 maszynowni (`${CLAUDE_PLUGIN_ROOT}/docs/adr/0014-samodzielnosc-i-klasy-z.md`): sprawdź
   wyzwalacze Z2 (zmiana zachowania, zależność, sieć, dane osobowe, migracja schematu, CI i wdrożenie bez
   luzowania) i Z3 (sekrety, migracja danych, produkcja klienta, uprawnienia, osłabienie kontroli). Wątpliwość =
   wyższa klasa. Zmiana bez zmiany zachowania nie potrzebuje tej komendy - powiedz to i skończ: Z1 to zwykły PR,
   a Z2 albo Z3 bez zmiany zachowania (np. podbita zależność, zmiana CI lub wdrożenia, poluzowanie bramki) idzie
   ścieżką krótką z ADR 0014: mały PR od gałęzi docelowej z klasą, wyzwalaczami i oceną „zaostrza, zmienia czy
   luzuje” w opisie, recenzja całego diffu na innym modelu niż autorka, scalenie wg klasy (`zamknij`, krok 9).
4. Zmiana w `openspec/changes/<id>/` (id: krótki slug po angielsku, np. `add-logout`). Zacommituj zmiany głównej
   sesji i uruchom agentkę `analityczka` z briefem albo odpowiedziami z wywiadu, klasą z kroku 3 oraz zajętymi ID
   i prefiksami; agentka pisze pliki i sama je commituje. Pytania z jej raportu, na które człowiek może odpowiedzieć
   teraz, zadaj mu (krok 2) i uruchom ją ponownie. Pliki mają mieć:
   - `proposal.md`: Why, What Changes, Capabilities, Impact; linie `**Właściciel**:` i `**Podgląd**:` z kroku 2; do tego podsumowanie z kroku 2, założenia z briefu
     (jeśli były), „Założenia” (odpowiedzi D1 na pytania bez odpowiedzi, każda z powodem), „Klasa zmiany” (pierwsza linia sekcji
     dokładnie `**Klasa**: Z2` albo `**Klasa**: Z3`; dalej klasa,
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
   - `stan.md` pisze główna sesja po raporcie analityczki, z szablonu
     `${CLAUDE_PLUGIN_ROOT}/templates/change/stan.md` (katalog pluginu): autorka (linia `Autorka: <dostawca>/<model>`
     z modelem, który pisał propozycję; bez niej `masz akceptuj` odmawia), etap propozycji, klasa, zajęte ID i prefiks,
     następny krok; commit.
   - Tryb zastępczy bez agentek pluginu (`--add-dir` zamiast `--plugin-dir`): pliki propozycji pisze główna sesja
     sama i zapisuje to w `stan.md`.
5. Sprawdź: `masz check --base --local` (U1 musi być zielone; `--local` pomija U4 bez raportu JUnit,
   nigdy w CI) oraz `openspec validate <id> --strict`, jeśli OpenSpec CLI jest dostępne.
6. Zmiana pełna: zakończ przyjęciem specyfikacji wg klasy (ADR 0006 i 0014 maszynowni); bez niego nie ma planu ani budowy.
   Podsumowanie: wymagania jako `ID + zdanie + liczba scenariuszy`, założenia, poza zakresem, pytania otwarte D3.
   - Z2 i Z3: sesja kończy się prośbą do orkiestratorki o recenzję specyfikacji na innym modelu niż autorka (osobna
     sesja, tylko do odczytu, model podany wprost; inny dostawca, dopóki jest jego limit; jego brak niczego nie wstrzymuje, ADR 0021). Przy
     zastrzeżeniach poprawiasz pliki i prosisz o ponowną recenzję. Po przyjęciu orkiestratorka zapisuje
     `masz akceptuj <id> --etap spec --kto <dostawca/model> --dowod "<wynik, data, uwagi>"`. Notatka to zwykły tekst.
     `masz` odmawia, gdy `--kto` to model z linii `Autorka:` (także zapisany inaczej), gdy tej linii nie ma albo gdy przy Z3 brak wyniku
     recenzji bezpieczeństwa.
     Ponowne przyjęcie zmienionej specyfikacji usuwa przyjęcie planu: plan trzeba przyjąć jeszcze raz.
   - Z3: ta sama recenzja jest recenzją bezpieczeństwa (co sprawdziła wobec każdego wyzwalacza). W `--dowod` dopisz
     `; bezpieczeństwo: <co sprawdzono i wynik>`; bez tego, albo bez czytelnej linii `**Klasa**`, `masz akceptuj` odmawia. O przyjęcie właściciela nie pytasz.
   - Zmiana z produkcją klienta (wyzwalacz Z3 „produkcja klienta i jej zapas”): pytanie `[D3]` o przyjęcie
     specyfikacji; właściciel odpowiada w kanale rozmowy, orkiestratorka zapisuje
     `masz akceptuj <id> --etap spec --kto <imię> --dowod "<ID wiadomości>: „<cytat>”, <RRRR-MM-DD>; bezpieczeństwo: <wynik recenzji>"`.
   Przyjęcie zapisuje orkiestratorka (albo człowiek), nie sesja, która pisała specyfikację. Odpowiedzi na pytania otwarte ani scalenie PR nie są przyjęciem specyfikacji.
