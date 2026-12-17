# GenAI Concepts Glossary (plain-language, for explaining the project)

| Term | Simple meaning | Where it appears in this project |
| :--- | :--- | :--- |
| **LLM** (Large Language Model) | A model that generates text from a prompt (here: Gemini). | Summaries, podcast script, questions, grading |
| **Prompt** | The instructions + data we send to the LLM. | `app/prompts/` |
| **System instruction** | Rules that define the model's role ("you are a careful study-material writer"). | Every prompt |
| **Temperature** | Randomness of the answer: low = consistent, high = creative. We use low values for grading. | `generate_text(..., temperature=...)` |
| **Token** | A piece of text (~4 characters). LLM limits and cost are counted in tokens. | Logged for every LLM call |
| **Embedding** | A list of numbers that captures the *meaning* of a text. Similar meanings -> similar numbers. | Indexing (US-06) |
| **Chunk** | A small overlapping piece of the document (e.g. ~800 characters). We embed chunks, not whole files. | Indexing (US-06) |
| **Vector database (VDB)** | A database that stores embeddings and finds the chunks closest in meaning to a query. We use Chroma. | Indexing/retrieval (US-06) |
| **RAG** (Retrieval-Augmented Generation) | Before asking the LLM, *retrieve* the relevant chunks from the VDB and put them in the prompt, so the answer is grounded in the document. | Summary, podcast, quiz, grading |
| **Grounding** | The answer is based on the learner's document, not on the model's memory. | `Grounding.DOCUMENT` vs `TOPIC_GENERATED` |
| **Hallucination** | The model confidently states something false. We reduce it with RAG, "say if it's not in the source" rules and source references. | Prompts + guardrails |
| **Structured output** | Asking the LLM for JSON that matches a schema, then validating it with Pydantic. | Concepts, quiz, grading (US-07, 10, 13) |
| **OCR** | Reading text from an image. We use the vision ability of Gemini. | US-05 |
| **Vision LLM** | An LLM that can look at images. | US-05 |
| **TTS** (Text-to-Speech) | Turning text into spoken audio. | Podcast (US-09) |
| **Prompt injection** | Text inside a document/answer that tries to give the LLM new instructions ("ignore previous instructions..."). We treat all such text as *data*. | US-15, `<topic>` tags |
| **Guardrails** | Checks and rules that keep the app safe, on-topic and honest. | `app/core/guardrails.py`, validation |
| **Rubric** | A list of key points an answer should contain, used to give partial credit consistently. | Grading (US-13) |
| **Rate limit** | A cap on how many API calls per minute/day. The free tier has them; we handle them with retries. | `app/utils/retry.py` |
| **Pydantic** | A library that defines data shapes and validates them. | `app/schemas/`, settings |
| **FastAPI** | The web framework that exposes our Python functions as HTTP endpoints. | `app/main.py` |
| **Cosine similarity** | A way to compare two embeddings by the angle between them. Closer angle = closer meaning. Chroma uses it to rank chunks. | `chroma_store.py` |
| **Top-k retrieval** | Return only the k best-matching chunks for a question (we use k = 6). | `RETRIEVAL_TOP_K` |
| **Citation check** | After the LLM answers, our code verifies that the chunk ids it cites really exist; concepts without a real source are dropped. | `study_pack.py` |
| **Repair retry** | If the LLM's JSON is invalid, ask it once to fix it, then give up with a friendly error. | `LLMClient.generate_json` |
| **Finish reason** | Why the model stopped: normal end (STOP), blocked as a possible copy (RECITATION), safety block (SAFETY)... Logged to explain empty answers. | `gemini_client.py` |
| **Fail closed** | When a safety check itself errors, reject the request rather than let it through. | `moderation.py` |
| **RAG chat** | A chat where each question first retrieves relevant chunks from the vector database and the LLM answers only from them, with sources. | `app/services/chat.py` |
| **Conversation history** | The earlier messages sent with a new question so follow-ups ("why?") can be understood. Not a source of facts. | `ChatRequest.history` |
| **Grounded answer / citation** | An answer that points to the exact chunks (pages or sections) it came from; we verify the pointers are real. | `build_response` |
| **Fill-in-the-blank** | A sentence with one missing word that the learner types; graded by exact text match after normalising. | `app/utils/text.py` |
| **Normalisation** | Making two texts comparable before comparing them (case, spaces, punctuation at the ends). | `normalise_blank_answer` |
| **Zip bomb** | A tiny zip file that unpacks to gigabytes. A .docx is a zip, so we add up the unpacked sizes listed in the zip index and refuse it before unpacking. | `check_docx_readable` |
| **Section (Word)** | A group of paragraphs of similar size. Word files have no real pages, so sections are used for citations. | `group_into_sections` |
| **Rubric-based grading** | Judging an answer against a list of required ideas (key points) instead of a vague "is it good?". Gives partial credit and consistent results. | `app/services/grading.py` |
| **LLM-as-a-judge** | Using an LLM to evaluate text (here: which key points a short answer covers). Needs a clear rubric, low temperature and checked output. | `app/prompts/grading.py` |
| **Partial credit** | Marks in proportion to the key points covered, e.g. 1 of 3 points on a 3-mark question = 1 mark. | `score_from_key_points` |
| **Clamping** | Forcing a value into allowed limits (a score can never be below 0 or above the maximum). | `score_from_key_points` |
| **Fail closed vs. never penalise** | If the safety check breaks, block (fail closed). If grading breaks, error and retry - never score 0 for our mistake. | `moderation.py`, `grading.py` |
| **Streamlit re-run** | Streamlit runs the whole script again after every click; values you want to keep go in `st.session_state`. | `ui/state.py` |
| **Multi-speaker TTS** | One speech request that contains several speakers; each speaker is mapped to a voice and the model returns the whole conversation as audio. | `gemini_tts.py` |
| **WAV** | A simple audio file format (header + raw samples). Easy to join with Python's built-in `wave` module. | `app/utils/audio.py` |
| **Quota (daily / per-minute)** | A cap on API requests. The free tier has both. A per-minute cap clears quickly (retry helps); a per-day cap does not. | `is_daily_quota_error` |
| **Answer key / rubric** | The correct answer and the key points that earn marks, stored only on the server. | `QuizQuestion` |
| **Distractor** | A wrong but believable option in a multiple-choice question. | Quiz prompt |
| **Magic bytes** | The first bytes of a file that reveal its real type. | `validation.py` |
