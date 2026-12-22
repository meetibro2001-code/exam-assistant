import streamlit as st
from pdf_utils import extract_pages, search_pages, make_snippet

st.set_page_config(page_title="Exam Prep Assistant")
st.title("Exam Prep Assistant")
st.write("Phase 1: upload a PDF, then search for a word.")

file = st.file_uploader("Upload a PDF", type="pdf")

if file:
    pages = extract_pages(file)
    empty = [p["page"] for p in pages if not p["text"].strip()]

    st.success(f"{file.name} has {len(pages)} pages.")
    if empty:
        st.warning(f"No readable text on page(s): {empty}. They may be scanned images.")

    word = st.text_input("Search for a word")
    if word:
        results = search_pages(pages, word)
        if results:
            found = ", ".join(str(r["page"]) for r in results)
            st.write(f"Found on {len(results)} page(s): {found}")
            for r in results:
                with st.expander(f"Page {r['page']} ({r['count']} match(es))"):
                    st.write(make_snippet(r["text"], word))
        else:
            st.info("Word not found in this PDF.")