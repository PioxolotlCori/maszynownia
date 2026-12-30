---
status: amended by ADR-0015, ADR-0017, ADR-0019, ADR-0020
date: 2026-12-18
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: komendy zmiana, plan, buduj, zamknij, opisz; masz akceptuj (werdykt-<etap>.md - decyzja i sumy, przy Z3 z recenzją bezpieczeństwa; wiadomość właściciela przy produkcji klienta); haki H1 i H2 oraz zakres tur (werdykt poza sesją etapu); masz check L0 (brak [klasy]); U5 (N4 - dostawca werdyktu inny niż autorki, werdykt Z3 tylko z recenzją bezpieczeństwa); U9 (N8 - bramki i kod w osobnych PR); recenzja innego dostawcy
---

# ADR 0014: Samodzielność i klasy Z1-Z3

Zmieniony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
recenzuje inny model niż autorka (dostawca dowolny), N4 znika, N8 (U9) ma krótką listę plików; klasy bez zmian.

Zmieniony przez [ADR 0015](0015-recenzja-zastepcza.md): gdy innego dostawcy nie ma, recenzja zastępcza dostawcy
autorki (innym modelem, po nieudanej próbie) z zaległą recenzją innego dostawcy.

Zmieniony przez [ADR 0017](0017-z3-przyjmuje-agentka.md) (2026-12-20): Z3 zostaje najwyższą klasą z tymi samymi
wyzwalaczami, ale specyfikację, plan i scalenie Z3 przyjmuje agentka: werdykt recenzentki innego dostawcy (nigdy
zastępczej z ADR 0015: bez innego dostawcy zmiana Z3 czeka) z recenzją bezpieczeństwa (pole `bezpieczenstwo`
i sekcja `## Bezpieczeństwo`), PR po zielonym CI i recenzji bezpieczeństwa innego dostawcy bez P1 i P2. Właściciel tylko przy produkcji klienta i przy krokach, których agentka nie
może zrobić (wartość sekretu, jego konto, polecenie administratora). Tabela „Co klasa zmienia w procesie” i N4 niżej
są już w wersji po ADR 0017.

Zastępuje [ADR 0007](0007-klasy-ryzyka.md) (klasy K1-K3 i delegacja `agent_scala_k3`). Zmienia
[ADR 0006](0006-akceptacja.md) (kto przyjmuje specyfikację i plan), [ADR 0009](0009-klasy-decyzji.md) (znika D2)
[ADR 0011](0011-zgoda-i-scalanie.md) (zgoda właściciela tylko przy Z3, bez delegacji) i
[ADR 0013](0013-opis-stanu-zastanego.md) (specyfikację stanu zastanego przyjmuje recenzentka innego dostawcy).

Decyzja właściciela repo w rozmowie 2026-12-18 (sesja planowania projektu, który przejmuje maszynownię, propozycja
„maszynownia w nowym projekcie”): Z1/Z2 przyjmuje recenzentka innego dostawcy, właściciel tylko Z3, odpowiedź:
„ok, mniej pracy = lepiej”.
Wcześniej, w tej samej rozmowie: agent sam pisze kod i specyfikacje i sam scala; słowo właściciela potrzebne tylko
przy sekretach, migracjach danych, produkcji klienta, uprawnieniach i osłabianiu kontroli sprawdzających agenta.

## Context and Problem Statement

Do 18.12 właściciel akceptował każdą specyfikację (D3), plan K3 też, a plan K2 przechodził po terminie D2. Nazwa
K1-K3 zderza się z nazwami kroków roadmapy w projekcie, który przejmuje maszynownię (K0, K1, K2...). Właściciel
ma odpowiadać tylko tam, gdzie pomyłki nie da się tanio cofnąć albo agent mógłby poluzować kontrolę nad sobą. Jak podzielić zmiany, żeby
agent robił resztę sam, a akceptacja specyfikacji nie stała się podpisem autorki pod własną pracą?

## Decision Drivers

- Właściciel odpowiada tylko przy sekretach, migracjach danych, produkcji klienta, uprawnieniach i osłabianiu
  kontroli sprawdzających agenta (jego lista z decyzji 2026-12-18).
