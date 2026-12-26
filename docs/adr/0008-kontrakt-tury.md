---
status: superseded by ADR-0019
date: 2026-12-15
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz tura start/zamknij (zakres, HEAD, commit); hak H3 (masz hook pre-tool-use); komenda buduj
---

# ADR 0008: Kontrakt tury agenta

Zastąpiony przez [ADR 0019](0019-uproszczenie.md) (2026-12-26):
tury i hak H3 znikają.

## Context and Problem Statement

Agentki (wykonawczyni, weryfikatorka zgodności, recenzentka jakości) dostawały zadanie opisem w prozie. Co wolno
zmienić, wynikało z planu, a sprawdzała to dopiero weryfikatorka, czytając diff. Agentka sama robiła commit, więc
plik spoza planu trafiał do historii, zanim ktokolwiek go zobaczył, a „tylko czytam” u weryfikatorki i recenzentki
było prośbą w instrukcji. Jak jednym mechanizmem, działającym poza konkretnym narzędziem agentowym, powiedzieć
agentce, co jej wolno, i sprawdzić to przed commitem?

## Decision Drivers

- Zakres pracy jest jawny i sprawdzalny maszynowo, zanim zmiana trafi do historii git.
- Ta sama zasada dla roli, która zmienia pliki, i dla ról tylko do odczytu.
- Zaakceptowanych artefaktów zmiany nie da się zmienić w ramach budowy, niezależnie od tego, co ktoś wpisze w zakres
  (spójnie z U5, [ADR 0006](0006-akceptacja.md)).
- Rdzeń w CLI, nie w hakach jednego narzędzia ([ADR 0003](0003-przenosnosc.md)).
- Tego, czego nie da się wymusić, nie udajemy: zapisujemy jako dziurę.

## Considered Options

- Tura: zlecenie zapisane przez `masz tura start`, sprawdzenie i commit przez `masz tura zamknij`.
- Tylko instrukcja w prompcie agentki i przegląd diffu przez weryfikatorkę.
- Osobne drzewo robocze (`git worktree`) na każdą turę i scalanie wyniku.

## Decision Outcome

Wybrana opcja: tura, bo zlecenie i jego sprawdzenie są w CLI, działają w każdym narzędziu, które ma powłokę,
a commit przestaje być w rękach agentki.

Każde uruchomienie agentki to tura z jawnym zleceniem (`masz tura start`, zapis w `.masz/tmp/tura.json`):

| Pole | Opcja | Znaczenie |
| --- | --- | --- |
| rola | `--rola` | `analityczka` ([ADR 0012](0012-role-i-sesja-etapu.md)), `wykonawczyni`, `weryfikatorka-zgodnosci` albo `recenzentka-jakosci` (nazwy agentek pluginu) |
| zmiana | `--zmiana` | identyfikator zmiany w `openspec/changes/` (pusty dla pracy poza zmianą) |
| repo, gałąź, bazowy HEAD | - | odczytane z git przy starcie |
| zakres | `--zakres` (wiele razy) | globy ścieżek, które agentka może zmienić (`*` - jeden segment, `**` - dowolna głębokość); role tylko do odczytu mają zakres pusty i `masz` odrzuca `--zakres` |
| narzędzia | `--narzedzia` | dozwolone narzędzia agentki, zapisane w zleceniu |
| budżet | `--kroki`, `--koszt` | limit kroków i kosztu, zapisany w zleceniu |
| oczekiwany wynik | `--wynik` | jedno zdanie: co ma powstać |

- Tura zaczyna się od czystego drzewa (brak zmian w plikach śledzonych i nieignorowanych nieśledzonych) i od
  `.masz/tmp/` ignorowanego przez git; inaczej `start` odmawia. Dzięki temu każda zmiana w drzewie przy zamknięciu
  jest zmianą tury. W danej chwili w repo jest najwyżej jedna otwarta tura.
- `start` wypisuje zlecenie w postaci gotowej do wklejenia w instrukcję agentki (zakres, pliki zawsze poza zakresem,
  narzędzia, budżet, oczekiwany wynik, zakaz commitu).
- Zaakceptowane artefakty zmiany są zawsze poza zakresem, niezależnie od globów: `proposal.md`, `design.md`, delty
  `specs/**` i `akceptacja.yaml` w `openspec/changes/**` (także w archiwum). `tasks.md` podlega globom, bo
  odhaczenie zadania nie zmienia sumy planu, a każdą inną zmianę łapie U5. Wyjątek: tura `analityczka` pisze
  niezaakceptowane `proposal.md` i delty, więc poza jej zakresem są tylko `akceptacja.yaml` i archiwum (ADR 0012).
