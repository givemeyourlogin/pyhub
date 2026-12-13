# Instrukcja użytkowania

## Układ okna

```
┌ Projekty ┬──────────────────────────────────────────────┐
│ lista    │ ścieżka projektu / status venv               │
│ folderów │ [Kod]  Przeglądaj · Edytuj · Nowy plik · Edytor
│          │ [Uruchamianie]  Uruchom · Przerwij · Testy · Terminal · REPL
│ + Nowy   │ [Venv]  interpreter · Utwórz · Usuń · pip …  │
│ + Dodaj  │ [Narzędzia]  Black · Ruff · ⚙                │
│ Usuń     │ ┌ zakładki: Pliki | Scratchpad | Historia ┐  │
│          │ └─────────────────────────────────────────┘  │
│          │ ┌ konsola: status · Kopiuj/Wyczyść/Zapisz ┐  │
│          │ └ wejście (stdin) ────────────────────────┘  │
└──────────┴──────────────────────────────────────────────┘
```

## Projekty (lewa kolumna)

| Przycisk | Działanie |
|---|---|
| **＋ Nowy projekt** | wybierasz folder nadrzędny i nazwę; PyHub tworzy folder z `main.py` i od razu `.venv` |
| **📂 Dodaj istniejący folder** | dodaje folder do listy (nic w nim nie zmienia) |
| **Usuń z listy** | usuwa wpis z listy - **nie kasuje plików** |

## Kod

| Przycisk | Działanie |
|---|---|
| **📂 Przeglądaj…** | wybiera plik `.py`, który będzie uruchamiany (może być spoza projektu) |
| **✏️ Edytuj** | otwiera wybrany plik w edytorze |
| **＋ Nowy plik** | tworzy plik `.py` w projekcie i otwiera go w edytorze |
| **Edytor** (lista) | Sublime Text, VS Code, PyCharm, BBEdit, CotEditor, TextEdit lub **Własny…** (dowolna `.app`) |

Wybór edytora jest zapamiętywany. Gdy edytora nie ma na dysku, PyHub otworzy plik w domyślnym edytorze tekstu i pokaże ostrzeżenie. Notepad++ nie istnieje na macOS.

## Uruchamianie

| Przycisk | Działanie |
|---|---|
| **▶ Uruchom plik** | uruchamia wybrany skrypt interpreterem z `.venv` projektu (lub interpreterem z listy, gdy venv nie istnieje) |
| **■ Przerwij skrypt** | SIGTERM do całej grupy procesów; po 2 s wymuszone SIGKILL |
| **✔ Testy** | `python -m pytest -q` jeśli pytest jest w venvie, inaczej `python -m unittest discover -v` |
| **Terminal z venv** | otwiera Terminal.app w folderze projektu z `source .venv/bin/activate` |
| **Python REPL z venv** | jw. i od razu uruchamia `python` |
| **Finder** | otwiera folder projektu |

> Przy pierwszym użyciu Terminal.app macOS może zapytać o zgodę na sterowanie (*„PyHub” chce kontrolować „Terminal”*). Zezwól - bez tego przyciski terminala nie zadziałają (Ustawienia systemowe → Prywatność i ochrona → Automatyzacja).

## Środowisko wirtualne

- **Interpreter** (lista) - używany do tworzenia nowych venvów i do uruchamiania, gdy projekt nie ma `.venv`.
- **Utwórz venv / Usuń venv** - zarządza folderem `.venv` w projekcie.
- **pip list** - lista zainstalowanych pakietów.
- **Instaluj requirements.txt** - `pip install -r requirements.txt`.
- **pip freeze → requirements** - zapisuje `requirements.txt`.
- **pole + pip install** - np. `requests rich` (kilka pakietów po spacji; Enter też działa).

## Narzędzia (Black, Ruff, własne)

Panel *Narzędzia* ma konfigurowalne przyciski. W oknie **⚙ Edytuj narzędzia…** dodajesz nazwę i polecenie. Dostępne zmienne:

| Zmienna | Znaczenie |
|---|---|
| `{python}` | interpreter z `.venv` projektu |
| `{file}` | wybrany plik projektu |
| `{project}` | folder projektu |

Przykłady:

```
{python} -m black .
{python} -m ruff check --fix .
{python} -m mypy {file}
{python} -m pytest -x -q
```

Jeśli polecenie ma postać `{python} -m moduł`, a modułu nie ma w venvie, PyHub zapyta, czy go zainstalować (po instalacji kliknij przycisk ponownie). Narzędzia wymagają istniejącego `.venv`.

## Zakładki

### Pliki projektu
Lista plików `.py` projektu (pomija `.venv`, `__pycache__`, foldery ukryte). Kliknięcie wybiera plik do uruchamiania, dwuklik otwiera go w edytorze.

### Scratchpad (wklej kod)
- Wklej lub wpisz kod i kliknij **▶ Uruchom kod z pola** albo naciśnij **⌘+Enter**.
- Kod leci przez venv zaznaczonego projektu; bez projektu - przez interpreter z listy.
- Kolorowanie składni, Tab = 4 spacje, Enter zachowuje wcięcie (po `:` dodaje kolejne).
- **📋 Wklej ze schowka** zastępuje zawartość pola, **💾 Zapisz jako plik…** zapisuje kod do pliku.
- Scratchpad uruchamia się z folderem projektu jako katalogiem roboczym i `PYTHONPATH`, więc importy z projektu działają.

### Historia
Ostatnie 30 uruchomień (czas, status ✔ / ✖ / ■, czas trwania, projekt).
- **Pokaż log** (lub dwuklik) - wczytuje zapisany log do konsoli.
- **↻ Uruchom ponownie** - to samo polecenie; dla scratchpada przywraca dokładnie ten kod.
- **Wyczyść historię**.

## Konsola

- Kolory: szary - stdout, czerwony - stderr, niebieski - informacje PyHuba.
- Pasek statusu: `● Działa… 5 s`, `✔ Zakończono pomyślnie (kod 0)`, `✖ Błąd (kod 1)`, `■ Przerwano`.
- **Wejście (stdin)** - wpisz tekst i Enter, aby odpowiedzieć na `input()` w działającym skrypcie.
- **📋 Kopiuj log** / **Wyczyść log** / **Zapisz log…**.

## Pliki konfiguracyjne (`~/.pyhub/`)

| Plik | Zawartość |
|---|---|
| `projects.json` | lista projektów, wybrany edytor, definicje narzędzi |
| `history.json` | historia uruchomień (do 30 wpisów, log przycięty do 30 000 znaków) |
| `scratch.py` | ostatnio uruchomiony kod ze scratchpada |
| `launch.log` | log startu `PyHub.app` (jaki Python i Tk zostały wybrane) |
| `error.log` | błędy zgłoszone przez callbacki interfejsu |
| `python` | *(opcjonalny)* ścieżka Pythona wymuszonego dla `PyHub.app` |

Reset ustawień: zamknij PyHub i usuń `~/.pyhub/`.
