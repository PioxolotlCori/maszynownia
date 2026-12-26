# Paczka godot: wzorce i pułapki

Godot 4.8, GDScript, testy w [GUT](https://github.com/bitwes/Gut) 9.7.1 (MIT). C# w Godocie jest poza paczką.
Polecenia są w [pack.toml](pack.toml); dlaczego GUT, a nie gdUnit4:
[ADR 0018](../../docs/adr/0018-godot-gut-i-skaner-gdscript.md).

## Wejście pod paczkę

`<projekt>` to katalog z `project.godot` (może być podkatalogiem repo; wtedy ustaw `GODOT_PROJECT=<projekt>`).
Polecenia są dla powłoki POSIX (na Windows Git Bash); `GODOT` wskazuje program Godota w wersji konsolowej.

1. GUT: katalog `addons/gut` z tagu `v9.7.1` (commit `aeb5d4f3f7f0a6c9b5e178876d6c99b791fda605`) skopiuj do
   `<projekt>/addons/gut` i dodaj do gita. Wtyczki w edytorze nie trzeba włączać.
2. Pliki z `templates/`:

   | Z paczki | Do repo |
   | --- | --- |
   | [gutconfig.json](templates/gutconfig.json) | `<projekt>/.gutconfig.json` |
   | [post_run.gd](templates/post_run.gd) | `<projekt>/tests/gut_post_run.gd` |
   | [gdlintrc.yml](templates/gdlintrc.yml) | `gdlintrc` w korzeniu repo |
   | [gdformatrc.yml](templates/gdformatrc.yml) | `gdformatrc` w korzeniu repo |

3. Tabele `[trace]` i `[repo]` z `pack.toml` do `.masz/config.toml`. Gdy w repo są też inne projekty Godota, zawęź
   globy do swojego (`gra/**/*.gd`, `gra/tests/**`, ...): dwa projekty z testem o tej samej ścieżce są niejednoznaczne.
4. `.gitignore`: `.godot/` i `.masz/tmp/`. Pliki `.uid` i `.import` idą do gita (bez nich znikają powiązania scen
   ze skryptami i ustawienia importu).
5. Uruchom `import`, dodaj powstałe `.uid` i `.import`, potem `test`, `lint`, `format`, `check`.

Wszystko to wchodzi w PR-ze, który dodaje `.masz/config.toml`. Później `.gutconfig.json`, `gut_post_run.gd`
i `addons/gut/**` są bramkami (U9): zmieniają się w osobnym PR-ze, bez kodu gry. Zmiana `gdlintrc` albo `gdformatrc`
daje uwagę `note U9`, którą rozstrzyga recenzentka.

## Znacznik scenariusza

Znacznik stoi w komentarzu w treści testu albo tuż nad nim (nad jego adnotacjami), obok linii `Defect:`:

```gdscript
extends GutTest

const Genome = preload("res://src/genome.gd")


func test_damaged_code_is_rejected() -> void:
	# Defect: a damaged genome is accepted and produces a broken creature.
	# spec: GEN-001.2
	assert_null(Genome.decode("ACGX"))
```

- Kilka scenariuszy w jednym teście: `spec: GEN-001.1, GEN-001.2`.
- Test to `func test_...` w skrypcie `tests/**/test_*.gd` albo w klasie wewnętrznej `class Test...: extends GutTest`.
- Znacznik poza testem (funkcja pomocnicza, `before_each`, nad klasą) to błąd U4. Tekst w napisie nie jest
  znacznikiem.

- **Bez asercji w `before_each` i `after_each`.** GUT dolicza je do testu, więc pusty test byłby zaliczony. U4 oblewa
  znaczniki w klasie z takim hakiem; haka odziedziczonego z innego pliku ani funkcji wołanej z haka nie sprawdza.
- Test odziedziczony z bazy, której nazwa nie zaczyna się od `test_`, jest w raporcie tylko pod skryptem potomnym:
  znacznik w bazie będzie „brakujący”.

## Dopasowanie do raportu (U4)

Dokładne: `classname` = ścieżka skryptu od `project.godot` (`tests/genome/test_code.gd`), dla klasy wewnętrznej
z dopisanym `.TestNazwa`; `name` = nazwa funkcji. Zaliczony jest tylko przypadek ze statusem `pass`.

| Co się stało | Raport GUT | Kod wyjścia GUT | `masz` U4 |
| --- | --- | --- | --- |
| `pending("...")` | `<skipped>` | 0 | błąd |
| test bez asercji | tylko `status="no asserts"` | 0 | błąd |
| pusty test, asercja w `before_each` albo `after_each` | `status="pass"` | 0 | błąd |
| błąd w trakcie testu, `push_error` | `<failure>` | 1 | błąd |
| skrypt się nie wczytał (składnia, nieznana klasa) | brak przypadków | 0, z `gut_post_run.gd` 1 | błąd (brak) |
| brak importu na czystym klonie | brak pliku | 0 | `UNMEASURED` |
| test z parametrami | jeden przypadek na wszystkie zestawy | 1, gdy któryś oblał | błąd, gdy któryś oblał |

Do `--junit` podawaj tylko raport swojego projektu: przy zawężonych globach imiennik z drugiego projektu Godota w repo
nie zostanie wykryty.

## Kod gry

- **Logika bez scen.** Zasady (genom, dziedziczenie, zapis) w klasach `extends RefCounted` w `src/`: bez `Node`,
  `get_tree()`, autoloadów i sygnałów scen. Scena tylko pokazuje wynik i woła logikę. Taki test jest szybki i działa
  bez okna.
- **Losowość z ziarnem.** Logika dostaje `RandomNumberGenerator` jako argument; test ustawia `rng.seed`. Bez
  globalnych `randi()`, `randf()`, `Array.shuffle()` i `pick_random()` (korzystają ze wspólnego stanu). Kolejność
  losowań jest częścią zachowania: dodanie losowania w środku zmienia wszystkie następne wyniki. Zapis gry trzyma
  `seed` i `state` jako napisy (liczby w JSON, niżej).
- **Typy wszędzie.** Zmienne, argumenty i wyniki funkcji. W `project.godot`:

  ```ini
  [debug]

  gdscript/warnings/untyped_declaration=2
  ```

  Wtedy skrypt bez typu się nie wczytuje, więc oblewa testy, które go używają. `project.godot` nie jest bramką
  (zmienia się z grą co chwilę): recenzja patrzy, czy nikt nie poluzował sekcji `[debug]`. `override.cfg`, który
  te ustawienia nadpisuje, daje przy zmianie uwagę `note U9`.

## Niezaufane dane: zapis gry i paczki treści

Gracz może dostać plik od kogoś obcego. Sprawdzone na 4.8: poniższe wykonuje kod albo tworzy obiekty z pliku.

| Nie używaj na pliku od gracza | Dlaczego |
| --- | --- |
| `load`, `ResourceLoader` na `.tres`, `.res`, `.tscn` | wbudowany skrypt wykonuje się przy wczytaniu |
| `str_to_var`, `ConfigFile.load` | tworzą obiekty, wczytują zasoby i wykonują kod z tekstu |
| `bytes_to_var_with_objects`, `get_var(true)` | tworzą obiekty ze skryptami |
| `ProjectSettings.load_resource_pack` | paczka `.pck` niesie skrypty i podmienia pliki gry |

- Format: JSON (`JSON.parse_string`), numer wersji, limit rozmiaru pliku przed wczytaniem, sprawdzenie każdego pola
  (typ, zakres, lista dozwolonych nazw, długość tablic), a przy błędzie odrzucenie całości z komunikatem.
- Ścieżki i nazwy zasobów z pliku nigdy nie idą wprost do `load`: plik podaje identyfikator, a gra ma własną tabelę
  identyfikator -> zasób. Obrazki z paczki: `Image.load_from_file`, nie `load`.
- JSON zamienia każdą liczbę na `float`: całkowite powyżej 2^53 tracą dokładność (`9007199254740993` wraca jako
  `9007199254740992`). Ziarna i duże identyfikatory zapisuj jako napisy.
- Testy: zapis i odczyt daje to samo, stary numer wersji się wczytuje, a plik ucięty, z polem złego typu
  i z nieznaną nazwą jest odrzucany.

## Pułapki

- **Kod wyjścia Godota nie mówi o błędach skryptu.** `--import` i `--quit-after` zwracają 0 mimo `SCRIPT ERROR`.
  Uruchomienie gry bez okna sprawdzaj po tekście: brak linii `SCRIPT ERROR`, `Parse Error` i `ERROR:`.
- Krok `test` musi być w CI bramką obok `check`: oblane `before_all` nie zmienia statusu testów w raporcie.
- Krok `test` w CI potrzebuje limitu czasu: zepsuty `gut_post_run.gd` i `use_parameters([])` wieszają przebieg.
- Raport GUT da się celowo sfałszować z wnętrza testu przez `]]>` w `pending(...)`: znane ograniczenie, wyłapuje je
  recenzja.
- Na czystym klonie i po dodaniu `class_name` najpierw `import`: bez niego GUT nie zna swoich klas i kończy się kodem
  0 bez raportu. Polecenie `test` robi import samo.
- Raport leży w `.godot/`, bo ten katalog istnieje po imporcie; GUT nie tworzy katalogu raportu i mimo braku pliku
  zwraca 0.
- `-gselect`, `-gtest` i `-gunit_test_name` są do pracy lokalnej: raport z takiego przebiegu nie ma reszty testów.
- Oczekiwany błąd potwierdź w teście (`assert_engine_error`, `assert_push_error`), inaczej GUT go obleje. Nie
  skracaj `failure_error_types` w konfiguracji.
- Nazwy testów mogą mieć polskie litery (`func test_zażółć`): dopuszcza je `gdlintrc` z paczki, domyślny gdlint nie.
- `gdtoolkit` 4.8.0 czyta składnię 4.8 (sprawdzone: `@abstract`, argumenty `...`, słowniki z typami, `match`
  z `when`). Nie sprawdza typów ani nazw; to robi dopiero wczytanie skryptu w Godocie.
- GUT 9.7.1 deklaruje zgodność z 4.7.x; na 4.8 przeszedł próbę z ADR 0018. Gdy wyjdzie wydanie dla 4.8, podbij je
  osobnym PR-em.