- `masz tura zamknij -m "<wiadomość>"` porównuje drzewo z bazowym HEAD (`git status`: pliki śledzone i nieśledzone
  nieignorowane) i daje wynik: status (`committed`, `empty`, `rejected`), zmienione pliki, commit, koszt (`--koszt`,
  jeśli znany); `--json` zwraca to samo maszynowo.
- Tura jest odrzucana (kod wyjścia 1, bez commita, z listą plików i powodem przy każdym), gdy zmieniła plik spoza
  zakresu albo zaakceptowany artefakt, gdy tura tylko do odczytu zmieniła cokolwiek, albo gdy HEAD lub gałąź się
  przesunęły (agentka zrobiła commit albo zmieniła gałąź sama). Odrzucona tura zostaje otwarta: po cofnięciu plików
  spoza zakresu `zamknij` można powtórzyć; `masz tura porzuc` usuwa zlecenie bez commita i bez ruszania drzewa.
- Commit tury robi `masz` (`git add` tylko zmienionych plików i `git commit` z podaną wiadomością). Agentka nie
  robi commitu; hak H3 odmawia `git commit` przez narzędzie powłoki, gdy w repo jest otwarta tura.
- Zamknięcie bez otwartej tury jest błędem, a nie commitem „czegoś”: bez zlecenia nie ma czym sprawdzić zakresu.

### Czego `masz` nie wymusza (dziury)

- **Budżet.** `masz` nie widzi kroków ani kosztu agentki; zapisuje limit w zleceniu, a wynik podaje koszt tylko,
  gdy poda go główna sesja (`--koszt`). Wymusić może tylko narzędzie, które uruchamia agentkę.
- **Narzędzia.** Lista w zleceniu jest informacją; wymusza ją definicja agentki (`tools:` we frontmatter w Claude
  Code) albo odpowiednik w innym narzędziu.
- **Pliki ignorowane przez git.** Zmiany w ścieżkach z `.gitignore` (np. `.venv/`, cache) są niewidoczne dla
  `git status`, więc tura ich nie sprawdza. Nie trafiają też do commita.
- **Skutki poza repo.** Polecenia sieciowe, zapis poza drzewem repo, `git push` - poza zasięgiem tury.
- **H3 to najlepszy wysiłek.** Dopasowanie `git commit` w poleceniu da się obejść (np. skrypt), ale commit agentki
  przesuwa HEAD i `zamknij` odrzuca turę. Nie da się go wtedy cofnąć automatycznie: komunikat mówi, jak to zrobić.
- **Treść w zakresie.** Tura sprawdza, które pliki się zmieniły, nie czy zmiana jest dobra; to robią testy,
  `masz check` i weryfikatorka.

### Consequences

- Dobre, bo plik spoza zlecenia nie trafia do historii git: zatrzymuje go `zamknij`, zanim powstanie commit.
- Dobre, bo „tylko do odczytu” weryfikatorki i recenzentki jest sprawdzane, a nie tylko proszone.
- Dobre, bo zlecenie jest jednym miejscem, z którego główna sesja buduje instrukcję agentki.
- Złe, bo tura wymaga czystego drzewa: zmiany głównej sesji (np. odhaczenie zadania) trzeba zacommitować przed
  następną turą.
- Złe, bo budżetu i narzędzi `masz` nie wymusza (dziury wyżej).

### Confirmation

Testy w `tests/test_turn.py`: zmiana w zakresie daje commit tylko zmienionych plików, plik spoza zakresu
i zaakceptowany artefakt odrzucają turę bez commita, tura tylko do odczytu ze zmianą jest odrzucana, commit agentki
(przesunięty HEAD) odrzuca turę, zamknięcie bez otwartej tury oblewa, start wymaga czystego drzewa, H3 blokuje
`git commit` w otwartej turze. Komenda `buduj` otwiera i zamyka turę przy każdej agentce.

## Pros and Cons of the Options

### Tylko instrukcja i przegląd diffu

- Dobre, bo nic nie trzeba budować.
- Złe, bo plik spoza planu jest już w historii, gdy weryfikatorka go widzi, a „tylko czytam” nie jest sprawdzane.

### Osobne drzewo robocze na turę

- Dobre, bo izoluje turę także od plików ignorowanych.
- Złe, bo wymaga scalania wyniku i kopii środowiska (zależności, cache) na każdą turę; sprawdzenie zakresu i tak
  trzeba zrobić przy scalaniu.
