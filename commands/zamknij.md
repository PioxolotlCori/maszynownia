---
description: Zamknięcie zbudowanej zmiany - retrospektywa z propozycjami, archiwizacja OpenSpec, ADR z trwałych decyzji, PR z klasą zmiany, scalenie wg klasy (Z3 po recenzji bezpieczeństwa innego dostawcy; produkcja klienta po zgodzie D3)
argument-hint: <id zmiany>
---

# Zamknięcie zmiany

Zmiana: $ARGUMENTS

Komendę prowadzi główna sesja sama. `masz` jak w komendzie `zmiana` (z `bin/` pluginu, przez `uvx` albo z przypiętej
kopii wg README maszynowni). Do człowieka idą tylko pytania `[D3]` (ADR 0009, 0014 i 0017 maszynowni); D3 bez
odpowiedzi = czekasz, nigdy nie zakładasz zgody.

1. Sprawdź, że wszystkie zadania w `tasks.md` są odhaczone, `werdykty.md` ma wiersz `ZGODNE` dla każdego numeru
   zadania i wiersz `recenzja` z `brak P1/P2` (szablon `${CLAUDE_PLUGIN_ROOT}/templates/change/werdykty.md`),
   a tabela „Pytania do człowieka” w `stan.md` nie ma otwartych D3. Inaczej przerwij i wypisz, czego brakuje.
   Zamknięcie idzie w tym samym PR co budowa, przed scaleniem: zbudowana, niezamknięta zmiana oblewa U6.
2. Sprzeczność `proposal.md` i `design.md` (zakres, zachowanie, klasa): wygrywa `design.md` tylko wtedy, gdy zapisuje
   decyzję z datą (kto, kiedy, co rozstrzygnął), przyjętą razem z planem. Inaczej zatrzymaj się i zadaj pytanie `[D3]` z obiema
   wersjami; zamknięcie czeka na odpowiedź.
3. Retrospektywa: utwórz `.masz/retro/<RRRR-MM-DD>-<id>.md` z szablonu
   `${CLAUDE_PLUGIN_ROOT}/templates/retro.md` (data zamknięcia). Pięć linii: rundy poprawek po przeglądzie, co
   wykryła bramka, co dopiero człowiek, co było niejasne w specyfikacji, ile trwało. Potem propozycje zmian reguł
   repo albo komend maszynowni, każda z polami: propozycja, uzasadnienie, właściciel, status `proponowane`.
   Nie zmieniasz reguł, komend ani konfiguracji bramek sama: przyjęcie propozycji to decyzja `[D3]` właściciela
   i osobny PR, który zmienia regułę i status na `przyjęte (PR ...)`; odrzucenie zmienia status na `odrzucone`
   z powodem. Zacommituj plik.
4. Testy z raportem JUnit (w `.masz/tmp/`) i `masz check --base --junit <raport>` na czystym drzewie;
   zapisz sha HEAD, przy którym powstał raport. Wynik ma być zielony. Dopuszczalne są tylko błędy, które README repo
   wymienia jako znane błędy lokalne (np. brak narzędzia w środowisku lokalnym), dokładnie w opisanej tam postaci.
   Każdy inny czerwony test albo reguła = stop i pytanie `[D3]`; nie zamykaj zmiany z czerwonymi testami.
5. Przed archiwizacją zapisz w `stan.md` etap zamknięcia (kiedy, wynik `masz check`, plik retrospektywy); od teraz
   plik jest historią i archiwizuje się razem ze zmianą.
6. Decyzje z `design.md`, które mają obowiązywać dłużej niż zmiana, przenieś do nowych ADR w `docs/adr/` (MADR,
   `enforced-by`). Uzupełnij `docs/` tylko tam, gdzie zmiana dotyka opisanego zachowania.
7. Zarchiwizuj: `openspec archive <id> --yes` (wersja OpenSpec przypięta w repo).
   - Nowa zdolność: OpenSpec wpisuje w `## Purpose` tekst „TBD - created by archiving ...”. Zastąp go celem
     zdolności z `proposal.md` (sekcja Why, jedno-dwa zdania). `masz check` (L5) oblewa, gdy tekst zostanie.
   - Sprawdź, że linie `**ID**:` przetrwały w `openspec/specs/`.
   - Uruchom ponownie `masz check --base --junit <raport>` (L5, U1, U2, U5, U6, U7). Raport z kroku 4 wolno
     użyć tylko, gdy od jego commita zmieniły się wyłącznie pliki w `openspec/` i `docs/`:
     `git diff --name-only <sha raportu> -- . ':!openspec/' ':!docs/'` i
     `git status --porcelain --untracked-files=all -- . ':!openspec/' ':!docs/'` są puste. Inaczej uruchom testy
     ponownie.
