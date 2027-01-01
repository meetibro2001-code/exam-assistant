import html
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from pdf_utils import extract_pages, search_pages, make_snippet, chunk_pages, sample_chunks
from embeddings import embed_chunks, embed_question, top_chunks
from llm import (ask_ai, make_quiz, AnswerError, NOT_FOUND_TAG,
                 MARK_STYLES, MAX_QUIZ_QUESTIONS)
from usage import DailyBudget

load_dotenv()
st.set_page_config(page_title="Exam Prep Assistant", page_icon="📚")


def load_css():
    """Load the look of the app from style.css (if the file is missing, the app still works)."""
    try:
        css = Path(__file__).with_name("style.css").read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


load_css()

MAX_PAGES = 150          # the free hosting has limited memory, so very large PDFs are refused
MAX_QUESTION_CHARS = 500
MAX_TOPIC_CHARS = 100


def setting(name, default=None):
    """Read a setting from Streamlit secrets (online) or the .env file / environment (on your computer)."""
    try:
        value = st.secrets.get(name)
    except Exception:           # no secrets file on your computer
        value = None
    return value if value not in (None, "") else os.getenv(name, default)


OWNER_KEY = (setting("AI_API_KEY") or "").strip()
if OWNER_KEY == "your_key_here":
    OWNER_KEY = ""
DAILY_LIMIT = int(setting("DEMO_DAILY_LIMIT", 30))      # requests per day on the owner's key, for ALL visitors
SESSION_LIMIT = int(setting("SESSION_LIMIT", 8))        # requests per visit on the owner's key


@st.cache_resource
def get_budget(limit):
    return DailyBudget(limit)


def call_ai(function, *args, **kwargs):
    """Run an AI call with the visitor's own key if given, otherwise the owner's key within the limits."""
    user_key = (st.session_state.get("user_key") or "").strip()
    if user_key:
        return function(*args, api_key=user_key, **kwargs)
    if not OWNER_KEY:
        raise AnswerError("No API key is set up. Paste your own free Groq key in the sidebar (console.groq.com).")
    if st.session_state["demo_used"] >= SESSION_LIMIT:
        raise AnswerError(f"You have used the {SESSION_LIMIT} free demo requests for this visit. "
                          "Paste your own free Groq key in the sidebar to keep going.")
    budget = get_budget(DAILY_LIMIT)
    if not budget.take():
        raise AnswerError("Today's free demo limit is used up. Paste your own free Groq key in the sidebar, or come back tomorrow.")
    try:
        result = function(*args, api_key=OWNER_KEY, **kwargs)
    except AnswerError:
        budget.refund()          # a failed call does not count
        raise
    st.session_state["demo_used"] += 1
    show_counter()               # update the sidebar straight away
    return result



def show_answer(item, show_chunks=True):
    """Show one saved answer (or its error) on the screen."""
    if item["error"]:
        st.error(item["error"])
    elif not item["answer"] or item["answer"].strip() == NOT_FOUND_TAG:
        st.info("I could not find the answer to this in your PDF. Try different words, or check that the topic is in this file.")
    else:
        with st.container(border=True):
            st.markdown('<span class="answer-marker"></span>', unsafe_allow_html=True)
            st.markdown(item["answer"])
        used = sorted({c["page"] for c in item["chunks"]})
        st.caption("Pages searched for this answer: " + ", ".join(str(p) for p in used))
    if show_chunks:
        with st.expander("Show the chunks sent to the AI"):
            for c in item["chunks"]:
                st.caption(f"Page {c['page']} (score {c['score']:.2f})")
                st.write(c["text"])


def remember(entry):
    """Keep the newest answers at the top of the history (max 20, no repeats)."""
    history = st.session_state["history"]
    history[:] = [h for h in history if h["key"] != entry["key"]]
    history.insert(0, entry)
    del history[20:]

st.session_state.setdefault("demo_used", 0)

