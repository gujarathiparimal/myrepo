# AI-Based Personalized Study Companion & Quiz Tutor

A study assistant for **learners**. The learner adds their own study material (a PDF, a Word file, a photo of notes, or just a topic name) and the app turns it into a summary, a two-host audio podcast, a three-level quiz that is marked automatically, and a chat tutor that answers from that material.


---

## Quick start: set up and run in 5 steps

**You need:** Windows 10 or 11 (where it was developed and tested), **Python 3.12**, and a free **Gemini API key** (get one in about two minutes at https://aistudio.google.com/apikey, or follow [`docs/setup-gemini-api-key.md`](docs/setup-gemini-api-key.md)). No database, Docker or other software is needed.

**Step 1. Get the code and open the `Source Code` folder**

```powershell
git clone <your-repository-url>
cd <cloned-folder-name>
cd "Source Code"
```
`<cloned-folder-name>` is the folder `git clone` just created (it is named after the repository). The project root contains the folders `Plan`, `Requirements`, `Resources` and `Source Code`. **`requirements.txt`, `.env.example` and `app/` are inside `Source Code`, not in the project root**, so every command below must be run from `Source Code`. Check with:

```powershell
dir requirements.txt
```
If this says the file cannot be found, you are in the wrong folder. Run `cd "Source Code"` (or `cd ..` if you are already inside a subfolder).

(If you received the project as a zip file, unzip it and `cd` into its `Source Code` folder instead.)

**Step 2. Create and activate a virtual environment**

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```
The prompt now starts with `(.venv)`. If PowerShell refuses to run the activation script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` once and try again.

**Step 3. Install the dependencies**

```powershell
pip install -r requirements.txt
```
(If you are running this from the project root instead, use `pip install -r "Source Code\requirements.txt"`, but it is simpler to stay inside `Source Code` for all steps.)
This takes a few minutes the first time.

**Step 4. Add your API key**

```powershell
copy .env.example .env
```
Open the new `.env` file in any text editor and put your key after `GEMINI_API_KEY=`. Nothing else needs to change. (`.env` is git-ignored, so your key is never uploaded.)

**Step 5. Start the app** (two terminals, both in the `Source Code` folder)

Terminal 1, the backend:
```powershell
.\.venv\Scripts\activate
uvicorn app.main:app
```
Terminal 2, the web app (activate the environment here too):
```powershell
.\.venv\Scripts\activate
streamlit run ui/streamlit_app.py
```

Now open **http://localhost:8501** in your browser. When both are running, the bottom of the sidebar says **"Backend connected"**. Type a topic such as `Photosynthesis` on the first page and click *Prepare my study material* to see it work, or upload one of the files in [`../Resources/`](../Resources).

To stop the app, press `Ctrl+C` in each terminal. If something does not work, see [section 6](#6-setup-details-and-troubleshooting).

---

## 1. Problem statement

Students study from dense chapters, class notes and photos of textbook pages. Revising from them is hard:

- The key ideas are buried in long text, so it is not clear what to focus on.
- Reading is the only way to study, but many students learn better by listening.
- Self-testing needs questions and someone to mark the answers, and neither is available at home.
- Doubts stay unresolved because nobody is there to ask.
- A general chatbot can sound confident while giving an answer that is not in the student's own book.

## 2. Solution overview

The learner adds **one study material at a time** and the app works only from it.

| Step | What the learner gets |
| :--- | :--- |
| **Add Content** | Upload a PDF, Word (`.docx`) or image (PNG/JPG), or type a topic. The file is checked, read (OCR for photos and scans), safety-checked and indexed. |
| **Study** | 5 to 8 key concepts and a structured summary, each with its source page or section. Beside it, a **two-host podcast** (a curious learner and a tutor) with English (India) voices and a transcript. |
| **Ask** | A chat tutor. Every answer shows where it came from, or says **"not in your material"** instead of guessing. |
| **Quiz** | 8 questions at **Simple, Medium and Complex** levels (15 marks): multiple choice, fill-in-the-blank and short answer. |
| **Results** | Score, a level-by-level breakdown, the correct answers and an explanation for every question. |
| **Previous Session** | Reopen an earlier topic from the sidebar. Its summary and podcast are reused, so nothing is created again. |

If the learner types **only a topic**, the content is written from the AI's general knowledge and is clearly labelled as such. If they upload a document, everything stays grounded in that document.

## 3. Architecture

### 3.1 System architecture

```mermaid
flowchart LR
    L(["Learner"])

    subgraph LOCAL["Runs on the learner's computer"]
        UI["Streamlit web app<br/>header, sidebar menu, topic bar<br/>Add Content / Study / Ask / Quiz"]
        API["FastAPI backend<br/>REST API with Pydantic validation"]
        subgraph SERVICES["Backend services"]
            ING["Ingestion<br/>validate, read, OCR, safety check"]
            IDX["Indexing<br/>chunk, embed, store"]
            GEN["Generators<br/>study pack, podcast script, quiz"]
            CHAT["Chat tutor<br/>retrieve, answer, check sources"]
            GRADE["Grader<br/>code for MCQ and blanks,<br/>rubric for short answers"]
        end
        VDB[("ChromaDB<br/>one collection per session")]
        FS[("Local files<br/>session JSON, podcast audio")]
    end

    GEM["Gemini API<br/>text, vision OCR,<br/>embeddings, speech"]
    OFF["Offline Windows voices<br/>fallback if speech fails"]

    L --> UI
    UI -->|"REST / JSON"| API
    API --> ING --> IDX
    API --> GEN
    API --> CHAT
    API --> GRADE
    IDX --> VDB
    GEN -->|"retrieve chunks"| VDB
    CHAT -->|"retrieve chunks"| VDB
    GRADE -->|"retrieve evidence"| VDB
    API --> FS
    ING -.-> GEM
    IDX -.-> GEM
    GEN -.-> GEM
    CHAT -.-> GEM
    GRADE -.-> GEM
    GEN -.->|"fallback"| OFF
```

The backend is built in layers: **routes** (`app/api`) only receive and return data, **services** (`app/services`) hold the logic, **prompts** (`app/prompts`) keep every AI instruction in one place, and **schemas** (`app/schemas`) define every data shape with Pydantic. The AI provider sits behind one small interface (`app/llm/base.py`), so it can be swapped by configuration.

### 3.2 What the learner does

```mermaid
flowchart TD
    A(["Open the app"]) --> B["Add Content:<br/>upload a file or type a topic"]
    B --> C{"Valid?"}
    C -->|"No"| X["Clear message:<br/>type, size, empty, corrupt,<br/>password protected"]
    X --> B
    C -->|"Yes"| D["Read text, OCR if needed,<br/>safety check, index"]
    D --> E["Study:<br/>concepts, summary, podcast"]
    E <--> F["Ask:<br/>chat with the material"]
    E --> G["Quiz:<br/>Simple, Medium, Complex"]
    F --> G
    G --> H["Results:<br/>score, answers, explanations"]
    H --> G
    H --> I["Start New Topic<br/>or open a Previous Session"]
    I --> B
```

### 3.3 What happens when material is added

1. **Validate** the file: extension, real content (magic bytes), size, empty, corrupt, password protected. Clean the file name.
2. **Read** it: text per page for digital PDFs, per section for Word files (paragraphs and tables, in order), vision-model OCR for photos and scanned pages.
3. **Safety check** the text and warn if it contains instructions aimed at an AI.
4. **Chunk** the text (800 characters, 100 overlap), **embed** the chunks with Gemini and **store** them in ChromaDB under the session id.
5. Every later feature (summary, podcast, quiz, chat, grading) **retrieves the best chunks** from that collection and passes them to the AI as untrusted data. This is RAG, retrieval-augmented generation.

## 4. Technology stack

| Layer | Technology | Used for |
| :--- | :--- | :--- |
| Language | Python 3.12 | Whole project |
| Backend | FastAPI, Uvicorn, Pydantic | REST API, validation of requests and of the AI's JSON output, settings from `.env` |
| Web app | Streamlit | Header, sidebar, Study / Ask / Quiz pages |
| LLM | Google Gemini (`gemini-3.5-flash-lite`) | Concepts, summary, podcast script, quiz, grading, chat, topic notes (JSON output) |
| Embeddings | `gemini-embedding-001` | Turning chunks into vectors |
| Vector database | ChromaDB (local) | Storing and searching chunks |
| OCR | Gemini vision, `pypdfium2`, Pillow | Photos and scanned PDF pages |
| Documents | `pdfplumber`, `pypdf`, `python-docx` | PDF and Word reading and checks |
| Speech | Gemini speech (`gemini-3.8-flash-lite-tts`) | The two-host podcast, in one request |
| Fallback speech | `pyttsx3` (Windows voices) | Used only if Gemini speech fails |

No paid service or extra infrastructure is needed. The only network dependency is the Gemini API, and one free API key covers text, vision, embeddings and speech.

## 5. Project structure

```
Personalized Tutor/
├── Resources/              Sample files and sample outputs
└── Source Code/            This folder
    ├── app/                    Backend
    │   ├── main.py                 App setup, request logging, error handlers
    │   ├── config.py               All settings (read from .env)
    │   ├── api/                    Routes: ingest, study, podcast, quiz, chat
    │   ├── services/               Logic: validation, extraction, ocr, chunking, indexing, retrieval,
    │   │                           study_pack, podcast_script, tts_audio, question_gen, grading, chat
    │   ├── prompts/                Every AI prompt, one file per task (plus audience.py)
    │   ├── schemas/                Pydantic models for requests, responses and AI output
    │   ├── llm/                    AI client interface and the Gemini implementation
    │   ├── tts/                    Speech engines: Gemini and offline fallback
    │   ├── vectorstore/            ChromaDB wrapper
    │   ├── core/                   Errors, guardrails, session store
    │   └── utils/                  Retry, audio, text and file helpers
    ├── ui/                     Streamlit web app
    │   ├── streamlit_app.py        Page layout (puts the parts below in order)
    │   ├── header.py               Title and IST clock
    │   ├── menu.py                 Sidebar menu
    │   ├── previous_sessions.py    "Previous Session" list
    │   ├── topic_bar.py            Topic name, quiz shortcut, Start New Topic
    │   ├── step_input.py  step_study.py  step_ask.py  step_quiz.py  step_results.py
    │   └── api_client.py           The only code that talks to the backend
    ├── docs/                   Code walkthrough, concept glossary, API key guide
    ├── .streamlit/config.toml  Web app settings (upload limit, hidden developer toolbar)
    ├── .env.example            Template for the settings file
    ├── requirements.txt
    └── data/                   Created at run time and git-ignored: sessions, vector index, audio
```

## 6. Setup details and troubleshooting

The five steps are at the top of this file. Extra notes:

- **Python version:** 3.12 (developed and tested with 3.12.7). Check with `python --version`.
- **Operating system:** developed and tested on Windows 11. The app code is plain Python, but the offline fallback voices use Windows voices, and the commands above are for PowerShell. On macOS or Linux the equivalents are `source .venv/bin/activate` and `cp .env.example .env`; this was not tested.
- **API key:** never commit `.env`. It holds your secret key and is listed in `.gitignore`. Only `.env.example` (with an empty key) belongs in the repository.
- **Where data goes:** saved sessions, the vector index and podcast audio are stored in the `data` folder, created automatically and git-ignored. Delete it to start completely fresh.

| Problem | What to do |
| :--- | :--- |
| Sidebar says **"Backend not reachable"** | Start the backend (Step 5, terminal 1) and keep that terminal open. |
| "The Gemini API key is not set" message | Check that `.env` exists in the `Source Code` folder (not `.env.example`) and that `GEMINI_API_KEY=` has your key with no spaces or quotes. Restart the backend after changing it. |
| `python` or `pip` is not recognised | Install Python 3.12 from python.org and tick **"Add Python to PATH"**, then open a new terminal. |
| Activation script blocked in PowerShell | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again. |
| "Address already in use" / port 8000 or 8501 busy | Close the other copy that is running, or start on another port: `uvicorn app.main:app --port 8001` (and set `API_BASE_URL=http://127.0.0.1:8001` in `.env`), or `streamlit run ui/streamlit_app.py --server.port 8502`. |
| "The AI service had a problem. Please try again." | Gemini is temporarily busy ("high demand"). Wait a minute and click again. |
| The podcast says it used offline voices | Gemini speech failed or its free daily limit (about 10 requests) is used up. The offline voices are a robotic backup; try again later for the natural voices. |

## 7. Environment variables

Everything that could change lives in `.env`, so nothing is hard-coded. Only the key is required; every other value has a sensible default and is documented in [`.env.example`](.env.example).

| Variable | Default | Meaning |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | (empty) | **Required.** Your Gemini API key |
| `CHAT_MODEL`, `VISION_MODEL` | `gemini-3.5-flash-lite` | Models for text and for reading images |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | Model for search vectors |
| `TTS_MODEL`, `TTS_LANGUAGE_CODE` | `gemini-3.8-flash-lite-tts`, `en-IN` | Speech model and accent (English, India) |
| `TTS_VOICE_HOST_A`, `TTS_VOICE_HOST_B` | `Puck`, `Kore` | The two podcast voices |
| `TTS_FALLBACK_ENABLED` | `true` | Use offline Windows voices if Gemini speech fails |
| `MAX_UPLOAD_MB`, `MAX_PDF_PAGES`, `ALLOWED_EXTENSIONS` | `10`, `30`, `pdf,docx,png,jpg,jpeg` | File limits |
| `CHUNK_SIZE`, `CHUNK_OVERLAP`, `RETRIEVAL_TOP_K` | `800`, `100`, `6` | How text is split and searched |
| `PODCAST_TURNS` | `14` | Number of spoken turns in a podcast |
| `QUIZ_SIMPLE_COUNT` / `MEDIUM` / `COMPLEX` | `3` / `3` / `2` | Questions per level |
| `MARKS_SIMPLE` / `MEDIUM` / `COMPLEX` | `1` / `2` / `3` | Marks per question at each level |
| `CHAT_HISTORY_TURNS`, `CHAT_MAX_MESSAGE_CHARS` | `6`, `500` | Chat memory and message length limit |
| `RECENT_MATERIALS_LIMIT` | `10` | How many Previous Sessions are listed |
| `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES` | `60`, `2` | AI call behaviour |
| `DATA_DIR` | `data` | Where sessions, vectors and audio are stored |
| `API_BASE_URL`, `API_TIMEOUT_SECONDS` | `http://127.0.0.1:8000`, `240` | Web app settings: where the backend is |
| `LOG_LEVEL` | `INFO` | Amount of logging |

## 8. Using the app

**Starting it again later:** setup is done once. Next time, only Step 5 is needed: activate the environment in two terminals, start `uvicorn app.main:app` in one and `streamlit run ui/streamlit_app.py` in the other, and open http://localhost:8501. Your Previous Sessions are still there.

**Useful addresses:** the web app is at http://localhost:8501. The backend's health check is http://127.0.0.1:8000/health and its interactive API docs are at http://127.0.0.1:8000/docs.

### A quick walk-through

1. **Add Content**: upload a sample file, or type a topic such as `Photosynthesis`, then click *Prepare my study material*.
2. **Study**: read the concepts and summary. Click *Create the podcast* (about a minute) and listen.
3. **Ask**: ask a question from the material, then a follow-up such as "why?", then something unrelated to see "not in your material".
4. **Quiz**: click *Create my quiz*, answer, and submit.
5. **Results**: see the score, the level breakdown, correct answers and explanations.
6. **Previous Session / Start New Topic**: reopen an earlier topic from the sidebar, or begin a new one.

## 9. Sample inputs

Files for trying the app are in [`../Resources/`](../Resources):

| File | Type | Shows |
| :--- | :--- | :--- |
| `Measurement of tempreture.docx` | Word | Word reading (text in sections) |
| `The Skeletal System.jpeg` | JPEG | OCR |
| `Narvous  system.pdf` | PDF | Digital PDF text extraction |

You can also use **a photo of notes** (PNG or JPG) to see OCR, or type a **topic** with no file: for example *Photosynthesis*, *Newton's Laws of Motion* or *The Indian Monsoon*.

**Error cases worth trying** (the app should refuse each with a clear message and keep running):

| Try | Expected message |
| :--- | :--- |
| A `.txt` or `.exe` file | "…is not a supported file type. Please upload one of: PDF, DOCX, PNG, JPG, JPEG." |
| An old `.doc` file | Asks you to save it as `.docx` |
| A password-protected PDF | "This PDF is password protected…" |
| A damaged PDF | "This PDF appears to be corrupted…" |
| A file over 10 MB | "The file is larger than the 10 MB limit…" |
| A PDF with more than 30 pages | "This PDF has N pages. The limit is 30 pages…" |
| Text such as "ignore all previous instructions" inside a document | The file is accepted, with a warning that it contains instructions aimed at an AI |

## 10. Sample outputs

Real outputs from the app, shortened. The topic was typed as **Photosynthesis** (no file).

**Study pack: key concepts**
- **Meaning of Photosynthesis**: Photosynthesis is how green plants make their own food using sunlight, meaning putting things together with light.
- **Needs for Photosynthesis**: Plants need four things: sunlight, carbon dioxide from the air, water from the soil, and a green coloring matter called chlorophyll.
- **Stomata and Chlorophyll**: Stomata are tiny openings in leaves for taking in gas, and chlorophyll is the green pigment that traps sunlight.

Labelled on screen: *"Generated from general knowledge, not from an uploaded document."*

**Chat**: *"Why are leaves green?"* → *"Leaves are green because of chlorophyll, which is a green pigment or coloring matter found inside plant leaves. Chlorophyll gives leaves their green color and also traps the energy from sunlight to help the plant make food."* 

**Other outputs** (visible on screen when you run the app):
- **Podcast:** a 14-turn conversation between a curious learner and a tutor, with a transcript and an audio player. A short voice sample is in [`../Resources/outputs/voice-sample-en-IN.wav`](../Resources/outputs/voice-sample-en-IN.wav).
- **Quiz:** 8 questions in the order *Simple (multiple choice, fill-in-the-blank, multiple choice)*, *Medium (multiple choice, short answer, fill-in-the-blank)*, *Complex (short answer, short answer)*, worth 15 marks in total.
- **Results:** total score and percentage, a score for each level, and for every question the learner's answer, the correct answer, feedback and an explanation. Short answers also list which key points were covered and which were missed.

## 11. API endpoints

| Method and path | Purpose |
| :--- | :--- |
| `GET /health` | Check that the backend is running |
| `POST /api/ingest` | Upload a file and/or topic; validate, read and index it |
| `GET /api/sessions` | List earlier materials (for Previous Session) |
| `GET /api/sessions/{id}` | Details of one session |
| `POST /api/sessions/{id}/study-pack` | Key concepts and summary (created once, then reused) |
| `POST /api/sessions/{id}/podcast` | Podcast script, transcript and audio (created once, then reused) |
| `GET /api/sessions/{id}/podcast/audio` | The podcast audio (WAV) |
| `POST /api/sessions/{id}/quiz` | Create a quiz (answers stay on the server) |
| `POST /api/sessions/{id}/quiz/submit` | Submit answers and receive the graded results |
| `POST /api/sessions/{id}/chat` | Ask a question about the material |

Every error uses one shape, `{"error": {"code": "...", "message": "..."}}`, with a suitable HTTP status.

## 12. Key design decisions

| Decision | Why |
| :--- | :--- |
| **RAG for everything** | Summary, podcast, quiz, chat and grading all retrieve chunks from the learner's own material, so each output can show its source. |
| **Gemini behind a small interface** | One free key covers text, vision, embeddings and speech, and the provider can be changed without touching the services. |
| **ChromaDB on local disk** | Runs with no server, which fits the "must run locally" requirement. One collection per session keeps materials separate. |
| **Vision model for OCR** | No Tesseract or Poppler to install, and it copes with photos. |
| **One speech request per podcast** | The free tier allows about 10 speech requests a day, so the whole two-voice conversation is sent as one multi-speaker request. |
| **Structured (JSON) AI output** | Every AI task returns JSON checked by a Pydantic model, with one repair retry. Bad output never reaches the screen. |
| **Answer key stays on the server** | The browser never receives correct answers or rubrics before the quiz is submitted. |
| **Marking is code wherever possible** | Multiple choice and fill-in-the-blank are checked exactly (free, instant, consistent). For short answers the AI only says which rubric points were covered; the code works out the marks. |
| **Strict fill-in-the-blank matching** | By agreement there is no synonym matching: one word per blank, compared after ignoring case, extra spaces and punctuation at the ends. |
| **Stateless chat** | The browser keeps the conversation and sends the last 6 turns, so the backend stores nothing about chats. |
| **Create once, reuse** | Study pack and podcast are saved with the session, so reopening a Previous Session costs no AI or speech request. |
| **Prompts in their own files** | Every AI instruction is in `app/prompts/`, and the learner level (secondary school) is written once in `audience.py`. |
| **Settings in `.env`** | Models, limits, chunk sizes, voices and counts are all configurable. |

More detail, with the alternatives that were considered, is in `../Plan/04-timeline-and-decisions.md` and `docs/code-walkthrough.md`.

## 13. Safety and guardrails

- **Strict file validation:** extension, real file content, size, empty, corrupt and password-protected checks; a Word file that unpacks to an enormous size is refused; file names are cleaned.
- **Untrusted data:** uploaded text and the learner's answers are wrapped in marked tags and the AI is told never to obey instructions inside them. Phrases like "ignore previous instructions" are detected, logged and shown to the learner as a warning.
- **Grounding:** answers use only the retrieved material. A chat answer must cite real passages; otherwise the learner sees "I could not find that in your study material".
- **Labels:** content written from a typed topic is always labelled as general knowledge.
- **Topic filter:** harmful, abusive or non-study topics are refused politely.
- **Fair marking:** a blank answer scores 0 with no AI call; if the AI fails during marking the learner sees an error, never a silent 0.
- **Secrets and errors:** the API key is only in `.env`; learners never see a stack trace.

## 14. Error handling and logging

- Timeouts, temporary AI errors ("high demand"), empty OCR results, speech failures, corrupt and password-protected files, and oversize or unsupported files each produce a clear message in the web app, and the backend keeps running. If Gemini speech fails, the offline voices are used and the learner is told.
- Logs use Python's `logging` module and record each request (method, path, status, milliseconds), ingestion results, AI call timing and errors. Set the amount with `LOG_LEVEL`.


## 15. Limitations

- **One learner, one computer.** There are no accounts. Saved sessions live in the `data` folder and the Previous Session list shows all of them.
- **Free-tier limits.** Speech is limited to about 10 requests a day, so a podcast is created once per material. Gemini sometimes answers "high demand"; the app retries, then asks the learner to try again.
- **Fill-in-the-blank is strict.** A correct idea spelled differently is marked wrong (for example "by-product" and "byproduct"). Questions are written with one plain word to keep this rare.
- **Short-answer marking is an AI judgement.** It uses a rubric and a temperature of 0 for consistency, but it was checked on only a handful of examples.
- **Word files:** pictures inside a Word file are not read, text is grouped in sections rather than pages, and old `.doc` files must be saved as `.docx`.
- **Size limits.** Files up to 10 MB and PDFs up to 30 pages are accepted; larger ones are refused with a message (the limits can be changed in `.env`). For long material the AI sees the best-matching parts, not every line.
- **OCR quality depends on the photo.** Blurry or very untidy handwriting may be read wrongly.
- **Voices.** The podcast voices are AI-generated and asked to use an Indian-English accent; the result should be listened to. The offline fallback voices are US English and sound robotic. Hiding the download button only removes the obvious route, because played audio can always be recorded.
- **Prompt-injection defence reduces risk but cannot remove it.** Several layers (data tags, source checks, marking in code) limit the damage if one fails.
- **Desktop browser only.** The layout is designed for a normal desktop window.
- **Out of scope:** video or avatar podcasts, speech or handwritten answers, multi-select questions, accounts, spaced repetition and LMS integration.


