# ai-assisted-coding-project-enrollment-manager

A simple enrollment manager project with a Streamlit UI.

## Streamlit setup

### macOS

```bash
cd ai-assisted-coding-project-enrollment-manager
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Windows

```powershell
cd ai-assisted-coding-project-enrollment-manager
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### VS Code

1. Press `Cmd + Shift + P` (macOS) or `Ctrl + Shift + P` (Windows).
2. Run `Python: Select Interpreter`.
3. Choose the interpreter inside `.venv`.

## Run the Streamlit app

```bash
streamlit run streamlit_app.py
```

Then open the local URL printed by Streamlit in your browser.

## Notes

- `requirements.txt` already includes `streamlit`.
- The app seeds the local SQLite database automatically.
- Use the sidebar button to export the enrollment snapshot to `student_enrollment_snapshot.json`.