- Autorka nie przyjmuje własnej specyfikacji: przyjmuje ktoś z innymi ślepymi plamami.
- Klasa wynika z listy wyzwalaczy, którą da się sprawdzić w diffie i w propozycji (jak w ADR 0007).
- Bez terminów i domyślnych zgód: agent nie czeka, a cisza nigdy nie przepuszcza Z3.

## Considered Options

- Trzy klasy Z1-Z3; specyfikację i plan Z1/Z2 przyjmuje recenzentka innego dostawcy, Z3 właściciel.
- Zostawić K1-K3 i rozszerzać delegację `agent_scala_k3`.
- Specyfikację przyjmuje druga sesja tego samego dostawcy (osobny kontekst, ten sam model).

## Decision Outcome

Wybrana opcja: klasy Z1-Z3 z recenzentką innego dostawcy, bo zdejmuje właściciela ze wszystkiego poza jego listą,
a akceptacja zostaje oddzielona od autorki mocniej niż osobną sesją.

### Klasy

Klasę wyznacza najwyższy spełniony wyzwalacz; w razie wątpliwości wyższa.

| Klasa | Wyzwalacze (wystarczy jeden) |
| --- | --- |
| Z1 | brak zmiany zachowania: dokumentacja, testy, refaktor przy niezmienionych testach, narzędzia deweloperskie i ich zależności, **zaostrzenie** kontroli (nowa reguła, lint z `warn` na `deny`, spłata długu); brak wyzwalaczy Z2 i Z3 |
| Z2 | zmiana zachowania (delta w `openspec/changes/<id>/specs/`); nowa lub podbita zależność runtime (także przypięte sha narzędzi bramek, gdy nowa wersja niczego nie luzuje); nowe połączenie sieciowe, port, endpoint, zmiana ekspozycji; nowe dane osobowe; migracja schematu, która nie zmienia ani nie usuwa istniejących danych i ma drogę wstecz; zmiana CI albo wdrożenia poza produkcją klienta, która niczego nie luzuje |
| Z3 | **sekrety** (nowy, zmiana zakresu albo miejsca); **migracja danych**, która zmienia lub usuwa istniejące dane albo nie ma drogi wstecz; **produkcja klienta i jej zapas**; **uprawnienia** (uwierzytelnianie, autoryzacja, konta, tokeny, role w platformie git i w CI, uprawnienia plików, procesu i kontenera, narzędzia agenta); **osłabienie kontroli** sprawdzających agenta (bramki CI, lint, polityka zależności, reguły standardu, `.masz/config.toml`, haki, wzrost długu, odstępstwo, które zdejmuje istniejącą kontrolę) |

- Delta stanu zastanego (`**Typ**: stan zastany`, tylko `ADDED`, bez kodu, [ADR 0013](0013-opis-stanu-zastanego.md))
  to Z1 z obowiązkowym przyjęciem specyfikacji (U8) przez recenzentkę innego dostawcy (`werdykt-spec.md`).
- Zmiana pliku CI, wdrożenia albo bramki (potok CI, skrypty i manifesty wdrożenia, konfiguracja lintów i polityki
  zależności, `.masz/**`, `standard.toml`, pliki długu, haki) jest Z1, gdy tylko zaostrza, Z2, gdy zmienia kształt
  bez luzowania, Z3, gdy cokolwiek luzuje. Ocenę „zaostrza, zmienia czy luzuje” podaje autorka w propozycji albo
  w opisie PR, a każda recenzja ją sprawdza (niżej); wątpliwość = Z3.
- Klasa jest częścią przyjętej propozycji. Plan albo budowa, które dokładają wyzwalacz wyższej klasy, zatrzymują
  zmianę: przyjęcie specyfikacji jest wycofywane, klasa poprawiana i przyjmowana od nowa.

### Co klasa zmienia w procesie

