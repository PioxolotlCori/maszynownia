---
status: amended by ADR-0014, ADR-0017, ADR-0019
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check U5; masz akceptuj (dowód, odmowa w sesji etapu); haki H1, H2 (masz hook pre-tool-use)
---

# ADR 0006: Akceptacja specyfikacji i planu - `akceptacja.yaml`, `masz akceptuj`, haki H1 i H2

Zmieniony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
dowód jest notatką, haki H1 i H2 oraz `MASZ_SESJA_ETAPU` znikają; sumy i dwa przyjęcia pełnej zmiany zostają.

Zmieniony przez [ADR 0017](0017-z3-przyjmuje-agentka.md) (2026-12-20): werdykt recenzentki przyjmuje także Z3, gdy ma
recenzję bezpieczeństwa; wiadomość właściciela jako dowód zostaje przy produkcji klienta (i jest dalej przyjmowana
przy każdej klasie).

Zmieniony przez [ADR 0014](0014-samodzielnosc-i-klasy-z.md) (2026-12-18): specyfikację i plan zmian Z1/Z2 przyjmuje
recenzentka innego dostawcy niż autorka, a dowodem jest jej werdykt w katalogu zmiany (`werdykt-spec.md`,
`werdykt-plan.md`); właściciel odpowiada `[D3]` tylko przy Z3. Plan nie jest już decyzją D2 z terminem.
`--dowod` przyjmuje teraz dwie postacie: `werdykt-<etap>.md` (plik istnieje, decyzja `PRZYJMUJĘ`, sumy równe
bieżącym) albo wiadomość, cytat i datę (Z3). Pliki werdyktu chronią przed sesją etapu haki H1 (polecenia powłoki i git)
i H2 (narzędzia edycji) oraz zakres tur; nazwy chronione porównywane bez względu na wielkość liter. Łatka napisana
gdzie indziej i nałożona bez nazwy pliku zostaje poza hakami: to sygnał, nie zabezpieczenie (niżej), łapie ją
przegląd i diff PR. Format
`akceptacja.yaml`, sumy i odmowa w sesji etapu bez zmian; U5 zmieni się w kroku N4 (dostawca werdyktu inny niż
autorka przy Z1/Z2). Poniżej „właściciel” przy Z1/Z2 czytaj „recenzentka innego dostawcy”.

Poprawiony 2026-12-17 decyzją właściciela repo (kanał rozmowy, wiadomość 1582896817035550832, odpowiedź „1a” na
pytanie „Czym ma być akceptacja specyfikacji?”): akceptacja to decyzja właściciela w rozmowie, a `akceptacja.yaml`
jest jej zapisem z dowodem, nie blokadą. Zapis robi orkiestratorka (agent, który uruchamia etapy i rozmawia
z właścicielem) poza sesją etapu; sesja etapu nie akceptuje nigdy; scalenie PR nie jest akceptacją. Przy K2 plan
jest decyzją D2 z defaultem ([ADR 0009](0009-klasy-decyzji.md)). Poprzednia wersja zakładała, że `masz akceptuj`
uruchamia człowiek we własnej powłoce; w praktyce pilota zapis zawsze robiła orkiestratorka.

## Context and Problem Statement

OpenSpec nie ma bramek akceptacji człowieka. Zmiana zachowania ma być budowana dopiero po zaakceptowaniu
specyfikacji (a przy K3 także planu), a po akceptacji nie może się po cichu zmienić. Właściciel tylko odpowiada na
pytania w kanale rozmowy ([ADR 0011](0011-zgoda-i-scalanie.md)). Jak zapisać akceptację, kto ją zapisuje i co
pilnuje, że zaakceptowane pliki są tymi, które zbudowano?

## Decision Drivers

- Akceptuje właściciel odpowiedzią w rozmowie; sesja, która napisała specyfikację albo plan, nie zapisuje ich
  akceptacji.
