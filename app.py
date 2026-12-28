import streamlit as st
from pdf_utils import extract_pages, search_pages, make_snippet, chunk_pages
from embeddings import embed_chunks, embed_question, top_chunks
from llm import ask_ai, AnswerError, NOT_FOUND_TAG

st.set_page_config(page_title="Exam Prep Assistant")
st.title("Exam Prep Assistant")
st.write("Upload your notes or question bank (PDF), ask a question, and get an answer from your own pages.")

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

    pages = st.session_state["pages"]
    chunks = st.session_state["chunks"]
    vectors = st.session_state["vectors"]

    st.success(f"{file.name}: {len(pages)} pages, {len(chunks)} chunks.")
    empty = [p["page"] for p in pages if not p["text"].strip()]
    if empty:
        st.warning(f"No readable text on page(s): {empty}. They may be scanned images.")

    st.subheader("Ask a question")
    with st.form("ask_form"):
        question = st.text_input("Type your question")
        submitted = st.form_submit_button("Get answer")

    if submitted and question.strip():
        q = question.strip()
        cache_key = (file_key, q.lower())
        if cache_key not in st.session_state["answers"]:
            best = top_chunks(embed_question(q), vectors, chunks, k=4)
            try:
                with st.spinner("Thinking..."):
                    answer = ask_ai(q, best)
                st.session_state["answers"][cache_key] = {"chunks": best, "answer": answer, "error": None}
            except AnswerError as e:
                # errors are not saved, so pressing the button again retries
                st.session_state["answers"].pop(cache_key, None)
                st.session_state["last"] = {"question": q, "chunks": best, "answer": None, "error": str(e)}
            else:
                st.session_state["last"] = {"question": q, **st.session_state["answers"][cache_key]}
        else:
            st.session_state["last"] = {"question": q, **st.session_state["answers"][cache_key]}

    last = st.session_state.get("last")
    if last:
        st.markdown(f"**Question:** {last['question']}")
        if last["error"]:
            st.error(last["error"])
        elif last["answer"].strip() == NOT_FOUND_TAG:
            st.info("I could not find the answer to this in your PDF. Try different words, or check that the topic is in this file.")
        else:
            st.markdown(last["answer"])
            used = sorted({c["page"] for c in last["chunks"]})
            st.caption("Pages searched for this answer: " + ", ".join(str(p) for p in used))
        with st.expander("Show the chunks sent to the AI"):
            for c in last["chunks"]:
                st.caption(f"Page {c['page']} (score {c['score']:.2f})")
                st.write(c["text"])

    with st.expander("Word search"):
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