| Klasa | Specyfikację i plan przyjmuje | Przegląd | Scala |
| --- | --- | --- | --- |
| Z1 | nikt (bez komendy `zmiana`; zwykły PR; U5 nie wymaga przyjęcia, gdy diff nie dotyka katalogu zmiany) | zielone CI, recenzja całego diffu przez innego dostawcę | agentka po zielonym CI i recenzji bez P1 i P2 |
| Z2 ze zmianą zachowania | recenzentka innego dostawcy, osobno specyfikację i plan, każde w osobnej sesji, która nie jest autorką | weryfikatorka zgodności po każdym zadaniu, recenzentka jakości na całym diffie | agentka po zielonym CI, werdykcie `ZGODNE` i bez P1 i P2 |
| Z2 bez zmiany zachowania | nikt (brak delty; ścieżka krótka niżej) | zielone CI, recenzja całego diffu przez innego dostawcę | agentka po zielonym CI i recenzji bez P1 i P2 |
| Z3 | recenzentka innego dostawcy jak przy Z2, z recenzją bezpieczeństwa w werdykcie ([ADR 0017](0017-z3-przyjmuje-agentka.md)); produkcja klienta: właściciel, odpowiedzią `[D3]` (dowód jak w ADR 0006) | jak Z2 oraz recenzja bezpieczeństwa innego dostawcy | agentka po zielonym CI i recenzji bezpieczeństwa bez P1 i P2, z polem `Z3: co i dlaczego` w opisie PR; migracja danych dopiero po próbie na sucho, której wynik jest w opisie PR; poluzowanie kontroli z powodem, ryzykiem i wyzwalaczem powrotu; produkcja klienta po jawnym „tak” właściciela z dowodem w PR ([ADR 0011](0011-zgoda-i-scalanie.md)) |

- **Ścieżka krótka** (Z2 bez zmiany zachowania, np. podbita zależność, zmiana CI albo wdrożenia bez luzowania; Z3 bez
  zmiany zachowania, np. tylko poluzowanie bramki albo nowy token): mały PR od gałęzi docelowej bez komend
  `zmiana`/`plan`/`buduj`, opis PR z klasą, wyzwalaczami i oceną „zaostrza, zmienia czy luzuje”, recenzja całego
  diffu przez innego dostawcę z kontrolami niżej; Z2 scala agentka po zielonym CI i recenzji bez P1/P2, Z3 tak samo
  z recenzją bezpieczeństwa i warunkami z ADR 0017 (zgoda `[D3]` tylko przy produkcji klienta). Nigdy jako commit na gałęzi zmiany Z2 ze zmianą zachowania.
- Opis PR podaje klasę, spełnione wyzwalacze i podstawę scalenia (werdykty i recenzja albo komentarz ze zgodą).

### Co sprawdza każda recenzja

Bez względu na klasę każda recenzja diffu (recenzentka innego dostawcy przy Z1 i ścieżce krótkiej, recenzentka
jakości przy Z2 i Z3):

- **klasa wobec diffu**: wyzwalacz widoczny w diffie, którego nie ma w propozycji albo opisie PR, albo klasa niższa,
  niż wynika z diffu, to zawsze P1;
- **CI, wdrożenie i bramki**: gdy diff dotyka plików CI, wdrożenia albo bramek, recenzja sprawdza, czy zmiana nie
  luzuje reguł (luzowanie = Z3; zgodnie z oceną w propozycji albo opisie PR, inaczej P1);
- **bezpieczeństwo** (tryb bezpieczeństwa): przy Z3, przy Z2 z siecią albo danymi osobowymi i przy każdej zmianie
  CI, wdrożenia albo bramek: sekret nie trafia do repo, logów ani komunikatów, ekspozycja jest najwęższa, jaka
  działa, uprawnień nie da się obejść, dane osobowe mają cel, miejsce i usuwanie, migracja ma drogę wstecz albo kopię.

### Recenzentka innego dostawcy

- Innego dostawcy niż autorka zmiany: inne dane treningowe, inne ślepe plamy. Autorkę (dostawca i model) zapisuje
  `stan.md` zmiany; dla PR bez katalogu zmiany opis PR.
- Uruchamia ją orkiestratorka narzędziem innego dostawcy w trybie wsadowym, tylko do odczytu, z odpowiedzią
  w ustalonym formacie (JSON: decyzja i lista uwag z wagą P1-P3). Model jest zawsze podany wprost, nie domyślny:
  jedno narzędzie bywa bramą do modeli kilku dostawców, a liczy się dostawca modelu, nie narzędzia.
