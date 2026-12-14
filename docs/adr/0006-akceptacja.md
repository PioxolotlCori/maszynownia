---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz check U5; haki H1, H2 (masz hook pre-tool-use)
---

# ADR 0006: Akceptacja specyfikacji i planu - `akceptacja.yaml`, `masz akceptuj`, haki H1 i H2

## Context and Problem Statement

OpenSpec nie ma bramek akceptacji człowieka. Zmiana zachowania ma być budowana dopiero po zaakceptowaniu
specyfikacji i planu, a po akceptacji nie może się po cichu zmienić. Jak zapisać akceptację, kto może ją zapisać
i co pilnuje, że zaakceptowane pliki są tymi, które zbudowano?

## Decision Drivers

- Akceptuje człowiek; agent nie może zaakceptować własnej pracy.
- Zapis sprawdzalny w CI bez dostępu do kanału, w którym padła zgoda.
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
- Kto: człowiek, we własnej powłoce albo w Claude Code przez `!masz akceptuj ...` (tryb powłoki użytkownika; że
  haki go nie obejmują, potwierdzamy na pierwszej zmianie pilotowej).

U5 w `masz check`:

- Każdy wpis: zbiór plików i sumy zgadzają się z bieżącymi plikami (zmieniony, dodany, usunięty plik = błąd).
- Gdy diff względem `--base` dotyka ścieżek kodu (`[trace] code`) i dotyka katalogu zmiany, zmiana musi mieć oba
  wpisy. Bez `--base` przy otwartych zmianach: `UNMEASURED`.

Haki agenta (`hooks/hooks.json`, skrypt woła `masz hook pre-tool-use`; haki tylko odmawiają):

- H1 (`Bash`): odmawia poleceń `masz akceptuj` (także przez `uvx` i `python -m maszynownia`) i poleceń powłoki,
  które mogłyby zapisać `akceptacja.yaml` (przekierowanie, `sed`, `cp`, `mv`, `python` ...; lista orientacyjna).
- H2 (`Edit`, `MultiEdit`, `Write`, `NotebookEdit`): odmawia zapisu `akceptacja.yaml` i każdej zmiany pliku
  objętego zaakceptowanym wpisem, chyba że suma po zmianie jest taka sama (odhaczenie zadania). Dodanie nowej delty
  po akceptacji specyfikacji też jest odmawiane.
- Hak, który nie może się uruchomić (brak `uv` albo Pythona >= 3.13), odmawia wywołania (kod 2).

### Consequences

- Dobre, bo akceptacja i jej zakres są w repo, w historii git i w archiwum zmiany.
- Dobre, bo każda zmiana zaakceptowanego pliku jest czerwona w CI, nawet gdy agent obszedł hak.
- Złe, bo CI nie sprawdza, że `dowod` wskazuje prawdziwą zgodę: agent poza hakami (np. inne narzędzie bez haków)
  może zapisać plik sam. Weryfikacja odnośnika przez polecenie z profilu repo jest planowana później.
- Złe, bo kod zmieniony w PR, który nie dotyka katalogu zmiany, nie jest przypisany do żadnej zmiany; taki PR
  obowiązuje tylko CI (klasa bez zmiany zachowania).

### Confirmation

Testy w `tests/test_acceptance.py`: zmiana sumy po akceptacji i kod bez akceptacji planu dają U5 czerwone, plan
bez specyfikacji jest odrzucany, H1 blokuje akceptację przez agenta, H2 blokuje edycję zaakceptowanego pliku
i przepuszcza odhaczenie zadania.

## Pros and Cons of the Options

### Zatwierdzenie PR na platformie git

- Dobre, bo tożsamość zatwierdzającego daje platforma.
- Złe, bo specyfikacja i plan są akceptowane przed budową, często w osobnych PR albo bez PR.
- Złe, bo sprawdzenie wymaga API platformy w CI i nie działa lokalnie.

### Podpisany commit lub tag

- Dobre, bo kryptograficzny dowód autora.
- Złe, bo wymaga kluczy u każdego akceptującego i nie mówi, które pliki zaakceptowano.
