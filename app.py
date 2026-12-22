import streamlit as st
from pypdf import PdfReader

st.set_page_config(page_title="Exam Prep Assistant")
st.title("Exam Prep Assistant")
st.write("Phase 0 check: upload a PDF and I will count its pages.")

file = st.file_uploader("Upload a PDF", type="pdf")

if file:
    reader = PdfReader(file)
    st.success(f"{file.name} has {len(reader.pages)} pages.")
    first_page_text = reader.pages[0].extract_text() or "(no text found on page 1)"
    st.text_area("Text from page 1", first_page_text, height=220)
