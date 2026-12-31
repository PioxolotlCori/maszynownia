# Zmiany w wydaniach

Najnowsze na górze. Wcześniejsze wydania (do 0.6.0) opisują ich pull requesty i [decyzje](adr/README.md).

## 0.7.0

Decyzja: [ADR 0021](adr/0021-inny-model-wystarcza.md).

- Recenzja na innym modelu niż autorka wystarcza przy każdej klasie, także Z3. Brak innego dostawcy nie wymaga próby ani
  wpisu zaległości (w kodzie tak jest od 0.4.0; teraz pilnują tego testy).
- `.masz/zalegle-recenzje.md` zostaje w repozytorium, które go ma.
- `masz akceptuj` rozpoznaje częste inne zapisy modelu autorki i odmawia przy nazwie niejednoznacznej. `masz zamknij` sprawdza
  tak samo, kto recenzował cały diff; zmianie bez linii `Autorka:` dopisz ją w `stan.md`.
- Zmiana Z3 (albo bez czytelnej linii `**Klasa**`) potrzebuje w `--dowod` i w `--recenzja` tekstu
  `bezpieczeństwo: <co sprawdzono i wynik>`.

Po podniesieniu wersji: `masz check` w CI nie ma nowych błędów, a przyjętych zmian nie przyjmuje się ponownie. Zmiana Z3 w toku
potrzebuje nowego tekstu dopiero przy następnym `masz akceptuj` albo `masz zamknij`.
