# Sprawdzenie Dyktuj Deck 0.1.0

## Warunki i wyniki

Steam Deck OLED (Galileo, AMD Custom APU 0932), SteamOS 3.9.10, Decky Loader 4.0.0, whisper.cpp 1.9.6, CPU bez GPU. Każdy pomiar uruchamiał osobny proces, sprawdzał SHA-256, wczytywał model i zwracał segmenty z czasami. Pamięć to szczytowy RSS procesu rozpoznawania, bez gry i pozostałych usług. Pomiary wykonano bez kontrolowanego obciążenia grą. Nie mierzono FPS.

Próba obejmowała trzy pierwsze polskie wypowiedzi z zestawu testowego [Google FLEURS, Conneau i in. (2022)](https://arxiv.org/abs/2205.12446), [pliki przygotowane przez FluidInference](https://huggingface.co/datasets/FluidInference/fleurs-full) na licencji [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Pliki `pl_pl_0000.wav`, `pl_pl_0001.wav` i `pl_pl_0002.wav` połączono w jeden WAV mono 16 kHz, 26,4 sekundy. Tekst odniesienia zawierał 47 słów. Żadne nagrania z zestawu nie trafiają do paczki.

| Model | Czas 4 wątki | Szczyt RSS | Operacje na słowach | WER |
| --- | ---: | ---: | ---: | ---: |
| Large v3 Turbo | 27,79 s | 1815 MiB | 4 | 8,51% |
| Turbo Q5 | 30,45 s | 811 MiB | 4 | 8,51% |
| Large v3 | 52,30 s | 3910 MiB | 5 | 10,64% |

Liczenie ignoruje wielkość liter i interpunkcję, zachowuje polskie znaki. Zapis „19” zamiast „dziewiętnastu” odpowiada jednej z różnic w każdym wyniku. Tak mała próbka nie pozwala określić najlepszego modelu do wszystkich zastosowań. Zostawiono pełny Turbo jako domyślny. Q5 oszczędził w tej próbie około 1 GiB RAM. Q8 i Small pozostają dostępnymi opcjami bez pomiarów na tym egzemplarzu.

Dodatkowa próbka eSpeak NG po polsku (9,97 s) zajęła pełnemu Turbo 26,66 s na 4 wątkach i 1805 MiB. Pierwsze zdanie zawierało dwa przekłamania. Dwa pozostałe były poprawne. Na angielskiej próbce eSpeak NG (5,04 s) pełny Turbo w trybie oszczędnym rozpoznał oba zdania poprawnie w 38,02 s na 2 wątkach, zajmując 1802 MiB. To różne wypowiedzi, więc wyniki nie stanowią bezpośredniego porównania trybów.

## Powtarzanie testów

- `pnpm test` kompiluje panel, uruchamia testy Pythona i testy Node. Test panelu używa zbudowanego modułu ESM, React, jsdom oraz adaptera symulującego API Decky i Steam.
- `python3 scripts/benchmark.py test.wav --language pl --model large-v3-turbo --reference test.txt` uruchamia rzeczywisty model. Plik referencyjny jest opcjonalny. Użyj UTF-8 i samego tekstu. Opcja `--eco` włącza 2 wątki.
- `python3 scripts/check-deck.py test.wav` tworzy tymczasowe wirtualne wejście i wyjście PipeWire, odtwarza tam krótką próbkę (poniżej 18 s), sprawdza mostek Decky, rejestrację, kolejkę po grze, transkrypcję, odczyt, przypięcie, zmianę tytułu i usuwanie. Domyślnie wymaga Turbo Q5. Można wskazać inny model. Zmienna `DYKTUJ_TEST_ROOT` pozwala testować rozpakowaną paczkę. Przebieg nie aktywuje fizycznego mikrofonu.
- Opcja `--check-shot` wykonuje jeden rzeczywisty zrzut Gamescope, generuje miniaturę i kasuje obraz. Korzystaj z niej wyłącznie na ekranie, który możesz przechwycić.

## Ostatni test w Gaming Mode

1. Po instalacji wybierz wolne skróty. W grze sprawdź start i stop z panelu i tylnym przyciskiem, powiadomienia i stan REC. Sprawdź nagranie własnego głosu, również z zestawem słuchawkowym.
2. Zrób drugi zrzut w trakcie wypowiedzi. Sprawdź widoczność gry na obu obrazach i kolejność w notatce. Sprawdź powiększenie, odsłuch, wpisanie tytułu klawiaturą ekranową i powrót do gry.
3. Wypróbuj odroczenie przetwarzania do zamknięcia gry, nieudane pobranie modelu i wznowienie kolejki po ponownym uruchomieniu. Sprawdź wpływ trybu pracy na płynność, zwłaszcza w grach intensywnie wykorzystujących CPU.

Fizyczne skróty, nagrywanie z mikrofonu, nawigacja w prawdziwym panelu Steam, odsłuch przez głośniki i wydajność w grze wymagają tej próby po instalacji.