- Sesja recenzentki tylko czyta, więc **plik werdyktu pisze orkiestratorka** poza sesją etapu, z odpowiedzi
  recenzentki, wg szablonu `templates/change/werdykt.md`: `werdykt-spec.md` (propozycja i delty) albo
  `werdykt-plan.md` (`design.md` i `tasks.md`) w katalogu zmiany. Pola: dostawca, model, data, autorka
  (dostawca/model), decyzja `PRZYJMUJĘ` albo `ZASTRZEŻENIA`, sumy sha256 ocenianych plików (liczone przez
  orkiestratorkę tak jak w `akceptacja.yaml`) i uwagi. Przy zastrzeżeniach autorka poprawia pliki i orkiestratorka
  prosi o nowy werdykt (nowa sesja). Sesja etapu nie pisze werdyktu: chronią go hak H1 (zapis
  z powłoki i poleceniami git, które piszą w drzewie), hak H2 (narzędzia edycji) i zakres tur, z nazwami bez względu
  na wielkość liter. Jak przy akceptacji to sygnał, nie zabezpieczenie (ADR 0006): łatka napisana gdzie indziej
  i nałożona bez nazwy pliku przejdzie hak; łapie ją przegląd i diff PR. `masz akceptuj` czyta tylko plik
  o dokładnej nazwie, widoczny dla git (nie ignorowany).
- Akceptację z werdyktem zapisuje orkiestratorka poza sesją etapu: `masz akceptuj <id> --etap spec|plan --kto
  <dostawca/model> --dowod werdykt-<etap>.md`. `masz akceptuj` przyjmuje taki dowód tylko wtedy, gdy plik
  `werdykt-<etap>.md` tego etapu istnieje w katalogu zmiany, ma wszystkie pola, decyzję `PRZYJMUJĘ` i sumy równe
  bieżącym sumom plików, które obejmuje akceptacja. Pola czyta tylko przed pierwszą sekcją `##`, sumy tylko z sekcji
  `## Sumy`; powtórzone pole albo wiersz sumy i plik nieczytelny jako UTF-8 = odmowa. Przy Z3 werdykt musi mieć
  recenzję bezpieczeństwa (ADR 0017); wiadomość właściciela (ADR 0006) zostaje dowodem przy produkcji klienta.
- Specyfikację i plan przyjmuje recenzentka osobno, w tej samej kolejności co dotąd (plan powstaje na przyjętej
  specyfikacji, `masz akceptuj --etap plan` wymaga przyjętej i niezmienionej specyfikacji).
- N4 (U5 i `masz akceptuj`, [ADR 0002](0002-reguly-masz-check.md)): przyjęcie na werdykcie wymaga linii
  `**Klasa**: Z1|Z2|Z3` w `proposal.md` i `Autorka: <dostawca>/<model>` w `stan.md`; dostawca to nazwa z zamkniętej
  listy w ADR 0002 (nieznana nazwa, narzędzie albo brama = błąd, nigdy „inny dostawca”); werdykt dostawcy autorki
  (także pod aliasem albo z modelem rodziny autorki, po obu stronach), werdykt przy Z3 bez recenzji bezpieczeństwa
  (ADR 0017) i werdykt z inną autorką (pełne
  `<dostawca>/<model>`) niż w `stan.md` są odrzucane, a U5 sprawdza w CI cały werdykt jeszcze raz. Wiadomość właściciela przyjmuje każdą
  klasę (zmiany przyjęte przed tym ADR zostają ważne bez nowych linii).

### Klasy decyzji

- D1 i D3 zostają ([ADR 0009](0009-klasy-decyzji.md)); **D2 znika**. Pytanie bez odpowiedzi, które dotąd było D2
  z defaultem, agent rozstrzyga sam (D1): zapisuje założenie i powód w `proposal.md` („Założenia”) albo w
  `design.md`, a recenzentka widzi je przy przyjęciu. D3 to wyłącznie (po ADR 0017): produkcja klienta,
  krok, którego agentka nie może zrobić (wartość sekretu, konto właściciela, polecenie administratora),
  sprzeczność bez zapisanej decyzji, czerwony test spoza listy znanych błędów lokalnych w README repo i zmiana reguł
  procesu z retrospektywy.
