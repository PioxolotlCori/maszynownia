---
status: accepted
date: 2026-12-30
decision-makers: [Piotr Maszlanka]
consulted: []
informed: []
enforced-by: masz akceptuj i masz zamknij (src/maszynownia/trace/owner.py), recenzja specyfikacji i planu
---

# ADR 0020: Właściciel pytany przed budową, wczesny podgląd, treściwa notatka recenzji

Zmienia częściowo [ADR 0019](0019-uproszczenie.md) (małą zmianę i zapis recenzji) oraz
[ADR 0014](0014-samodzielnosc-i-klasy-z.md) (pytania do właściciela).

## Context and Problem Statement

Bramki pilnują, czy powstało to, co zapisano, ale nie, czy zapisano to, czego chce właściciel. Przegląd dwóch projektów
z ostatniego tygodnia grudnia 2026:

- pierwsze wydanie jednego z nich zaczęło od plików do urządzenia, którego właściciel nie ma; założenia nie było nawet
  w `proposal.md`, a recenzja specyfikacji go nie zauważyła;
- właściciel zobaczył wygląd po całym wydaniu i dopiero wtedy zmienił układ ekranu;
- pięć kroków szło jako jedna zmiana, a sprawdzenia ręczne czekały na koniec i przeszły do następnej;
- `recenzja.md` mówi często tylko „przyjęte”, więc nie da się policzyć, co łapie recenzja.

## Decision Outcome

- **Pytanie przed budową.** Linia `**Właściciel**` w `proposal.md`: `zapytano <data>: ...` albo `bez pytań: <powód>`. Najwyżej trzy
  pytania w jednej wiadomości, z rekomendacją, tylko o założenia, od których zależy, co powstanie. To dalej D1: brak odpowiedzi
  nie zatrzymuje pracy na stałe, przyjmuje się rekomendację i zapisuje ją.
- **Podgląd.** Linia `**Podgląd**`: `po zadaniu 1.<n>` albo `nie dotyczy: <powód>`. Zadanie leży w pierwszym kroku planu.
  `masz zamknij` wymaga wtedy `--podglad` z datą i odpowiedzią (także „bez odpowiedzi”).
- **Notatka recenzji.** `znaleziono: ...; poprawiono: ...` albo `znaleziono: nic; sprawdzono: ...`.
- **Wielkość.** Ponad 30 scenariuszy w delcie wymaga linii `**Podział**` z powodem. Sprawdzenie ręczne należy do kroku, którego
  dotyczy, i nie przechodzi do następnej zmiany.

Obie linie obowiązują też małą zmianę. Zmiany przyjęte wcześniej zamyka się bez nich; potrzebuje ich dopiero ponowne
przyjęcie specyfikacji.

### Consequences

- Dobrze: błędne założenie i zły układ ekranu wychodzą przed budową reszty.
- Źle: dwie linie więcej w każdej propozycji i jedna wiadomość do właściciela.
- `masz` sprawdza obecność i postać linii, nie prawdę: tę ocenia recenzentka. `masz check` w CI tego nie powtarza.
- Wyzwalacz przeglądu: gdy większość zmian ma „bez pytań” albo „nie dotyczy”, a poprawki po właścicielu dalej wracają.
