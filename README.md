# maszynownia

Przenośny system SDLC: specyfikacje zgodne z [OpenSpec](https://github.com/Fission-AI/OpenSpec), komendy
(wywiad, plan, budowa, zamknięcie), role agentów (wykonanie, przegląd, pilnowanie zgodności), klasy zmian Z1-Z3
([ADR 0014](docs/adr/0014-samodzielnosc-i-klasy-z.md)), bramki jakości i walidator `masz`. Ten sam walidator
uruchamia agent lokalnie i CI. Główny cel: wykrywać dryf od ustaleń na całej ścieżce
wymaganie -> scenariusz -> test -> wynik. Agentka robi zadanie i commit sama, a decyzje mają klasę D1 albo D3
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
  `scripts/`, `retro/` (retrospektywy zmian z propozycjami zmian reguł), `tmp/` (pamięć robocza sesji, zawsze w
  `.gitignore`).

## Instalacja

Walidator bez instalacji, przypięty do commita:

```sh
uvx --from git+https://github.com/PioxolotlCori/maszynownia@<sha> masz check --base
```

`--base` bez wartości porównuje z `origin/<gałąź>` z `[repo] default_branch` w `.masz/config.toml` (domyślnie
`main`); w CI podaj konkretną bazę. W PR to `git merge-base` gałęzi docelowej i `HEAD`, a po wypchnięciu na gałąź
główną pierwszy rodzic commita (`HEAD^1`). Sam „poprzedni commit” z systemu CI (commit poprzedniego potoku) bywa głową
scalonego PR o tym samym drzewie co scalenie; różnica jest wtedy pusta i reguły o zmianach nic nie widzą.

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
komendy pluginu kopiują same. Repo z lintem markdown, który wymaga nagłówka pierwszego poziomu na początku pliku,
wyłącza go dla delt OpenSpec fragmentem [templates/standard.toml-snippet](templates/standard.toml-snippet) (osobny PR
bramek: luzuje lint, Z3). `masz akceptuj` uruchamia orkiestratorka (albo człowiek) przez `uvx` jak wyżej, z przypiętej
kopii albo z zainstalowanego narzędzia (`uv tool install git+...@<sha>`).

### Sesje etapów

Etap (`zmiana`, `plan`, `buduj`, `zamknij`) to osobna sesja uruchamiana przez orkiestratorkę - agenta, który rozmawia
z właścicielem - albo przez człowieka ([ADR 0012](docs/adr/0012-role-i-sesja-etapu.md)). Plugin ładuje się z kopii
maszynowni przypiętej do tego samego sha co w CI repo docelowego:

```sh
cd <repo docelowe>
claude -p --permission-mode bypassPermissions --plugin-dir <kopia> < brief.md
```

Brief zaczyna się od komendy, np. `/maszynownia:zmiana <ścieżka briefu albo opis>`. Z `--plugin-dir` działają
komendy, agentki i `masz` z `bin/`; `${CLAUDE_PLUGIN_ROOT}` jest podstawiany w treści komend, ale nie jest zmienną
powłoki agenta. Bez pluginu (`--add-dir <kopia>`) agentki pluginu nie działają.

## `masz`

- `masz check [--base <ref>] [--junit <raport.xml>] [--local]` - reguły układu L0, L1 i L3-L7 oraz śledzenia
  ustaleń U0-U7 i U9
  ([ADR 0002](docs/adr/0002-reguly-masz-check.md)). Wypisuje linie `KOD ścieżka: opis` i podsumowanie; `--json`
  daje wynik maszynowy. Kod wyjścia 1 przy każdym błędzie i przy każdej regule `UNMEASURED` - „nie zmierzono”
  nigdy nie znaczy „zaliczono”. W CI zawsze z `--base` i `--junit` z przebiegu testów; `--junit` można powtarzać
  (np. testy Rusta z nextest i testy przeglądarki z pytest), a test ze znacznikiem musi przejść w raporcie swojego
  języka. `--local` (tylko
  lokalnie, nigdy w CI) działa jak `[trace] junit = "optional"`: bez `--junit` pomija U4 zamiast oblewać.
  Reguła L7 (diagramy w dokumencie architektury) działa tylko po włączeniu w `.masz/config.toml`:

  ```toml
  [architecture]
  enabled = true
  # domyślne; nagłówki sekcji dopasowywane po początku
  doc = "docs/arch.md"
  connections = "service.app.yaml"
  components_heading = "Składniki"
  flow_heading = "Przepływ"
  ```

  Istniejące braki zapisuje `masz baseline --write` w tym samym PR, który włącza regułę. Wpisany klucz `connections`
  oznacza, że plik musi istnieć. Wyłączenie włączonej reguły jest błędem (wobec `--base`).
- `masz akceptuj <zmiana> [--etap spec|plan] --kto <kto> --dowod <dowód> [--wycofaj]` - zapis przyjęcia
  specyfikacji albo planu z sumami plików (mała zmiana: bez `--etap`, oba naraz) ([ADR 0006](docs/adr/0006-akceptacja.md),
  [ADR 0014](docs/adr/0014-samodzielnosc-i-klasy-z.md), [ADR 0017](docs/adr/0017-z3-przyjmuje-agentka.md)):
  `--kto <dostawca/model> --dowod "<notatka>"` po recenzji na innym modelu niż autorka
  ([ADR 0019](docs/adr/0019-uproszczenie.md)). Dostawca jest dowolny przy każdej klasie, także Z3. `masz
  akceptuj` odmawia, gdy nie ma linii `Autorka:` (w `stan.md` albo `proposal.md`), gdy `--kto` to ten sam model, także zapisany
  inaczej, albo nazwa niejednoznaczna, i gdy przy Z3 notatka nie ma `bezpieczeństwo: <co sprawdzono i wynik>`
  ([ADR 0021](docs/adr/0021-inny-model-wystarcza.md)); CI tego nie powtarza. Produkcja klienta:
  `--kto <imię> --dowod "<ID wiadomości>: „<cytat>”, <RRRR-MM-DD>; bezpieczeństwo: <wynik recenzji>"`.
- Mała zmiana ([ADR 0019](docs/adr/0019-uproszczenie.md)): linia `**Tryb**: mała` w `proposal.md`, klasa Z1 albo Z2,
  najwyżej 8 scenariuszy, bez `REMOVED` i `RENAMED`; ma `proposal.md`
  ([szablon](templates/change/mala.md)), deltę i `tasks.md`, a przyjmuje ją jedno `masz akceptuj` bez `--etap`.
- `masz zamknij <zmiana> --recenzja "<kto>: znaleziono: <co>; poprawiono: <co>" [--podglad "<notatka>"] [--cel "<zdolność>: <zdanie>"]` - zamknięcie zbudowanej zmiany
  ([ADR 0019](docs/adr/0019-uproszczenie.md)): nakłada deltę na specyfikację główną, przenosi zmianę do archiwum,
  poprawia linki względne, przelicza sumy i zapisuje `recenzja.md`. Odmawia bez zapisu, gdy zmiana nie jest gotowa albo `<kto>` to model autorki;
  commita nie robi. Przy Z3 `--recenzja` kończy się `; bezpieczeństwo: <co sprawdzono i wynik>`. `--cel` jest potrzebne dla nowej zdolności, a delta z `RENAMED` wymaga `openspec archive`.
- `masz stan [--json] [--junit <raport.xml>]` - zdolność -> wymagania -> scenariusze -> testy -> wynik oraz otwarte
  zmiany: etap, zadania i pokrycie scenariuszy delty (scenariusz -> testy -> wynik z `--junit`). `--json` to
  wersjonowany kontrakt dla konsumentów (schemat `masz-stan/1`, [ADR 0010](docs/adr/0010-kontrakt-danych-procesu.md)).
- `masz wersje [--json]` - wersje zasad przypięte w `.masz/wersje.toml` (repo i tag `vX.Y.Z`) wobec najnowszych
  tagów wydań: kod 0, gdy wszystkie są najnowsze, 3 przy „dirty”, 1, gdy czegoś nie da się zmierzyć
  ([ADR 0016](docs/adr/0016-wersje-zasad.md)).
- `masz baseline --write` - zapisuje istniejące naruszenia U2/U3/L7 jako dług początkowy, który może tylko maleć.

Dane procesu (etapy, role, akceptacje, bramki, klasy Z1-Z3, D1 i D3, ADR) dla konsumentów:
[docs/reference/proces.json](docs/reference/proces.json) (schemat `masz-proces/3`, ADR 0010).

Znacznik scenariusza w teście: `spec: ABC-123.1` ([ADR 0005](docs/adr/0005-identyfikatory-i-znacznik-w-tescie.md)).

## Plugin

- Komendy: `/maszynownia:zmiana` (wywiad albo brief, propozycja, delta), `/maszynownia:plan` (design i zadania),
  `/maszynownia:buduj` (zadanie po zadaniu), `/maszynownia:zamknij` (retrospektywa przy pełnej zmianie, `masz zamknij`, PR
  i scalenie wg klasy). Każda aktualizuje `stan.md` zmiany.
- Agentki: `analityczka` (propozycja i delta w `zmiana`), `wykonawczyni`, `weryfikatorka-zgodnosci`,
  `recenzentka-jakosci` (zawsze klasa wobec diffu; przy Z3, Z2 z siecią lub danymi osobowymi i zmianach CI,
  wdrożenia albo bramek także recenzja bezpieczeństwa). Wywiad prowadzi główna sesja, bo podagent
  z człowiekiem nie rozmawia; agentki są tam, gdzie potrzebny świeży kontekst (propozycja, wykonanie zadania,
  przegląd); `weryfikatorka-zgodnosci` działa tylko na żądanie. Mapowanie na role docelowej architektury agentów:
  [ADR 0012](docs/adr/0012-role-i-sesja-etapu.md).
- `bin/masz`: Claude Code dodaje `bin/` pluginu do PATH powłoki agenta, więc `masz` działa bez instalacji
  (potrzebuje `uv`, Pythona >= 3.13 dobiera sam); poza pluginem `uvx` jak wyżej.
- Paczki językowe: [packs/python](packs/python/wzorce.md), [packs/rust](packs/rust/wzorce.md) (nextest z raportem JUnit),
  [packs/godot](packs/godot/wzorce.md) (Godot 4.8, GDScript, GUT z raportem JUnit).

## Klasy zmian i decyzji

Klasa zmiany ([ADR 0014](docs/adr/0014-samodzielnosc-i-klasy-z.md)) wynika z wyzwalaczy w diffie i propozycji:
Z1 - bez zmiany zachowania albo zaostrzenie kontroli; Z2 - zmiana zachowania, zależność, sieć, dane osobowe,
migracja schematu, CI i wdrożenie, które niczego nie luzują; Z3 - sekrety, migracja danych, produkcja klienta,
uprawnienia, osłabienie kontroli sprawdzających agenta. Specyfikację i plan Z2 i Z3 przyjmuje recenzja na innym
modelu niż autorka, przy Z3 recenzja bezpieczeństwa ([ADR 0019](docs/adr/0019-uproszczenie.md), [ADR 0021](docs/adr/0021-inny-model-wystarcza.md)); zmianę z produkcją
klienta przyjmuje właściciel. Z2 i Z3
bez zmiany zachowania (np. podbita zależność, zmiana CI) idą ścieżką krótką: mały PR z recenzją całego diffu na
innym modelu niż autorka. Każda recenzja sprawdza klasę wobec diffu (wyzwalacz spoza propozycji = P1) i przy zmianie CI,
wdrożenia albo bramek, czy nie luzuje reguł (luzowanie = Z3).

Każda decyzja w trakcie pracy ma klasę ([ADR 0009](docs/adr/0009-klasy-decyzji.md)): D1 - agent robi sam i melduje,
także pytanie bez odpowiedzi rozstrzyga założeniem zapisanym w `proposal.md` albo `design.md`; D3 - tylko jawna
odpowiedź człowieka, brak odpowiedzi = dalej czeka (produkcja klienta: przyjęcie specyfikacji i planu i zgoda na
scalenie PR; krok, którego agentka nie może zrobić: wartość sekretu, konto właściciela, polecenie administratora;
sprzeczność bez decyzji, czerwony test spoza listy znanych błędów lokalnych w README repo, zmiana reguł procesu). Zapis `masz akceptuj` z dowodem robi orkiestratorka, nie sesja,
która pisała przyjmowane pliki, a scalenie PR akceptacją nie jest. Komendy zadają pytania w postaci `[D3] pytanie`.

Scala zawsze agentka ([ADR 0011](docs/adr/0011-zgoda-i-scalanie.md), [ADR 0017](docs/adr/0017-z3-przyjmuje-agentka.md)):
Z1 i Z2 po zielonym CI i przeglądzie bez P1/P2; Z3 po zielonym CI i recenzji bezpieczeństwa na innym modelu niż autorka bez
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

Repo stosuje własne reguły: CI uruchamia `masz check --base <baza> --junit .masz/tmp/junit.xml` na raporcie z kroku
testów. Baza: w PR punkt wspólny z gałęzią docelową, na `main` pierwszy rodzic commita (`.woodpecker.yaml`, `diff_base`;
test `tests/test_ci_base.py`). Zmiana zachowania samego narzędzia to zwykły PR z testem czerwonym przed kodem.

### Znane błędy lokalne

Brak. Lokalnie bez raportu JUnit: `uv run masz check --base --local` (pomija U4, nigdy w CI).

Licencja: [MIT](LICENSE).
