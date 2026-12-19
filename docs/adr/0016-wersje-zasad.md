---
status: accepted
date: 2026-12-19
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz wersje (.masz/wersje.toml, kod wyjścia 0/3/1); U9 (plik przypięć jest bramką); krok CI repo usług z szablonu
---

# ADR 0016: Wersje zasad przypięte w repo, „dirty” przy nowszych

Pomysł właściciela repo z 2026-12-19: repo zapisuje wersje zasad (standardu i maszynowni), wobec których je
ostatnio sprawdzono; CI porównuje je z bieżącymi wersjami, różnica oznacza „dirty” i pełne sprawdzenie, a podbicie
wersji to osobny PR z pełnym sprawdzeniem.

## Context and Problem Statement

Repo przypinało maszynownię przez sha commita w potoku CI, a standard wcale: szablon kopiuje się raz, przy zakładaniu
repo. Po wydaniu nowych zasad nikt nie widzi, które repo działa jeszcze na starych, a sha nie mówi, czy zmiana jest
duża, ani czy jest wydaniem, czy przypadkowym commitem. Jak pokazać, że repo zostało w tyle, i jak bezpiecznie przejść
na nowe zasady?

## Decision Drivers

- Repo na starych zasadach ma być widoczne bez czytania potoków.
- Wydanie zasad nie może zatrzymać pracy w repo, które jeszcze nie przeszło (nowa reguła nie oblewa cudzych PR-ów).
- Przejście na nowe zasady ma być sprawdzone w całości i oglądane osobno, nie przy okazji zmiany kodu.

## Considered Options

1. Sha commitów w potoku CI (stan dotychczasowy).
2. Tagi wydań `vMAJOR.MINOR.PATCH` repo zasad, przypięte w `.masz/wersje.toml`, i `masz wersje` porównujące je
   z najnowszym tagiem.
3. Zawsze najnowsze zasady (bez przypięcia).

## Decision Outcome

Opcja 2.

- `.masz/wersje.toml`: tabela na repo zasad, dokładnie klucze `repo` (adres dla `git ls-remote`) i `tag`
  (`vMAJOR.MINOR.PATCH`). Nieznany klucz, zły tag albo pusty plik to błąd, nie cichy domyślny stan.
- `masz wersje [--json]` czyta tagi każdego repo przez `git ls-remote --tags`, bierze najwyższy tag wydania
  (porównanie liczbowe; tagi spoza wzoru, np. `-rc1` albo z zerem wiodącym, się nie liczą) i zwraca kod 0, gdy
  każde przypięcie jest najnowsze, 3 przy „dirty”, 1, gdy czegoś nie da się zmierzyć (repo nieosiągalne,
  przypiętego tagu nie ma). Przy kilku przypięciach „nie zmierzono” wygrywa z „dirty”. Kod 2 zostaje dla błędu
  wywołania (argparse), żeby literówka w CI nie udawała „dirty”. „Nie zmierzono” nigdy nie znaczy „aktualne”.
  Adres repo nie może zaczynać się od `-` (nie trafi do gita jako opcja).
- Plik przypięć jest bramką (U9): podbicie zmienia zasady, które sprawdzają agenta, więc idzie osobnym PR-em, bez kodu.
- CI repo bierze zasady z przypiętego tagu (blokująco) i uruchamia `masz wersje` jako krok nieblokujący. Przy „dirty”
  ten krok jest czerwony, a potok zielony. Krok uruchamia `masz check` z najnowszego tagu i pokazuje zmiany zasad
  między tagami, więc widać, co przyniesie podbicie. PR podbicia uruchamia już blokująco nowe zasady na całym drzewie.
  `masz check` sprawdza całe drzewo przy każdym przebiegu; `--base` dokłada tylko reguły diffu.

### Consequences

- Dobre: wydanie zasad to tag z opisem zmian, a „dirty” widać w każdym potoku repo, które zostało w tyle.
- Dobre: nowa reguła nie oblewa PR-ów w repo na starej wersji, dopóki PR podbicia jej nie przyjmie.
- Złe: repo zasad musi tagować wydania (krok w opisie wydania); commit bez tagu nie dociera do żadnego repo.
- Złe: dopóki potok nie ruszy, „dirty” nie pojawi się w repo, w którym nic się nie dzieje (nocne sprawdzenie
  dryfu przez strażnika zgodności to osobny krok).

## Pros and Cons of the Options

### Sha commitów

- Dobre: zero nowego kodu.
- Złe: nie widać, że repo zostało w tyle; sha nie mówi, czy to wydanie.

### Zawsze najnowsze zasady

- Dobre: nikt nie zostaje w tyle.
- Złe: wydanie reguły oblewa naraz wszystkie otwarte PR-y we wszystkich repo; brak osobnego, sprawdzonego przejścia.
