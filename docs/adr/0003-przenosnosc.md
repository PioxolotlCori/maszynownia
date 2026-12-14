---
status: accepted
date: 2026-12-14
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: pyproject.toml (dependencies = []), CI krok masz
---

# ADR 0003: Przenośność - rdzeń CLI i markdown, plugin jako nakładka

## Context and Problem Statement

Maszynownia ma działać w Claude Code, w opencode i w podobnych narzędziach agentowych, a jej bramki mają dawać ten
sam wynik u agenta i w CI. W jakiej postaci dostarczać logikę, żeby nie przywiązać jej do jednego narzędzia?

## Decision Drivers

- Jedna implementacja reguł dla agenta, haka i CI.
- Instalacja bez środowiska i zależności: jedno polecenie, przypięte do commita.
- Brak logiki zapisanej tylko w formacie jednego narzędzia.

## Considered Options

- Rdzeń: CLI `masz` (Python, tylko biblioteka standardowa) + skille, komendy i role w markdown; plugin Claude Code
  jako cienka nakładka.
- Logika w pluginie Claude Code (haki i komendy), CI z osobnymi skryptami.
- CLI z zależnościami (parsery YAML/markdown).

## Decision Outcome

Wybrana opcja: rdzeń CLI w bibliotece standardowej i markdown, bo jest jedynym miejscem, z którego korzystają
wszystkie narzędzia i CI.

- `masz` uruchamia się bez instalacji: `uvx --from git+https://github.com/PioxolotlHermes/maszynownia@<sha> masz check`.
  Python >= 3.13, zero zależności runtime (TOML przez `tomllib`, git przez `subprocess`).
- Skille, komendy i role to pliki markdown w repo (od E1); każde narzędzie czyta je przez własny mechanizm.
- Plugin Claude Code to `.claude-plugin/plugin.json` i `.claude-plugin/marketplace.json` (`"source": "./"`),
  bez własnej logiki. Hak agenta wywołuje `masz`, tak samo jak krok `masz` w CI. `bin/masz` uruchamia `masz`
  ze źródeł pluginu (Claude Code dodaje `bin/` pluginu do PATH powłoki agenta); inne narzędzia używają `uvx`.
- Komendy, które rozmawiają z człowiekiem (`zmiana`, `plan`, `zamknij`), prowadzi główna sesja; agentki są tylko
  tam, gdzie potrzebny jest świeży kontekst bez rozmowy (wykonanie zadania, weryfikacja, przegląd). Mniej ról =
  mniej plików do przeniesienia do kolejnych narzędzi.
- opencode i podobne: nakładka później, na tych samych plikach markdown i tym samym `masz`.

### Consequences

- Dobre, bo wynik bramki lokalnie i w CI pochodzi z tego samego kodu i tej samej wersji (przypięty sha).
- Dobre, bo brak zależności = brak łańcucha dostaw do przeglądu i aktualizacji.
- Złe, bo YAML (`openspec/config.yaml`, `akceptacja.yaml`) trzeba czytać własnym, ograniczonym parserem albo
  przez CLI OpenSpec; zakres parsera ustalamy w E1.

### Confirmation

`pyproject.toml` ma `dependencies = []`; CI uruchamia `masz check` na samym repo; przegląd pilnuje, by logika nie
trafiała do plików specyficznych dla jednego narzędzia.

## Pros and Cons of the Options

### Logika w pluginie Claude Code

- Dobre, bo najszybsza droga do działania w jednym narzędziu.
- Złe, bo opencode i CI potrzebowałyby drugiej implementacji, a dwie implementacje dryfują.

### CLI z zależnościami

- Dobre, bo gotowe parsery.
- Złe, bo instalacja przez `uvx` ciągnie paczki, które trzeba przypinać, skanować i aktualizować.
