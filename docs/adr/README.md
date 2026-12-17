# Decyzje architektoniczne (ADR)

Format [MADR 4.0](https://adr.github.io/madr/): frontmatter (`status`, `date`, `decision-makers`, `consulted`,
`informed`, `enforced-by`), treść po polsku, nagłówki MADR po angielsku. Nazwa `NNNN-slug.md` (reguła L6).
Szkicem ADR jest `design.md` zmiany w `openspec/changes/<id>/`; decyzja trwalsza niż zmiana trafia tutaj przy jej
zamknięciu.

| Nr | Decyzja | Status |
| --- | --- | --- |
| [0001](0001-uklad-katalogow.md) | Układ katalogów - docs/, openspec/, .masz/ | accepted |
| [0002](0002-reguly-masz-check.md) | Reguły `masz check` - układ (L) i śledzenie ustaleń (U) | accepted |
| [0003](0003-przenosnosc.md) | Przenośność - rdzeń CLI i markdown, plugin jako nakładka | accepted |
| [0004](0004-format-specyfikacji.md) | Format specyfikacji - OpenSpec z linią `**ID**:` i treścią po polsku | accepted |
| [0005](0005-identyfikatory-i-znacznik-w-tescie.md) | Identyfikatory scenariuszy i znacznik `spec:` w teście | accepted |
| [0006](0006-akceptacja.md) | Akceptacja specyfikacji i planu - `akceptacja.yaml`, `masz akceptuj`, haki H1 i H2 | accepted |
| [0007](0007-klasy-ryzyka.md) | Klasy ryzyka zmiany K1-K3 | amended by ADR-0011 |
| [0008](0008-kontrakt-tury.md) | Kontrakt tury agenta - zlecenie, zakres, commit przez `masz tura` | accepted |
| [0009](0009-klasy-decyzji.md) | Klasy decyzji D1-D3 | accepted |
| [0010](0010-kontrakt-danych-procesu.md) | Kontrakt danych procesu dla konsumentów | accepted |
| [0011](0011-zgoda-i-scalanie.md) | Zgoda człowieka oddzielona od scalenia | accepted |
| [0012](0012-role-i-sesja-etapu.md) | Role agentek, analityczka i sesja etapu | accepted |
| [0013](0013-opis-stanu-zastanego.md) | Opis stanu zastanego - specyfikacja istniejących zdolności | accepted |
