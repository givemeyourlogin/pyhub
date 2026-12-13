# Changelog

## 1.0.0 - 2026-12-13

Pierwsze wydanie.

- Zarządzanie projektami i venvami (`.venv`), pip, requirements.
- Wbudowany terminal: stdout/stderr/info, stdin, status, czas, kod wyjścia, przerywanie procesów.
- Scratchpad z kolorowaniem składni i auto-wcięciami.
- Historia uruchomień z ponownym uruchamianiem.
- Konfigurowalne narzędzia (Black, Ruff i własne).
- Edycja w zewnętrznym edytorze (Sublime Text, VS Code, PyCharm, BBEdit, CotEditor, własny).
- Terminal.app i Python REPL z aktywnym venvem.
- `make_app.sh` - budowa `PyHub.app` z launcherem wybierającym Pythona z najnowszym Tk; ręczne wymuszenie przez `~/.pyhub/python`.
- Diagnostyka: `~/.pyhub/launch.log`, `~/.pyhub/error.log`, ostrzeżenie o starym Tk.