with st.sidebar:
    st.header("About")
    st.write("Upload a PDF, ask questions and get answers with page numbers, or take a quiz made from your own pages.")
    st.text_input("Your Groq API key (optional)", type="password", key="user_key",
                  help="Free at console.groq.com. Used only for your requests in this visit and never saved.")
    counter_slot = st.empty()


def show_counter():
    """Show which key is in use and how many free demo requests are left."""
    if (st.session_state.get("user_key") or "").strip():
        counter_slot.caption("Using your own key.")
    elif OWNER_KEY:
        counter_slot.caption(f"Free demo requests left today: {get_budget(DAILY_LIMIT).left()}. "
                             f"This visit: {max(0, SESSION_LIMIT - st.session_state['demo_used'])}.")
    else:
        counter_slot.caption("Paste a key above to use the AI features.")


show_counter()

st.markdown(
    '<div class="eyebrow">AI study companion</div>'
    '<h1 class="hero">Exam Prep <em>Assistant</em></h1>'
    '<p class="lede">Upload your notes or a question bank. Ask in plain English and get answers '
    'from your own pages, with the page number, or practise with a quiz.</p>'
    '<div class="chips"><span class="chip">Answers with page numbers</span>'
    '<span class="chip">3, 5 and 7 mark lengths</span><span class="chip">Quiz mode</span></div>',
    unsafe_allow_html=True,
)

file = st.file_uploader("Upload a PDF", type="pdf")

