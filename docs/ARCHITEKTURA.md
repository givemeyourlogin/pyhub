# Architektura

PyHub to **jeden plik** (`pyhub.py`) oparty wyłącznie na bibliotece standardowej: `tkinter` / `ttk`, `subprocess`, `threading`, `queue`.

## Główne elementy

| Element | Rola |
|---|---|
| `App(tk.Tk)` | całe okno i logika |
| `build_ui()` | budowa interfejsu (panel projektów, sekcje przycisków, notebook, konsola) |
| `run(cmd, cwd, label, code=None)` | jedyne miejsce uruchamiania procesów |
| `pump()` | pętla `after(50)` odbierająca dane z kolejki i rysująca je w konsoli |
| `highlight()` | kolorowanie składni scratchpada (regex `TOKEN_RE`) |
| `main()` | start, obsługa błędów callbacków, ostrzeżenie o starym Tk |

## Uruchamianie procesów

```
run()
 ├─ Popen(cmd, stdin/out/err = PIPE, start_new_session=True)
 ├─ wątek reader(stdout)  ─┐
 ├─ wątek reader(stderr)  ─┼─► queue.Queue ──► pump() (wątek GUI) ──► konsola
 └─ wątek waiter          ─┘      (tag, dane, run)
```

- Wątki **nigdy nie dotykają widgetów tkintera** - tylko wkładają dane do kolejki; rysuje wyłącznie `pump()` w głównym wątku.
- Czytanie przez `os.read(fd, 4096)` + `codecs.getincrementaldecoder("utf-8")`, dzięki czemu widać także tekst bez znaku nowej linii (np. prompt z `input()`).
- `start_new_session=True` tworzy nową grupę procesów; `stop()` wysyła `os.killpg(SIGTERM)`, a po 2 s `SIGKILL`.
- Środowisko: `PYTHONUNBUFFERED=1`, `PYTHONIOENCODING=utf-8`, `PYTHONPATH=<projekt>`, a gdy istnieje `.venv` - `VIRTUAL_ENV` i `PATH` z `.venv/bin`.
- Obiekt `run` (słownik) niesie `label`, `cmd`, `cwd`, `code`, zebrane `output` i `stamp`; trafia do historii po zakończeniu.

## Format plików

`projects.json`:
```json
{
  "projects": [{"path": "/Users/ja/projekt", "main": "main.py"}],
  "editor": "Sublime Text",
  "tools": [{"name": "Black (projekt)", "cmd": "{python} -m black ."}]
}
```
Stary format (sama lista projektów) jest migrowany przy wczytaniu.

`history.json` - lista (najnowsze pierwsze):
```json
{"stamp": "2026-12-13 20:22:25", "label": "Scratchpad", "cmd": ["…"], "cwd": "…",
 "rc": 0, "elapsed": 0.4, "output": "…", "code": "print(1)"}
```

## Kolorowanie składni

Jedno przejście regexem `TOKEN_RE` (komentarz | string, także `"""…"""` i prefiksy `f/r/b/u` | liczba | identyfikator). Pozycje znaków są zamieniane na indeksy `linia.kolumna` przez `bisect` po tablicy początków linii (unika kosztownego `"1.0+Nc"`). Przetwarzanie jest opóźnione o 150 ms (debounce) po ostatnim klawiszu.

## Integracja z macOS

- Edytory: `open -a "<Aplikacja>" plik`; przy błędzie fallback `open -t`.
- Terminal: `osascript` → `tell application "Terminal" to do script "cd … && source .venv/bin/activate"`.
- `PyHub.app` to minimalny bundle: `Info.plist` + skrypt `Contents/MacOS/PyHub` (wybór Pythona) + `Contents/Resources/pyhub.py`.

## Znane ograniczenia

- Jedno uruchomienie naraz.
- Historia przechowuje log w całości (przycięty do 30 000 znaków), bez rozróżnienia stdout/stderr.
- Scratchpad ma jedną kartę i kolorowanie tylko dla składni Pythona.
- Wymaga Tk ≥ 8.6.10 (starsze mogą nie rysować okna na nowszym macOS).
