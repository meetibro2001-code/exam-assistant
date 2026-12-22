import streamlit as st
from pdf_utils import extract_pages, search_pages, make_snippet, chunk_pages
from embeddings import embed_chunks, embed_question, top_chunks

st.set_page_config(page_title="Exam Prep Assistant")
st.title("Exam Prep Assistant")
st.write("Phase 2, Part C: upload a PDF and ask a question. I will show the best matching chunks.")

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

    pages = st.session_state["pages"]
    chunks = st.session_state["chunks"]
    vectors = st.session_state["vectors"]

    st.success(f"{file.name}: {len(pages)} pages, {len(chunks)} chunks.")
    empty = [p["page"] for p in pages if not p["text"].strip()]
    if empty:
        st.warning(f"No readable text on page(s): {empty}. They may be scanned images.")

    st.subheader("Ask a question")
    question = st.text_input("Type your question")
    if question.strip():
        best = top_chunks(embed_question(question), vectors, chunks, k=4)
        for rank, c in enumerate(best, start=1):
            with st.expander(f"#{rank}  Page {c['page']}  (score {c['score']:.2f})", expanded=(rank == 1)):
                st.write(c["text"])

    with st.expander("Word search (Phase 1)"):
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