- Zapis z dowodem (wiadomość, cytat, data), sprawdzalny w CI bez dostępu do kanału, w którym padła zgoda.
- Cicha zmiana specyfikacji albo planu po akceptacji jest wykrywana.
- Odhaczanie zadań w trakcie budowy nie unieważnia planu.
- Bez zależności runtime ([ADR 0003](0003-przenosnosc.md)).

## Considered Options

- `akceptacja.yaml` w katalogu zmiany z sumami sha256, zapisywany poleceniem `masz akceptuj`.
- Etykieta lub zatwierdzenie PR na platformie git.
- Podpisany commit lub tag akceptujący.

## Decision Outcome

Wybrana opcja: `akceptacja.yaml` z sumami, bo leży przy zmianie, archiwizuje się razem z nią
([ADR 0004](0004-format-specyfikacji.md), hipoteza 3) i jest sprawdzalny tym samym `masz check` lokalnie i w CI.

Format (stały podzbiór YAML: wcięcia 0/2/4, wartości jako napisy JSON; czytany bez biblioteki YAML):

```yaml
spec:
  kto: "Piotr"
  kiedy: "2026-12-14T10:00:00+00:00"
  dowod: "https://... albo cytat zgody"
  sha256:
    "proposal.md": "<sha256>"
    "specs/uprawnienia/spec.md": "<sha256>"
plan:
  kto: ...
  sha256:
    "design.md": "<sha256>"
    "tasks.md": "<sha256>"
```

- Wpis `spec` obejmuje `proposal.md` i wszystkie delty `specs/**/spec.md`; wpis `plan` obejmuje `design.md`
  (jeśli jest) i `tasks.md`. Sumy liczone po ujednoliceniu końców linii; w `tasks.md` odhaczone pola `- [x]` liczą
  się jak `- [ ]`, więc postęp nie zmienia sumy.
- `masz akceptuj <id> --etap spec|plan --kto <imię> --dowod <link/cytat>` liczy sumy i zapisuje wpis. Odmawia, gdy
  etap nie jest gotowy: spec bez `proposal.md`, bez delty albo z błędami U1; plan bez zaakceptowanej i niezmienionej
  specyfikacji, bez `tasks.md` albo z niepokrytym scenariuszem (U6). `--wycofaj` usuwa wpis (wycofanie spec usuwa
  też plan).
- Kto akceptuje: właściciel repo (`decision-makers`), jawną odpowiedzią w kanale rozmowy na pytanie o akceptację
  (`[D3]` dla specyfikacji; dla planu `[D2]` z defaultem przy K2 i `[D3]` przy K3, ADR 0009). Odpowiedzi na pytania
  otwarte, „ok” do innego pytania, cisza przy D3 i scalenie PR nie są akceptacją.
- Kto zapisuje: orkiestratorka, poza sesją etapu, po odpowiedzi właściciela (przy planie K2 także po terminie D2,
  wtedy dowód mówi „default D2 po terminie”); albo człowiek we własnej powłoce. Odpowiedź i akceptacja w jednej
  wiadomości: najpierw zapis odpowiedzi w plikach zmiany i commit, potem akceptacja (sumy obejmują odpowiedź).
- `--dowod` jest wymagany i musi wskazać wiadomość (link, numeryczne ID albo UUID), zacytować odpowiedź („...”)
  i podać jej datę (`RRRR-MM-DD`), np. `--dowod "1582896817035550832: „akceptuję”, 2026-12-17"`; inaczej
  `masz akceptuj` odmawia. Format sprawdza `masz akceptuj`, nie U5: dawne wpisy zostają ważne.
- Sesja etapu (`zmiana`, `plan`, `buduj`, `zamknij`) nie akceptuje nigdy. Uruchamiacz etapu ustawia jej zmienną
  środowiskową `MASZ_SESJA_ETAPU=<etap>`; `masz akceptuj` (także `--wycofaj`) przy ustawionej zmiennej odmawia,
  a hak H1 odmawia poleceń, które ją czyszczą. To sygnał, nie zabezpieczenie: proces poza sesją etapu może zapisać
  wszystko, więc ślad (dowód, autor commita, historia git) sprawdza przegląd.

