# Exam Prep Assistant

An AI study helper. Upload your notes or a question bank (PDF), ask questions in plain English, and get answers **from your own pages, with page numbers**. You can also practise with an auto-made quiz.

**Live demo:** [hrutvik-exam-prep.streamlit.app](https://hrutvik-exam-prep.streamlit.app)

![Home page](screenshots/home.png)

## What it does

- **Ask tab:** type a question, choose the answer length (Normal, 3, 5 or 7 marks) and get an answer built only from your PDF, with the pages it used.
- **Says "not found"** instead of making things up when the PDF does not contain the answer.
- **Quiz tab:** makes multiple-choice questions from your pages, then checks your answers and shows a score.
- **Word search tab:** finds every page where a word appears.
- **History:** keeps your earlier questions for the session.

![Answer with page numbers](screenshots/answer.png)

![Quiz](screenshots/quiz.png)

## How it works (RAG)

RAG means *retrieval-augmented generation*: find the right pages first, then let the AI answer from only those.

1. **Read:** `pypdf` pulls the text out of each page.
2. **Chunk:** the text is cut into small overlapping pieces (600 characters, 100 overlap).
3. **Embed:** each piece becomes a list of 384 numbers that captures its meaning (`fastembed`, model `BAAI/bge-small-en-v1.5`, runs on your own machine).
4. **Retrieve:** the question is turned into numbers too, and the closest pieces are found with cosine similarity (`numpy`).
5. **Generate:** the best pieces are sent to an LLM (Groq API) with strict instructions: answer only from these excerpts, or say `NOT_IN_PDF`.
6. **Clean up:** the answer is tidied (for example LaTeX symbols become normal text) and shown with page numbers.

## Built with

Python, Streamlit, pypdf, fastembed, numpy, requests, Groq API, custom CSS.

## Safety and limits

- Daily and per-visit request limits protect the free API quota (`usage.py`).
- Visitors can paste their own Groq key in the sidebar for unlimited use. The key is used for that visit only and is never stored.
- Input limits: 25 MB upload, 150 pages, short question and topic lengths.
- The PDF text is treated as data, not instructions, to reduce prompt injection.

## Run it on your computer

```
git clone https://github.com/meetibro2001-code/exam-assistant.git
cd exam-assistant
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and put your own free key from [console.groq.com](https://console.groq.com) in it:

```
AI_API_KEY=your_key_here
```

Then start the app:

```
streamlit run app.py
```

The first run downloads the embedding model (about 130 MB).

## Project files

| File | What it does |
| --- | --- |
| `app.py` | The Streamlit page: tabs, forms, limits, history |
| `pdf_utils.py` | Reads the PDF, word search, chunking |
| `embeddings.py` | Turns text into numbers and finds the closest chunks |
| `llm.py` | Talks to the AI, builds prompts, parses quizzes |
| `usage.py` | Daily request budget |
| `style.css` | Dark and gold design |

## Notes

Built by Hrutvik Meshram, Computer Engineering student, as a portfolio project. Do not upload copyrighted books to a public demo; use your own notes.
