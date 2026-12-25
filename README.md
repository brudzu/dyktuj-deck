# Dyktuj Deck

Polskie i angielskie notatki głosowe do gier na Steam Decku. Wtyczka **Dyktuj** nagrywa wskazany mikrofon, przypisuje notatkę do uruchomionej gry i wykonuje transkrypcję lokalnie przez whisper.cpp. Model można pobrać raz i później grać offline.

To osobny projekt obok [Dyktuj na Windows](https://github.com/brudzu/Dyktuj). Wersja 0.1.0 jest przeznaczona do testów w Gaming Mode.

## Instalacja na Steam Decku

1. Zainstaluj [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader), jeżeli jeszcze go nie masz. Otwórz przyciskiem **•••** panel Decky i wybierz koło zębate.
2. W ustawieniach Decky włącz **Developer Mode**. W sekcji **Developer** wybierz **Install Plugin from ZIP** lub **Browse** w wierszu instalacji z ZIP.
3. Wskaż `Dyktuj-Deck-0.1.0.zip` i potwierdź instalację. Użyj paczki instalacyjnej z katalogu `artifacts` lub odpowiedniego wydania. Automatyczny plik GitHuba „Source code” zawiera tylko źródła.
4. Wróć do **••• → Decky → Dyktuj → Ustawienia**. Wybierz model. Znacznik ✓ oznacza model już obecny na urządzeniu. W przeciwnym razie wybierz **Pobierz model**. W razie potrzeby wybierz wejście audio.
5. Ustaw **Start i stop** na wolny przycisk, np. **L4**. Skrót mikrofonu jest początkowo wyłączony, aby uniknąć przypadkowego nagrania. Po instalacji możesz wyłączyć tryb deweloperski Decky.

## Pierwsza notatka

- Uruchom grę i przytrzymaj L4 przez pół sekundy albo wybierz **Nagraj notatkę** w panelu. Komunikat REC pokazuje czas i poziom mikrofonu. Wtyczka pobiera tylko sygnał mikrofonowy. Mikrofon może słyszeć głośniki.
- W ustawieniach można wyłączyć przytrzymanie przycisku, zmienić przypisania L4/L5/R4/R5 lub wybrać **Wyłączony**. Wtyczka obserwuje klawisze, więc inne polecenia przypisane w Steam Input mogą również zadziałać.
- Po rozpoczęciu nagrania w grze wtyczka domyślnie próbuje zrobić zrzut samej gry. Naciśnij **R4** lub wybierz **Zapisz zrzut**, żeby dołączyć następny obraz. Zrzuty są wstawiane pomiędzy segmenty transkrypcji na podstawie czasu od startu audio. Dotknięcie miniatury ją powiększa. Maksymalnie 30 obrazów na notatkę. Przy braku Gamescope lub błędzie obrazu nagrywanie trwa dalej.
- Przykładowa wypowiedź brzmi „Tytuł, Brama w zamku. Treść, strażnik blokuje się przy lewych drzwiach”. W tytule pojawi się „Brama w zamku”. Jeśli polecenie nie zostanie rozpoznane, tytuł powstanie z początku pierwszego zdania. Transkrypcja zachowuje wypowiedź w całości. Po angielsku działają słowa „Title” i „Body”.
- Ponownie przytrzymaj L4 lub wybierz **Zatrzymaj**. Możesz nagrywać kolejne notatki podczas transkrypcji. Po zapisaniu tekstu pojawia się powiadomienie z tytułem. Wyświetlanie powiadomień zależy od Steam i Decky. Wskaźnik REC korzysta z odnawianych powiadomień, więc mogą wystąpić przerwy.
- Panel wyświetla notatki z bieżącej gry. Włącz **Wszystkie gry**, aby zobaczyć pełną listę. Poza grą dostępna jest cała biblioteka. Możesz zmienić tytuł, przypiąć wpis, odsłuchać nagranie, ponowić transkrypcję innym zainstalowanym modelem i usunąć notatkę wraz z jej załącznikami. Usuwanie wymaga potwierdzenia.

## Jakość i obciążenie

Domyślny język dyktowania to polski. W ustawieniach dostępne są również angielski oraz automatyczne wykrywanie. Słownik (do 320 znaków) stanowi podpowiedź dla Whispera, a nie regułę zamiany tekstu. Warto wpisać nazwy miejsc i postaci, a następnie wybrać **Zapisz słownik**.

| Model wielojęzyczny | Plik na dysku | Kiedy wypróbować |
| --- | ---: | --- |
| Large v3 Turbo | 1,62 GB | Model domyślny |
| Turbo Q8 | 874 MB | Mniejszy model Turbo |
| Turbo Q5 | 574 MB | Mniejsze zużycie pamięci |
| Small | 488 MB | Gdy większe modele zbyt mocno obciążają urządzenie |
| Large v3 | 3,10 GB | Porównanie jakości na konkretnym głosie |

Model wybiera się oddzielnie od trybu pracy. **Zwykły** korzysta z 4 wątków CPU o obniżonym priorytecie. **Oszczędny** używa 2 wątków i jeszcze niższego priorytetu. **Po zakończeniu gry** zachowuje kolejkę na dysku do momentu, w którym Steam przestanie zgłaszać uruchomioną grę. Możesz uruchomić ją wcześniej przyciskiem **Uruchom kolejkę**. Zmiana trybu dotyczy kolejnych zadań. Już rozpoczęta transkrypcja trwa do końca.

Jednocześnie działa jeden proces Whispera. Po każdej notatce zwalnia pamięć. Jeżeli zależy Ci na płynności gry, wybierz przetwarzanie po grze. Wyniki sprawdzenia na Steam Decku są w [raporcie z testu](TESTING.md).

## Prywatność i odzyskiwanie

Wtyczka działa bez uprawnień administratora. Nie uruchamia serwera HTTP. Pobiera wyłącznie ręcznie wybrane [modele](https://huggingface.co/ggerganov/whisper.cpp) z określonej wersji repozytorium i sprawdza ich długość oraz SHA-256. Nazwy notatek, słownik, obrazy, dźwięk i tekst pozostają na urządzeniu. Nie ma wysyłania do GitHuba ani synchronizacji z innym komputerem.

Dane są przechowywane lokalnie w katalogu wtyczki `DECKY_PLUGIN_RUNTIME_DIR`, zwykle `~/homebrew/data/Dyktuj-Deck`.

- `notes.sqlite` zawiera ustawienia, metadane, kolejkę i tekst.
- `notes/<ID>/` zawiera zrzuty PNG i nagranie WAV (mono, 16 kHz, 16 bitów). Ta sama biblioteka jest dostępna dla użytkowników tego konta SteamOS.
- `models/` zawiera pobrane modele. Zmiana tytułu nie zmienia nazw plików.
- Domyślnie nagrania są zachowywane. Wyłączenie tej opcji usuwa WAV po udanej transkrypcji, w tym ponownej. Bez WAV odsłuch i ponowne rozpoznawanie są niedostępne. Po błędzie audio pozostaje do odzyskania. Nieudana ponowna próba zachowuje poprzedni tekst.
- Jedno nagranie jest ograniczone do 30 minut. Przy utracie połączenia z interfejsem na około 25 sekund wtyczka zatrzymuje mikrofon. Przerwane zadania transkrypcji wracają do kolejki przy kolejnym uruchomieniu. Przerwane nagranie sprawdzisz w bibliotece.
- Wyłączenie lub usunięcie wtyczki z Decky może pozostawić lokalne pliki danych. Usuń wpisy z poziomu panelu, jeżeli chcesz skasować załączniki.

## Budowanie

Wymagany Linux x86-64, GCC/G++, CMake, Ninja, GNU binutils, curl, tar, Python 3.11+, Node 24 i pnpm 11. Wersja dla Steam Decka wymaga obsługi AVX2, FMA i F16C. Na SteamOS nie trzeba instalować kompilatora, jeśli korzystasz z przygotowanego ZIP.

```bash
pnpm install --frozen-lockfile --ignore-scripts
scripts/build-whisper.sh
pnpm test
pnpm run package
```

Skrypt kompiluje przypięte źródła whisper.cpp. Można wskazać katalog roboczy przez `BUILD_DIR` i liczbę procesów przez `JOBS`. Paczka i suma kontrolna trafiają do `artifacts/`. Na urządzeniu wtyczka używa systemowych `python3`, `pw-record`, `pactl`, `pw-play`, `gamescopectl`, `ffmpeg` i `nice`. [Informacje o komponentach](NOTICE.md).

## English quick start

In Decky settings, enable Developer Mode and install the built `Dyktuj-Deck-0.1.0.zip` via the Developer page. Open **Dyktuj → Ustawienia → Język panelu → English**. Select an installed model or download one. Set the speech language and choose an unused recording key. Hold the key for half a second to start and again to stop. R4 adds a screenshot during a game recording. Use **After the game** to defer processing. Notes are local and shared within the SteamOS user account. Audio is kept by default. Disabling retention removes audio after successful transcription, which disables playback and retry.