U5 w `masz check`:

- Każdy wpis: zbiór plików i sumy zgadzają się z bieżącymi plikami (zmieniony, dodany, usunięty plik = błąd).
- Gdy diff względem `--base` dotyka ścieżek kodu (`[trace] code`) i dotyka katalogu zmiany, zmiana musi mieć oba
  wpisy. Bez `--base` przy otwartych zmianach: `UNMEASURED`.

Haki agenta (`hooks/hooks.json`, skrypt woła `masz hook pre-tool-use`; haki tylko odmawiają):

- H1 (`Bash`): odmawia poleceń `masz akceptuj` (także przez `uvx` i `python -m maszynownia`), poleceń
  czyszczących `MASZ_SESJA_ETAPU` i poleceń powłoki, które mogłyby zapisać `akceptacja.yaml` (przekierowanie,
  `sed`, `cp`, `mv`, `python` ...; lista orientacyjna). Komunikat mówi, że akceptację zapisuje orkiestratorka poza
  sesją etapu, a sesja kończy pytaniem `[D3]`.
- H2 (`Edit`, `MultiEdit`, `Write`, `NotebookEdit`): odmawia zapisu `akceptacja.yaml` i każdej zmiany pliku
  objętego zaakceptowanym wpisem, chyba że suma po zmianie jest taka sama (odhaczenie zadania). Dodanie nowej delty
  po akceptacji specyfikacji też jest odmawiane.
- Hak, który nie może się uruchomić (brak `uv` albo Pythona >= 3.13), odmawia wywołania (kod 2).

### Consequences

- Dobre, bo akceptacja, jej zakres i dowód są w repo, w historii git i w archiwum zmiany.
- Dobre, bo właściciel tylko odpowiada w rozmowie, a zapis robi agent, który i tak prowadzi rozmowę.
- Dobre, bo każda zmiana zaakceptowanego pliku jest czerwona w CI, nawet gdy agent obszedł hak.
- Złe, bo to zapis, nie blokada: CI nie sprawdza, że `dowod` wskazuje prawdziwą odpowiedź właściciela, a agent
  poza sesją etapu może zapisać plik sam. Zmyślona akceptacja przechodzi `masz check`; wykrywa ją dopiero
  przegląd dowodu. Sygnał spoza zasięgu agenta (np. komentarz z konta właściciela sprawdzany przez API) to osobna,
  późniejsza decyzja.
- Złe, bo kod zmieniony w PR, który nie dotyka katalogu zmiany, nie jest przypisany do żadnej zmiany; taki PR
  obowiązuje tylko CI (klasa bez zmiany zachowania).

### Confirmation

Testy w `tests/test_acceptance.py`: zmiana sumy po akceptacji i kod bez akceptacji planu dają U5 czerwone, plan
bez specyfikacji jest odrzucany, dowód bez wiadomości, cytatu albo daty jest odrzucany, `masz akceptuj` odmawia
w sesji etapu, H1 blokuje akceptację przez agenta i czyszczenie `MASZ_SESJA_ETAPU`, H2 blokuje edycję
zaakceptowanego pliku i przepuszcza odhaczenie zadania.

## Pros and Cons of the Options

### Zatwierdzenie PR na platformie git

- Dobre, bo tożsamość zatwierdzającego daje platforma.
- Złe, bo specyfikacja i plan są akceptowane przed budową, często w osobnych PR albo bez PR.
- Złe, bo sprawdzenie wymaga API platformy w CI i nie działa lokalnie.

### Podpisany commit lub tag

- Dobre, bo kryptograficzny dowód autora.
- Złe, bo wymaga kluczy u każdego akceptującego i nie mówi, które pliki zaakceptowano.
