# CV Maker

Paste a job advert, pick **English** or **German**, and CV Maker writes a **tailored one-page CV and
cover letter** from your own profile, using AI that runs on your computer (Ollama) or in the cloud
(Claude, GPT, Gemini, Mistral, Groq, DeepSeek, OpenRouter or any OpenAI-compatible endpoint).
The exported PDFs use a clean two-column CV design and a matching cover letter, typeset with Typst.

* **The AI never invents facts.** It may only select, reorder, reword and translate what is in your
  profile. A fact check rejects skills and numbers that are not in your profile and asks the AI to fix
  them. Anything still doubtful is listed for you to check.
* **Strictly one page.** Both documents are measured after every change. If something is too long,
  the AI is asked to shorten it. If that is not enough, the least important bullets or sentences are
  removed, and every removal is listed. Export stays disabled until both documents fit.
* **You stay in control.** Every generated text can be edited, and the preview updates live.
* **Private by default.** Your contact details are never sent to the AI. With Ollama nothing leaves
  your computer at all.

## Download & run (AppImage)

```bash
chmod +x CV_Maker-1.0.0-x86_64.AppImage
./CV_Maker-1.0.0-x86_64.AppImage
```

If you see a FUSE error, install `libfuse2` (Ubuntu: `sudo apt install libfuse2`) or run the file with
`--appimage-extract-and-run`.

### First start

1. **AI**: choose *On this computer (Ollama)* or *Cloud service*, then click **Test connection**.
   * Local: install [Ollama](https://ollama.com/download), then run for example `ollama pull qwen3:8b`
     (about 6 GB of RAM) or `ollama pull qwen3:14b` (better, needs about 10 GB). Without a GPU, local
     generation can take several minutes.
   * Cloud: pick a provider, paste your API key (it is stored in your system keyring) and choose a model.
2. **Profile**: either **import your existing CV as a PDF** (the AI fills in the fields, and fields
   it was unsure about are marked ⚠) or **enter your data manually**.
3. Optionally add a **photo** and a **signature**.

### Everyday use

1. Paste the job advert, choose the language, and optionally fill in *Extra details* (salary, start date).
2. Click **Generate CV & cover letter** (Ctrl+Enter).
3. Review the texts in the *CV* and *Cover letter* tabs. The preview shows a badge such as `1 page ✓`.
4. Click **Export PDFs…**. The files are named `CV_<Company>_<lang>.pdf` and
   `Cover_Letter_<Company>_<lang>.pdf`. You can also save the editable Typst sources.

Your data is stored in `~/.local/share/cv-maker/` (profile, photo, signature) and
`~/.config/cv-maker/` (settings).

## Profile fields

The fields follow common professional CV structure (Europass, the German Lebenslauf, the US/UK résumé):
personal details (optional date of birth and nationality, which are shown on German CVs only), links,
summary, work experience (with prioritised bullet points and technologies), education, projects,
skills by category, languages (native or CEFR), certifications, publications, conferences and talks,
honours and awards, volunteering, interests, and cover letter defaults (signature, salary, notice
period, sample letters for tone).

Give each bullet a priority from 1 (key) to 3 (optional). The AI chooses the most relevant bullets for
each job, and the one-page fitter removes low-priority content first.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m cv_maker          # run the app
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
.venv/bin/python -m cv_maker --selftest /tmp/sample.pdf   # headless render check
```

Layout:

| Path | Purpose |
|---|---|
| `src/cv_maker/templates/` | `cv.typ`, `cover_letter.typ`: the design (data comes in as JSON) |
| `src/cv_maker/render.py` | profile + content → Typst data → PDF/PNG, page measurement |
| `src/cv_maker/fit.py` | one-page enforcement (measure, deterministic trimming) |
| `src/cv_maker/llm/` | provider clients, prompts, pipeline with fact checks |
| `src/cv_maker/importer.py` | PDF → text → profile (via the AI), merge |
| `src/cv_maker/ui/` | PySide6 GUI (wizard, main window, editors, preview) |

### Building the AppImage

```bash
./packaging/build_appimage.sh
```

The script installs the project, builds it with PyInstaller (onedir), assembles an `AppDir`, and packs
it with `appimagetool`, which it downloads into `packaging/.tools/`. Building on a recent distro gives
an AppImage that only runs on equally recent systems. For one that runs almost everywhere, build on
Ubuntu 22.04:

```bash
docker build -t cv-maker-build packaging
docker run --rm -v "$PWD":/src cv-maker-build
```

The GitHub workflow in `.github/workflows/release.yml` does the same on every `v*` tag and attaches the
AppImage to the release.
