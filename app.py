import streamlit as st
from pdf_utils import extract_pages, search_pages, make_snippet, chunk_pages, sample_chunks
from embeddings import embed_chunks, embed_question, top_chunks
from llm import (ask_ai, make_quiz, AnswerError, NOT_FOUND_TAG,
                 MARK_STYLES, MAX_QUIZ_QUESTIONS)

st.set_page_config(page_title="Exam Prep Assistant")
st.title("Exam Prep Assistant")
st.write("Upload your notes or question bank (PDF), ask questions, or practise with a quiz made from your own pages.")

file = st.file_uploader("Upload a PDF", type="pdf")

if file:
    # Build the search index only once per file (not on every click)
    file_key = f"{file.name}-{file.size}"
    if st.session_state.get("file_key") != file_key:
        with st.spinner("Reading the PDF and building the search index..."):
            pages = extract_pages(file)
            chunks = chunk_pages(pages)
            vectors = embed_chunks(chunks)
        st.session_state["file_key"] = file_key
        st.session_state["pages"] = pages
        st.session_state["chunks"] = chunks
        st.session_state["vectors"] = vectors
        st.session_state["answers"] = {}
        st.session_state["last"] = None
        st.session_state["quiz"] = None
        st.session_state["quiz_checked"] = False

    pages = st.session_state["pages"]
    chunks = st.session_state["chunks"]
    vectors = st.session_state["vectors"]

    st.success(f"{file.name}: {len(pages)} pages, {len(chunks)} chunks.")
    empty = [p["page"] for p in pages if not p["text"].strip()]
    if empty:
        st.warning(f"No readable text on page(s): {empty}. They may be scanned images.")

    ask_tab, quiz_tab, search_tab = st.tabs(["Ask", "Quiz", "Word search"])

    # ---------------- Ask ----------------
    with ask_tab:
        with st.form("ask_form"):
            question = st.text_input("Type your question")
            marks = st.selectbox("Answer length", list(MARK_STYLES.keys()))
            submitted = st.form_submit_button("Get answer")

        if submitted and question.strip():
            q = question.strip()
            cache_key = (file_key, q.lower(), marks)
            if cache_key not in st.session_state["answers"]:
                best = top_chunks(embed_question(q), vectors, chunks, k=4)
                try:
                    with st.spinner("Thinking..."):
                        answer = ask_ai(q, best, MARK_STYLES[marks])
                    st.session_state["answers"][cache_key] = {"chunks": best, "answer": answer, "error": None}
                except AnswerError as e:
                    # errors are not saved, so pressing the button again retries
                    st.session_state["answers"].pop(cache_key, None)
                    st.session_state["last"] = {"question": q, "marks": marks, "chunks": best, "answer": None, "error": str(e)}
                else:
                    st.session_state["last"] = {"question": q, "marks": marks, **st.session_state["answers"][cache_key]}
            else:
                st.session_state["last"] = {"question": q, "marks": marks, **st.session_state["answers"][cache_key]}

        last = st.session_state.get("last")
        if last:
            st.markdown(f"**Question:** {last['question']}  ({last['marks']})")
            if last["error"]:
                st.error(last["error"])
            elif not last["answer"] or last["answer"].strip() == NOT_FOUND_TAG:
                st.info("I could not find the answer to this in your PDF. Try different words, or check that the topic is in this file.")
            else:
                st.markdown(last["answer"])
                used = sorted({c["page"] for c in last["chunks"]})
                st.caption("Pages searched for this answer: " + ", ".join(str(p) for p in used))
            with st.expander("Show the chunks sent to the AI"):
                for c in last["chunks"]:
                    st.caption(f"Page {c['page']} (score {c['score']:.2f})")
                    st.write(c["text"])

    # ---------------- Quiz ----------------
    with quiz_tab:
        st.write("The AI writes multiple-choice questions from your PDF. Leave the topic empty to cover the whole PDF.")
        with st.form("quiz_form"):
            topic = st.text_input("Topic (optional)", placeholder="e.g. Hasse diagrams")
            n = st.number_input("Number of questions", min_value=1, max_value=MAX_QUIZ_QUESTIONS, value=5, step=1)
            make = st.form_submit_button("Make quiz")

        if make:
            if topic.strip():
                picked = top_chunks(embed_question(topic.strip()), vectors, chunks, k=6)
            else:
                picked = sample_chunks(chunks, k=6)
            try:
                with st.spinner("Writing your quiz..."):
                    quiz = make_quiz(picked, int(n))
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