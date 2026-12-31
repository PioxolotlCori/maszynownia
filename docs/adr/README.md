# Decyzje architektoniczne (ADR)

Format [MADR 4.0](https://adr.github.io/madr/): frontmatter (`status`, `date`, `decision-makers`, `consulted`,
`informed`, `enforced-by`), treść po polsku, nagłówki MADR po angielsku. Nazwa `NNNN-slug.md` (reguła L6).
Szkicem ADR jest `design.md` zmiany w `openspec/changes/<id>/`; decyzja trwalsza niż zmiana trafia tutaj przy jej
zamknięciu.

| Nr | Decyzja | Status |
| --- | --- | --- |
| [0001](0001-uklad-katalogow.md) | Układ katalogów - docs/, openspec/, .masz/ | accepted |
| [0002](0002-reguly-masz-check.md) | Reguły `masz check` - układ (L) i śledzenie ustaleń (U) | amended by ADR-0019 |
| [0003](0003-przenosnosc.md) | Przenośność - rdzeń CLI i markdown, plugin jako nakładka | accepted |
| [0004](0004-format-specyfikacji.md) | Format specyfikacji - OpenSpec z linią `**ID**:` i treścią po polsku | accepted |
| [0005](0005-identyfikatory-i-znacznik-w-tescie.md) | Identyfikatory scenariuszy i znacznik `spec:` w teście | accepted |
| [0006](0006-akceptacja.md) | Akceptacja specyfikacji i planu - `akceptacja.yaml`, `masz akceptuj`, haki H1 i H2 | amended by ADR-0014, ADR-0017, ADR-0019 |
| [0007](0007-klasy-ryzyka.md) | Klasy ryzyka zmiany K1-K3 | superseded by ADR-0014 |
| [0008](0008-kontrakt-tury.md) | Kontrakt tury agenta - zlecenie, zakres, commit przez `masz tura` | superseded by ADR-0019 |
| [0009](0009-klasy-decyzji.md) | Klasy decyzji D1-D3 | amended by ADR-0014, ADR-0017 |
| [0010](0010-kontrakt-danych-procesu.md) | Kontrakt danych procesu dla konsumentów | amended by ADR-0019 |
| [0011](0011-zgoda-i-scalanie.md) | Zgoda człowieka oddzielona od scalenia | amended by ADR-0014, ADR-0017 |
| [0012](0012-role-i-sesja-etapu.md) | Role agentek, analityczka i sesja etapu | amended by ADR-0019 |
| [0013](0013-opis-stanu-zastanego.md) | Opis stanu zastanego - specyfikacja istniejących zdolności | superseded by ADR-0019 |
| [0014](0014-samodzielnosc-i-klasy-z.md) | Samodzielność i klasy Z1-Z3 | amended by ADR-0015, ADR-0017, ADR-0019, ADR-0020 |
| [0015](0015-recenzja-zastepcza.md) | Recenzja zastępcza, gdy innego dostawcy nie ma | superseded by ADR-0019 |
| [0016](0016-wersje-zasad.md) | Wersje zasad przypięte w repo, „dirty” przy nowszych | accepted |
| [0017](0017-z3-przyjmuje-agentka.md) | Z3 przyjmuje i scala agentka, właściciel tylko do kroków, których agentka nie może zrobić | amended by ADR-0019, ADR-0021 |
| [0018](0018-godot-gut-i-skaner-gdscript.md) | Godot - GUT i własny skaner GDScript | amended by ADR-0019 |
| [0019](0019-uproszczenie.md) | Uproszczenie - mała zmiana, recenzja jako notatka, mniej blokad | amended by ADR-0020, ADR-0021 |
| [0020](0020-pytanie-i-podglad.md) | Właściciel pytany przed budową, wczesny podgląd, treściwa notatka recenzji | accepted |
| [0021](0021-inny-model-wystarcza.md) | Inny model tego samego dostawcy wystarcza, także przy Z3 | accepted |
