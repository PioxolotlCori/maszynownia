# maszynownia

Przenośny system SDLC: specyfikacje zgodne z [OpenSpec](https://github.com/Fission-AI/OpenSpec), komendy
(wywiad, plan, budowa, zamknięcie), role agentów (wykonanie, przegląd, pilnowanie zgodności), klasy zmian Z1-Z3
([ADR 0014](docs/adr/0014-samodzielnosc-i-klasy-z.md)), bramki jakości i walidator `masz`. Ten sam walidator
uruchamia agent lokalnie (hak) i CI. Główny cel: wykrywać dryf od ustaleń na całej ścieżce
wymaganie -> scenariusz -> test -> wynik. Każde uruchomienie agentki to tura z jawnym zleceniem i commitem robionym
przez `masz` ([ADR 0008](docs/adr/0008-kontrakt-tury.md)), a decyzje mają klasę D1 albo D3
([ADR 0009](docs/adr/0009-klasy-decyzji.md)).

Rdzeń to CLI `masz` (Python, wyłącznie biblioteka standardowa) i pliki markdown; plugin Claude Code jest cienką
nakładką, a ta sama treść ma działać w opencode i podobnych narzędziach ([ADR 0003](docs/adr/0003-przenosnosc.md)).

## Układ repo, które używa maszynowni

Trzy foldery ([ADR 0001](docs/adr/0001-uklad-katalogow.md)):

- `docs/` - treść trwała dla ludzi i generatora dokumentacji: `README.md`, `arch.md` lub `arch/`, `adr/` (MADR 4.0),
  `howto/`, `reference/`, `glossary.md`, `zmiany.md`, `roadmapa.md`, `business*.md` / `biznes/`. Bez notatek
  roboczych i szkiców.
- `openspec/` - kontrakt zachowania w formacie OpenSpec: `config.yaml`, `specs/<capability>/spec.md` (stan
  obowiązujący), `changes/<id>/` (propozycja, projekt, zadania, delty, `stan.md`, `akceptacja.yaml`),
  `changes/archive/`.
- `.masz/` - maszynownia repo: `config.toml` (walidator i bramki), `rules/` (lokalne wyjątki od ogólnych zasad),
  `scripts/`, `retro/` (retrospektywy zmian z propozycjami zmian reguł), `tmp/` (pamięć robocza sesji i zlecenie
  tury, zawsze w `.gitignore`).

## Instalacja

Walidator bez instalacji, przypięty do commita:

```sh
uvx --from git+https://github.com/PioxolotlCori/maszynownia@<sha> masz check --base
```

`--base` bez wartości porównuje z `origin/<gałąź>` z `[repo] default_branch` w `.masz/config.toml` (domyślnie
`main`); w CI podaj konkretną bazę (poprzedni commit albo gałąź docelową PR).

Z przypiętej kopii repo maszynowni (np. podmoduł albo klon na sha z CI) przez `uv run --project`. Środowisko
wirtualne trzymaj poza kopią, w ignorowanym `.masz/tmp/venv` repo docelowego: bez `UV_PROJECT_ENVIRONMENT` uv
tworzy `.venv` wewnątrz kopii i brudzi ją (albo dzieli między repo). `--project` nie zmienia katalogu roboczego, więc
`masz` sprawdza repo, z którego go wywołano:

```sh
UV_PROJECT_ENVIRONMENT="$PWD/.masz/tmp/venv" uv run --quiet --project <kopia> masz check --base
```

Repo docelowe wymienia w swoim README znane błędy lokalne (np. test, który lokalnie oblewa przez brak narzędzia):
komenda `zamknij` dopuszcza tylko je, każdy inny czerwony wynik zatrzymuje zamknięcie.

Plugin Claude Code z repozytorium git albo z lokalnego klonu (marketplace jest w `.claude-plugin/marketplace.json`):

```sh
claude plugin marketplace add PioxolotlCori/maszynownia     # albo: claude plugin marketplace add ./maszynownia
claude plugin install maszynownia@maszynownia
```

W repo docelowym skopiuj [templates/config.toml](templates/config.toml) do `.masz/config.toml`,
[templates/openspec/config.yaml](templates/openspec/config.yaml) do `openspec/config.yaml` (dopisz opis projektu
w `context`) i dopisz `.masz/tmp/` do `.gitignore`. Szablon pamięci zmiany
[templates/change/stan.md](templates/change/stan.md) i projektu [templates/change/design.md](templates/change/design.md)
komendy pluginu kopiują same. Repo z lintem markdown, który wymaga H1 na początku pliku, wyłącza go dla delt
OpenSpec fragmentem [templates/standard.toml-snippet](templates/standard.toml-snippet) (osobny PR bramek: luzuje lint, Z3). Haki pluginu potrzebują `uv` (Pythona >= 3.13 dobiera sam); `masz akceptuj`
orkiestratorka (albo człowiek) uruchamia poza sesją etapu przez `uvx` jak wyżej, z przypiętej kopii albo
z zainstalowanego narzędzia (`uv tool install git+...@<sha>`).

### Sesja etapu

Etap (`zmiana`, `plan`, `buduj`, `zamknij`, `opisz`) to osobna sesja uruchamiana przez orkiestratorkę - agenta, który rozmawia
z właścicielem - albo przez człowieka ([ADR 0012](docs/adr/0012-role-i-sesja-etapu.md)). Plugin ładuje się z kopii
maszynowni przypiętej do tego samego sha co w CI repo docelowego, a zmienna `MASZ_SESJA_ETAPU` oznacza sesję
etapu (`masz akceptuj` w niej odmawia):

```sh
cd <repo docelowe>
MASZ_SESJA_ETAPU=zmiana claude -p --permission-mode bypassPermissions --plugin-dir <kopia> < brief.md
```

Brief zaczyna się od komendy, np. `/maszynownia:zmiana <ścieżka briefu albo opis>`. Z `--plugin-dir` działają
komendy, agentki, haki H1-H3 i `masz` z `bin/`; `${CLAUDE_PLUGIN_ROOT}` jest podstawiany w treści komend, ale nie
jest zmienną powłoki agenta. Bez pluginu (`--add-dir <kopia>`) haki i agentki pluginu nie działają.

## `masz`

- `masz check [--base <ref>] [--junit <raport.xml>] [--local]` - reguły układu L0-L6 i śledzenia ustaleń U0-U9
  ([ADR 0002](docs/adr/0002-reguly-masz-check.md)). Wypisuje linie `KOD ścieżka: opis` i podsumowanie; `--json`
  daje wynik maszynowy. Kod wyjścia 1 przy każdym błędzie i przy każdej regule `UNMEASURED` - „nie zmierzono”
  nigdy nie znaczy „zaliczono”. W CI zawsze z `--base` i `--junit` z przebiegu testów. `--local` (tylko
  lokalnie, nigdy w CI) działa jak `[trace] junit = "optional"`: bez `--junit` pomija U4 zamiast oblewać.
- `masz akceptuj <zmiana> --etap spec|plan --kto <kto> --dowod <dowód> [--wycofaj]` - zapis przyjęcia
  specyfikacji albo planu z sumami plików ([ADR 0006](docs/adr/0006-akceptacja.md),
  [ADR 0014](docs/adr/0014-samodzielnosc-i-klasy-z.md), [ADR 0017](docs/adr/0017-z3-przyjmuje-agentka.md)):
  `--kto <dostawca/model> --dowod werdykt-<etap>.md`; plik werdyktu
  ([templates/change/werdykt.md](templates/change/werdykt.md)) pisze orkiestratorka z odpowiedzi recenzentki innego
  dostawcy, a `masz akceptuj` wymaga decyzji `PRZYJMUJĘ` i sum zgodnych z bieżącymi plikami; przy Z3 także recenzji
  bezpieczeństwa (`- bezpieczenstwo: PRZYJMUJĘ` i sekcja `## Bezpieczeństwo`). Produkcja klienta: `--kto <imię>
  --dowod "<ID wiadomości>: „<cytat>”, <RRRR-MM-DD>"` (wiadomość, cytat i data odpowiedzi właściciela). Odmawia
  w sesji etapu (`MASZ_SESJA_ETAPU`).
- `masz stan [--json] [--junit <raport.xml>]` - zdolność -> wymagania -> scenariusze -> testy -> wynik oraz otwarte
  zmiany: etap, zadania i pokrycie scenariuszy delty (scenariusz -> testy -> wynik z `--junit`). `--json` to
  wersjonowany kontrakt dla konsumentów (schemat `masz-stan/1`, [ADR 0010](docs/adr/0010-kontrakt-danych-procesu.md)).
- `masz wersje [--json]` - wersje zasad przypięte w `.masz/wersje.toml` (repo i tag `vX.Y.Z`) wobec najnowszych
  tagów wydań: kod 0, gdy wszystkie są najnowsze, 3 przy „dirty”, 1, gdy czegoś nie da się zmierzyć
  ([ADR 0016](docs/adr/0016-wersje-zasad.md)).
- `masz tura start --rola <agentka> [--zmiana <id>] [--zakres <glob> ...] [--narzedzia ...] [--kroki N] [--koszt ...]
  [--wynik "..."]` - otwiera turę agentki: zapisuje zlecenie i bazowy HEAD w `.masz/tmp/tura.json` i wypisuje je do
  instrukcji agentki; wymaga czystego drzewa. Wykonawczyni potrzebuje zakresu, weryfikatorka i recenzentka mają
  zakres pusty (tylko odczyt). `masz tura zamknij -m "<wiadomość>" [--koszt ...] [--json]` sprawdza zmienione pliki
  (śledzone i nieśledzone) względem zakresu i robi commit albo odrzuca turę (kod 1, lista plików z powodem, bez
  commita); zaakceptowane artefakty zmiany są zawsze poza zakresem. `masz tura porzuc` usuwa zlecenie bez commita
  ([ADR 0008](docs/adr/0008-kontrakt-tury.md)).
- `masz baseline --write` - zapisuje istniejące naruszenia U2/U3 jako dług początkowy, który może tylko maleć.

Dane procesu (etapy, role, akceptacje, bramki, klasy Z1-Z3, D1 i D3, ADR) dla konsumentów:
[docs/reference/proces.json](docs/reference/proces.json) (schemat `masz-proces/2`, ADR 0010).

Znacznik scenariusza w teście: `spec: ABC-123.1` ([ADR 0005](docs/adr/0005-identyfikatory-i-znacznik-w-tescie.md)).

## Plugin

- Komendy: `/maszynownia:zmiana` (wywiad albo brief, propozycja, delta), `/maszynownia:plan` (design i zadania),
  `/maszynownia:buduj` (zadanie po zadaniu, każda agentka w turze), `/maszynownia:zamknij` (retrospektywa,
  archiwizacja, PR i scalenie wg klasy), `/maszynownia:opisz` (opis stanu zastanego: bez argumentu inwentarz
  zdolności repo w `.masz/zdolnosci.toml`, z argumentem specyfikacja jednej istniejącej zdolności z testów,
  [ADR 0013](docs/adr/0013-opis-stanu-zastanego.md)). Każda aktualizuje `stan.md` zmiany.
- Agentki: `analityczka` (propozycja i delta w `zmiana`), `inwentaryzatorka` (tylko czyta: inwentarz i zachowania
  zdolności w `opisz`), `wykonawczyni`, `weryfikatorka-zgodnosci`,
  `recenzentka-jakosci` (zawsze klasa wobec diffu; przy Z3, Z2 z siecią lub danymi osobowymi i zmianach CI,
  wdrożenia albo bramek także recenzja bezpieczeństwa). Wywiad prowadzi główna sesja, bo podagent
  z człowiekiem nie rozmawia; agentki są tam, gdzie potrzebny świeży kontekst (propozycja, wykonanie zadania,
  weryfikacja, przegląd). Mapowanie na role docelowej architektury agentów: [ADR 0012](docs/adr/0012-role-i-sesja-etapu.md).
- `bin/masz`: Claude Code dodaje `bin/` pluginu do PATH powłoki agenta, więc `masz` działa bez instalacji
  (potrzebuje `uv`); poza pluginem `uvx` jak wyżej.
- Haki: H1 (agent nie uruchomi `masz akceptuj`, nie wyczyści `MASZ_SESJA_ETAPU`, a w sesji etapu nie zapisze
  `akceptacja.yaml` ani werdyktu poleceniem powłoki lub git), H2 (agent nie zmieni zaakceptowanego pliku, a sesja
  etapu nie napisze werdyktu narzędziem edycji); nazwy chronione bez względu na wielkość liter, także w zakresie tur, H3 (brak `git commit`
  w otwartej turze); logika w `masz hook pre-tool-use`.
- Paczki językowe: [packs/python](packs/python/wzorce.md), [packs/rust](packs/rust/wzorce.md) (nextest z raportem JUnit),
  [packs/godot](packs/godot/wzorce.md) (Godot 4.8, GDScript, GUT z raportem JUnit).

## Klasy zmian i decyzji

Klasa zmiany ([ADR 0014](docs/adr/0014-samodzielnosc-i-klasy-z.md)) wynika z wyzwalaczy w diffie i propozycji:
Z1 - bez zmiany zachowania albo zaostrzenie kontroli; Z2 - zmiana zachowania, zależność, sieć, dane osobowe,
migracja schematu, CI i wdrożenie, które niczego nie luzują; Z3 - sekrety, migracja danych, produkcja klienta,
uprawnienia, osłabienie kontroli sprawdzających agenta. Specyfikację i plan Z2 i Z3 przyjmuje recenzentka innego
dostawcy niż autorka (werdykt `werdykt-spec.md` i `werdykt-plan.md` w katalogu zmiany), przy Z3 z recenzją
bezpieczeństwa w werdykcie ([ADR 0017](docs/adr/0017-z3-przyjmuje-agentka.md)); zmianę z produkcją klienta
przyjmuje właściciel. Z2 i Z3
bez zmiany zachowania (np. podbita zależność, zmiana CI) idą ścieżką krótką: mały PR z recenzją całego diffu przez
innego dostawcę. Każda recenzja sprawdza klasę wobec diffu (wyzwalacz spoza propozycji = P1) i przy zmianie CI,
wdrożenia albo bramek, czy nie luzuje reguł (luzowanie = Z3).

Każda decyzja w trakcie pracy ma klasę ([ADR 0009](docs/adr/0009-klasy-decyzji.md)): D1 - agent robi sam i melduje,
także pytanie bez odpowiedzi rozstrzyga założeniem zapisanym w `proposal.md` albo `design.md`; D3 - tylko jawna
odpowiedź człowieka, brak odpowiedzi = dalej czeka (produkcja klienta: przyjęcie specyfikacji i planu i zgoda na
scalenie PR; krok, którego agentka nie może zrobić: wartość sekretu, konto właściciela, polecenie administratora;
sprzeczność bez decyzji, czerwony test spoza listy znanych błędów lokalnych w README repo, zmiana reguł procesu). Zapis `masz akceptuj` z dowodem robi orkiestratorka poza sesją
etapu, a scalenie PR akceptacją nie jest. Komendy zadają pytania w postaci `[D3] pytanie`.

Scala zawsze agentka ([ADR 0011](docs/adr/0011-zgoda-i-scalanie.md), [ADR 0017](docs/adr/0017-z3-przyjmuje-agentka.md)):
Z1 i Z2 po zielonym CI i przeglądzie bez P1/P2; Z3 po zielonym CI i recenzji bezpieczeństwa innego dostawcy (nigdy zastępczej) bez
P1/P2, z polem `Z3: co i dlaczego` w opisie PR (przy migracji danych z wynikiem próby na sucho, przy poluzowaniu
kontroli z powodem, ryzykiem i wyzwalaczem powrotu); właściciel jest o tym informowany, nie pytany. Zmiana
z produkcją klienta dopiero po jawnej zgodzie właściciela na pytanie D3; dowód zgody (kto, kiedy, ID wiadomości,
cytat) agentka zapisuje w PR w formacie z ADR 0011.

## Uczenie po zmianie

Komenda `zamknij` zapisuje retrospektywę zmiany w `.masz/retro/<RRRR-MM-DD>-<id>.md` (szablon
[templates/retro.md](templates/retro.md)): pięć linii o przebiegu i propozycje zmian reguł repo albo komend
maszynowni. Każda propozycja ma pola: propozycja, uzasadnienie, właściciel, status (`proponowane`, `przyjęte`,
`odrzucone`). Agent nie zmienia reguł sam: przyjęcie to decyzja D3 właściciela i osobny PR, który zmienia regułę
i status propozycji; odrzucenie zapisuje powód.

## Rozwój

```sh
uv sync
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q && uv run masz check
```

Repo stosuje własne reguły: CI uruchamia `masz check --base <poprzedni commit albo main> --junit
.masz/tmp/junit.xml` na raporcie z kroku testów. Zmiana zachowania samego narzędzia to zwykły PR z testem czerwonym
przed kodem.

### Znane błędy lokalne

Brak. Lokalnie bez raportu JUnit: `uv run masz check --base --local` (pomija U4, nigdy w CI).

Licencja: [MIT](LICENSE).