- Delegacja `[klasy] agent_scala_k3` znika: po ADR 0017 agent scala sam każdą klasę, także Z3, a to, co zostaje
  u właściciela (produkcja klienta i kroki wymagające jego hasła, konta albo uprawnień administratora), z definicji
  nie jest do delegowania. `masz check` L0 odrzuca tabelę `[klasy]` w `.masz/config.toml` z komunikatem o tym ADR.
- Przejście: zmiany otwarte przed tym ADR z klasą K1/K2/K3 dostają klasę Z według tabeli wyżej przy następnym etapie;
  akceptacje zapisane przez właściciela zostają ważne.

### Consequences

- Dobre, bo właściciel odpowiada tylko przy swojej liście (Z3), a agent nie czeka na terminy D2.
- Dobre, bo specyfikację przyjmuje model innego dostawcy w osobnej sesji, z werdyktem i sumami w repo, a
  `masz akceptuj` nie zapisze przyjęcia z werdyktu z zastrzeżeniami ani dla plików zmienionych po recenzji.
- Dobre, bo każde poluzowanie kontroli jest Z3, a zaostrzenie Z1: agent może sam dokręcać reguły, nigdy luzować;
  każda recenzja sprawdza klasę wobec diffu i pliki CI, wdrożenia i bramek.
- Złe, bo właściciel widzi specyfikacje Z1/Z2 dopiero w podsumowaniu dnia albo w repo, nie przed budową. Ochroną są
  inny dostawca jako przyjmujący, sumy plików (U5), haki H1 i H2 oraz specyfikacja w repo.
- Złe, bo „luzuje czy zaostrza” ocenia recenzja, nie reguła: mechanicznie da się wykryć tylko dotknięcie pliku
  bramki (N8, N9 częściowo). U9 nie analizuje dowiązań symbolicznych: każde zmienione dowiązanie i każdy cel
  dowiązania jest bramką (prosto i bez obejść, czasem fałszywy alarm), a PR wejścia pod reguły (bez
  `.masz/config.toml` w punkcie rozwidlenia) jest z U9 zwolniony, bo migracja na szablon zmienia bramki i kod naraz.
- Złe, bo `masz check` porównuje dostawców z plików, a nie z samego przebiegu recenzji: werdykt napisany przez
  orkiestratorkę bez recenzji, z cudzym dostawcą w polu, przejdzie CI tak samo jak zmyślona akceptacja (ADR 0006);
  łapie to przegląd śladu (rozmowa, logi narzędzia recenzentki).

### Confirmation

Komendy `zmiana` (klasa Z w `proposal.md`, sekcja „Założenia”, ścieżka krótka), `plan` (zatrzymanie przy wyższej
klasie, werdykt planu), `buduj` (kontrole recenzji: klasa wobec diffu, CI/wdrożenie/bramki, bezpieczeństwo),
`zamknij` (scalenie wg klasy, próba na sucho i zgoda przy Z3); `masz akceptuj` z dowodem `werdykt-<etap>.md`
(testy w `tests/test_acceptance.py`: werdykt przyjęty, `ZASTRZEŻENIA`, nieaktualne albo brakujące sumy, brak pliku,
werdykt pisany w sesji etapu); `docs/reference/proces.json` (`risk_classes` = tabela klas tego ADR, test
w `tests/test_contract.py`); test L0 odrzucający `[klasy]` w `tests/test_check.py`; N4 (U5 i `masz akceptuj`:
linia `**Klasa**:` w `proposal.md`, `Autorka:` w `stan.md`) i U9 (N8) z tabelą prób N1-N10 w `tests/test_negative.py`.

## Pros and Cons of the Options

### Zostawić K1-K3 i rozszerzać delegację

- Dobre, bo bez zmiany komend i danych procesu.
- Złe, bo specyfikację dalej akceptuje właściciel, czego jego decyzja z 2026-12-18 wprost nie chce, a nazwa K1-K3 myli się
  z krokami roadmapy.

### Druga sesja tego samego dostawcy

- Dobre, bo prostsze: bez drugiego narzędzia i konta.
- Złe, bo ten sam model ma te same ślepe plamy co autorka; osobny kontekst nie zmienia sposobu myślenia.