if not file:
    st.markdown(
        '<div class="steps">'
        '<div class="step"><b>01</b><h4>Upload</h4><p>Add a PDF of your notes or a question bank.</p></div>'
        '<div class="step"><b>02</b><h4>Ask</h4><p>Type a question and choose how long the answer should be.</p></div>'
        '<div class="step"><b>03</b><h4>Practise</h4><p>Take a quiz made from your own pages.</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

if file:
    # Build the search index only once per file (not on every click)
    file_key = f"{file.name}-{file.size}"
    if st.session_state.get("file_key") != file_key:
        with st.spinner("Reading the PDF and building the search index..."):
            pages = extract_pages(file)
            if len(pages) > MAX_PAGES:
                st.error(f"This PDF has {len(pages)} pages. To keep the app fast, the limit is {MAX_PAGES} pages. "
                         "Please upload a shorter file or split it.")
                st.stop()
            chunks = chunk_pages(pages)
            vectors = embed_chunks(chunks)
        st.session_state["file_key"] = file_key
        st.session_state["pages"] = pages
        st.session_state["chunks"] = chunks
        st.session_state["vectors"] = vectors
        st.session_state["answers"] = {}
        st.session_state["last"] = None
        st.session_state["history"] = []
        st.session_state["quiz"] = None
        st.session_state["quiz_checked"] = False

    pages = st.session_state["pages"]
    chunks = st.session_state["chunks"]
    vectors = st.session_state["vectors"]

    st.success(f"{file.name}: {len(pages)} pages, {len(chunks)} chunks.")
    empty = [p["page"] for p in pages if not p["text"].strip()]
    if empty:
        st.warning(f"No readable text on page(s): {empty}. They may be scanned images.")
    if not chunks:
        st.error("This PDF has no readable text (it may be scanned images), so I cannot search or quiz it. Try a PDF where you can select the text.")
        st.stop()

    ask_tab, quiz_tab, search_tab = st.tabs(["Ask", "Quiz", "Word search"])

    # ---------------- Ask ----------------
    with ask_tab:
        with st.form("ask_form"):
            question = st.text_input("Type your question")
            marks = st.selectbox("Answer length", list(MARK_STYLES.keys()))
            submitted = st.form_submit_button("Get answer")

        if submitted and len(question.strip()) > MAX_QUESTION_CHARS:
            st.error(f"Please keep the question under {MAX_QUESTION_CHARS} characters.")
        elif submitted and question.strip():
            q = question.strip()
            cache_key = (file_key, q.lower(), marks)
            result = st.session_state["answers"].get(cache_key)
            if result is None:
                best = top_chunks(embed_question(q), vectors, chunks, k=4)
                try:
                    with st.spinner("Thinking..."):
                        answer = call_ai(ask_ai, q, best, MARK_STYLES[marks])
                    result = {"chunks": best, "answer": answer, "error": None}
                    st.session_state["answers"][cache_key] = result
                except AnswerError as e:
                    # errors are not saved, so pressing the button again retries
                    result = {"chunks": best, "answer": None, "error": str(e)}
            entry = {"question": q, "marks": marks, "key": (q.lower(), marks), **result}
            st.session_state["last"] = entry
            if not entry["error"]:
                remember(entry)

        last = st.session_state.get("last")
        if last:
            st.markdown(
                f'<div class="qline"><span>Question</span>{html.escape(last["question"])} '
                f'<i>({html.escape(last["marks"])})</i></div>',
                unsafe_allow_html=True,
            )
            show_answer(last)

        older = [h for h in st.session_state["history"] if not last or h["key"] != last["key"]]
        if older:
            st.divider()
            st.subheader("Earlier in this session")
            for h in older:
                with st.expander(f"{h['question']}  ({h['marks']})"):
                    show_answer(h, show_chunks=False)
        if st.session_state["history"]:
            if st.button("Clear history"):
                st.session_state["history"] = []
                st.session_state["last"] = None
                st.rerun()

    # ---------------- Quiz ----------------
    with quiz_tab:
        st.write("The AI writes multiple-choice questions from your PDF. Leave the topic empty to cover the whole PDF.")
        with st.form("quiz_form"):
            topic = st.text_input("Topic (optional)", placeholder="e.g. Hasse diagrams")
            n = st.number_input("Number of questions", min_value=1, max_value=MAX_QUIZ_QUESTIONS, value=5, step=1)
            make = st.form_submit_button("Make quiz")

        if make and len(topic.strip()) > MAX_TOPIC_CHARS:
            st.error(f"Please keep the topic under {MAX_TOPIC_CHARS} characters.")
        elif make:
            if topic.strip():
                picked = top_chunks(embed_question(topic.strip()), vectors, chunks, k=6)
            else:
                picked = sample_chunks(chunks, k=6)
            try:
                with st.spinner("Writing your quiz..."):
                    quiz = call_ai(make_quiz, picked, int(n))
                st.session_state["quiz"] = quiz
                st.session_state["quiz_id"] = st.session_state.get("quiz_id", 0) + 1
                st.session_state["quiz_checked"] = False
            except AnswerError as e:
                st.error(str(e))

        quiz = st.session_state.get("quiz")
        if quiz:
            quiz_id = st.session_state["quiz_id"]
            for i, item in enumerate(quiz):
                st.radio(f"Q{i + 1}. {item['question']}", item["options"], index=None, key=f"quiz_{quiz_id}_{i}")
            if st.button("Check answers"):
                st.session_state["quiz_checked"] = True

            if st.session_state["quiz_checked"]:
                score = 0
                for i, item in enumerate(quiz):
                    choice = st.session_state.get(f"quiz_{quiz_id}_{i}")
                    where = f" (Page {item['page']})" if item["page"] else ""
                    if choice is None:
                        st.warning(f"Q{i + 1}: not answered. Correct answer: {item['answer']}.{where} {item['explanation']}")
                    elif choice == item["answer"]:
                        score += 1
                        st.success(f"Q{i + 1}: correct.{where} {item['explanation']}")
                    else:
                        st.error(f"Q{i + 1}: wrong. Correct answer: {item['answer']}.{where} {item['explanation']}")
                st.subheader(f"Score: {score} / {len(quiz)}")

    # ---------------- Word search ----------------
    with search_tab:
        word = st.text_input("Search for a word")
        if word:
            results = search_pages(pages, word)
            if results:
                st.write("Found on page(s): " + ", ".join(str(r["page"]) for r in results))
                for r in results:
                    st.caption(f"Page {r['page']} ({r['count']} match(es))")
                    st.write(make_snippet(r["text"], word))
            else:
                st.info("Word not found in this PDF.")
