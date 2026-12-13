# PyHub

Lekkie GUI dla macOS do zarządzania projektami Python, środowiskami wirtualnymi (`venv`) i testowaniem kodu - na klik, bez wpisywania wszystkiego w terminalu.

> **English:** PyHub is a lightweight tkinter GUI for macOS to manage Python projects, virtual environments, run/test code with a built-in console, and quickly try pasted snippets in a scratchpad. Zero external dependencies. Docs are in Polish.

## Funkcje

- **Projekty** - lista folderów, tworzenie nowego projektu (z `main.py` i `.venv` jednym klikiem).
- **Venv** - tworzenie i usuwanie `.venv` wybranym interpreterem, `pip install`, `pip list`, instalacja z `requirements.txt`, `pip freeze`.
- **Uruchamianie** pliku w venvie projektu ze **wbudowanym terminalem**: wyjście kolorowane (stdout / stderr / info), status, czas, kod wyjścia, wejście `stdin` (działa `input()`).
- **Przerwij skrypt** - zatrzymuje cały proces razem z potomnymi (SIGTERM, po 2 s SIGKILL).
- **Testy** - `pytest` (jeśli jest w venvie), w przeciwnym razie `unittest`.
- **Scratchpad** - wklej kod, kliknij ▶ (lub `⌘+Enter`) i od razu zobacz wynik; kolorowanie składni, auto-wcięcia.
- **Historia** - ostatnie 30 uruchomień z logiem, możliwość ponownego uruchomienia.
- **Narzędzia** - konfigurowalne przyciski (domyślnie Black i Ruff), działają w `.venv` projektu.
- **Edytor zewnętrzny** - przyciski *Przeglądaj* / *Edytuj* otwierają plik w Sublime Text, VS Code, PyCharm, BBEdit, CotEditor lub dowolnej aplikacji.
- **Terminal.app** z już aktywowanym venvem oraz **Python REPL** w venvie.
- **Aplikacja `PyHub.app`** do kliknięcia / Docka (bez kompilacji).
- **Kopiuj / wyczyść / zapisz log.**

## Wymagania

| Element | Wymaganie |
|---|---|
| System | macOS (testowane na Apple Silicon) |
| Python | 3.10+ **z modułem tkinter i Tk ≥ 8.6.10** |
| Zależności pip | brak (tylko biblioteka standardowa) |

> ⚠️ **Systemowy `python3` z Xcode Command Line Tools ma stare Tk 8.5.9** - okno PyHuba będzie wtedy puste. Użyj Pythona z Homebrew (z `python-tk`) albo z python.org. Szczegóły: [docs/ROZWIAZYWANIE-PROBLEMOW.md](docs/ROZWIAZYWANIE-PROBLEMOW.md).

## Szybki start

```bash
git clone https://github.com/TWOJ_LOGIN/pyhub.git
cd pyhub

# Python z działającym Tk (Homebrew):
brew install python@3.13 python-tk@3.13

# uruchomienie wprost:
/opt/homebrew/bin/python3.13 pyhub.py
```

Sprawdzone z: Python 3.13 + Tk 9.1 (Homebrew), macOS na Apple Silicon.

### Aplikacja do kliknięcia

```bash
bash make_app.sh                 # -> ~/Applications/PyHub.app
bash make_app.sh /Applications   # -> /Applications/PyHub.app
```

Potem przeciągnij `PyHub.app` do Docka. Launcher sam wybiera Pythona z najnowszym Tk. Po każdej aktualizacji `pyhub.py` uruchom `make_app.sh` ponownie.

## Dokumentacja

- [Instrukcja użytkowania](docs/UZYTKOWANIE.md) - każdy panel i przycisk, pliki konfiguracyjne.
- [Rozwiązywanie problemów](docs/ROZWIAZYWANIE-PROBLEMOW.md) - puste okno, brak `_tkinter`, zły Python w aplikacji.
- [Architektura](docs/ARCHITEKTURA.md) - jak to działa w środku (dla developerów).
- [Changelog](CHANGELOG.md)

## Struktura repozytorium

```
pyhub/
├── pyhub.py                      # cała aplikacja (jeden plik, tkinter)
├── make_app.sh                   # buduje PyHub.app
├── README.md
├── CHANGELOG.md
├── LICENSE
├── .gitignore
└── docs/
    ├── UZYTKOWANIE.md
    ├── ARCHITEKTURA.md
    └── ROZWIAZYWANIE-PROBLEMOW.md
```

## Dane użytkownika

PyHub zapisuje swoje pliki w `~/.pyhub/` (lista projektów, historia, log startu). Twoje projekty i venvy zostają tam, gdzie są - PyHub niczego nie przenosi.

## Pomysły na rozwój

- własna ikona aplikacji,
- wiele kart scratchpada,
- wsparcie dla `uv`,
- wybór pliku testowego i filtrów `pytest`,
- tryb jasny/ciemny konsoli.

## Licencja

MIT - zobacz [LICENSE](LICENSE).