8. PR: otwórz jako draft (jeśli jeszcze go nie ma). Tytuł wg konwencji repo (np. conventional commits z `AGENTS.md`
   albo `CONTRIBUTING.md`), przy Z3 z `Z3` w tytule lub etykiecie. Przy Z3 opis zaczyna się polem
   `Z3: co i dlaczego` (który wyzwalacz, co się zmienia, dlaczego; jedno, dwa zdania), żeby właściciel mógł takie PR-y
   odszukać (ADR 0017). Opis: podsumowanie w 6 liniach z `proposal.md`,
   klasa zmiany z wyzwalaczami, autorka (dostawca i model), przyjęcia (kto, kiedy, dowód z `akceptacja.yaml`:
   werdykt recenzentki albo wiadomość właściciela), lista scenariuszy z testami (`masz stan`), plik retrospektywy
   z liczbą propozycji, wynik kontroli klasy wobec diffu, znaleziska recenzji bezpieczeństwa (Z3, Z2 z siecią lub
   danymi osobowymi, każda zmiana CI, wdrożenia albo bramek) i podstawa scalenia (werdykty i recenzja bezpieczeństwa
   innego dostawcy; przy produkcji klienta zgoda D3, ADR 0011 maszynowni).
9. Scalenie. Dowód „zielone CI” dotyczy konkretnego commita: liczy się tylko przebieg CI na ostatnim commicie PR;
   każdy nowy commit = czekaj na nowy przebieg. Po zielonym CI przełącz PR z draft na ready.
   PR ścieżki krótkiej (Z2 albo Z3 bez zmiany zachowania, bez katalogu zmiany, ADR 0014) nie przechodzi przez tę
   komendę, ale scala się tak samo: recenzja całego diffu przez innego dostawcę, potem reguły niżej.
   - Z1, Z2 (`D1`): scalasz sama po zielonym CI na ostatnim commicie i bez P1/P2 w recenzji; przy Z2 także werdykt
     `ZGODNE` po każdym zadaniu i przyjęcia specyfikacji i planu z werdyktem recenzentki innego dostawcy. Z1 bez
     katalogu zmiany: recenzja całego diffu przez innego dostawcę niż autorka (orkiestratorka), wynik w opisie PR.
     Po scaleniu zamelduj to w kanale rozmowy (D1, melduj po fakcie).
   - Z3 (`D1`, ADR 0017 maszynowni): scalasz sama po zielonym CI na ostatnim commicie, gdy recenzja bezpieczeństwa
     całego diffu przez innego dostawcę niż autorka (orkiestratorka; gdy go nie ma, zastępcza wg ADR 0015 z wpisem
     `- pr-<numer>` w `.masz/zalegle-recenzje.md`) nie ma P1 ani P2, a wynik jest w opisie PR. Po scaleniu zamelduj to w kanale
     rozmowy (informacja, nie pytanie; pole `Z3: co i dlaczego`). Do tego:
     - migracja danych: najpierw próba na sucho na kopii danych (polecenie, liczba zmienionych rekordów, czas,
       droga wstecz) i jej wynik w opisie PR; bez niej nie scalasz;
     - osłabienie kontroli: powód, ryzyko i wyzwalacz powrotu w opisie PR albo wiersz w rejestrze odstępstw repo;
       recenzja potwierdza, że poluzowanie jest tak wąskie, jak opisano;
     - krok, którego agentka nie może zrobić (wartość sekretu, konto właściciela, polecenie administratora): prośba do
       właściciela tylko o ten krok, z dokładnymi krokami; nie o zgodę na całą zmianę.
   - Produkcja klienta (`D3`): najpierw wszystko jak przy Z3 wyżej, potem zadaj w kanale rozmowy pytanie `[D3]`
     o zgodę na scalenie w formacie z ADR 0011 maszynowni (ryzyko, diff w skrócie, sha commita, recenzja bezpieczeństwa, przy migracji wynik próby na sucho) i czekaj;
     brak odpowiedzi nie jest zgodą. Po jawnym „tak” właściciela zapisz w PR komentarz z dowodem zgody (format
     w ADR 0011: kto, kiedy, ID wiadomości, cytat, commit) i scal sama po zielonym CI. Nowy commit w PR po zgodzie = nowe pytanie.
