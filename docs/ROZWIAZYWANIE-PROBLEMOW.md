# Rozwiązywanie problemów

## Okno jest puste (widać tylko paski przewijania)

**Przyczyna:** Python używa starego Tk (8.5.x z systemowego `python3` z Command Line Tools). Na nowszych macOS okno się otwiera, ale nic się w nim nie rysuje. PyHub pokaże ostrzeżenie o starym Tk.

Sprawdź wersję:
```bash
python3 -c "import tkinter; print(tkinter.Tcl().eval('info patchlevel'))"
```
`8.5.x` lub `8.6.8` = za stare.

**Naprawa (Homebrew):**
```bash
brew install python@3.13 python-tk@3.13
/opt/homebrew/bin/python3.13 -c "import tkinter; print(tkinter.Tcl().eval('info patchlevel'))"
```
**Alternatywa:** instalator *macOS 64-bit universal2* z python.org (zawiera Tk 8.6).

## `ModuleNotFoundError: No module named '_tkinter'`

Python z Homebrew nie zawiera Tk. Doinstaluj paczkę **o tej samej wersji** co Python:
```bash
brew install python-tk@3.13      # dla python3.13
brew install python-tk@3.14      # dla python3.14
```

## `python3` w terminalu to nadal stary systemowy Python

Homebrew nie zawsze tworzy `/opt/homebrew/bin/python3`. Wywołuj Pythona pełną nazwą:
```bash
/opt/homebrew/bin/python3.13 pyhub.py
```
albo dodaj alias do `~/.zshrc`:
```bash
alias python3='/opt/homebrew/bin/python3.13'
```

## `PyHub.app` uruchamia złego Pythona

1. Zobacz log: `cat ~/.pyhub/launch.log` - wiersze `kandydat:` pokazują każdego znalezionego Pythona i jego Tk, a `wybrano:` - decyzję.
2. Jeśli widzisz tam `/usr/bin/python3`, a nie widzisz `python3.13`: masz starą wersję `make_app.sh`. Pobierz aktualną i uruchom ją ponownie (`bash make_app.sh`).
3. **Wymuś Pythona ręcznie** (zawsze działa):
   ```bash
   echo /opt/homebrew/bin/python3.13 > ~/.pyhub/python
   ```
   Usunięcie pliku (`rm ~/.pyhub/python`) przywraca automatyczny wybór.

## Aplikacja nie otwiera się po kliknięciu

- Zobacz `~/.pyhub/launch.log` i `~/.pyhub/error.log`.
- Uruchom launcher z terminala, żeby zobaczyć błędy na ekranie:
  ```bash
  ~/Applications/PyHub.app/Contents/MacOS/PyHub
  ```
- Jeśli macOS blokuje aplikację (pobrana z internetu): `xattr -cr ~/Applications/PyHub.app`.

## Przyciski „Terminal z venv” / „REPL” nic nie robią

macOS wymaga zgody na automatyzację Terminala: *Ustawienia systemowe → Prywatność i ochrona → Automatyzacja* → zezwól dla Pythona/PyHub na sterowanie **Terminal**.

## „Nie znaleziono edytora …”

Nazwa edytora musi odpowiadać nazwie aplikacji w `/Applications` (np. `Sublime Text`). Wybierz **Własny…** i wskaż `.app` ręcznie. Notepad++ nie istnieje na macOS.

## Narzędzie (Black/Ruff) mówi, że modułu nie ma

Narzędzia działają w `.venv` projektu. Utwórz venv (**Utwórz venv**) i zgódź się na instalację, gdy PyHub zapyta - albo `pip install black ruff` w polu pip.

## Skrypt „wisi” i nie reaguje na Przerwij

PyHub wysyła SIGTERM, a po 2 s SIGKILL do całej grupy procesów. Jeśli mimo to coś zostało, sprawdź `ps aux | grep python` i zakończ proces ręcznie.

## Reset

```bash
rm -rf ~/.pyhub          # ustawienia, historia, logi
rm -rf ~/Applications/PyHub.app
```
Twoje projekty i venvy nie są usuwane.
