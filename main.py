import io
import os
import re

import streamlit as st

# Reuse a project-level generate_response function if it exists. Otherwise,
# fall back to the official Groq client and GROQ_API_KEY environment variable.
try:
    from groq import generate_response
except ImportError:
    try:
        from groq import Groq

        def generate_response(prompt, temperature=0.3, max_tokens=1024):
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                raise RuntimeError("Set the GROQ_API_KEY environment variable before asking a question.")

            client = Groq(api_key=api_key)
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
    except ImportError:
        def generate_response(prompt, temperature=0.3, max_tokens=1024):
            raise RuntimeError("Groq is not installed. Run: pip install groq")


CSS = """
<style>
.history {
    max-height: 300px;
    overflow-y: auto;
    padding: 10px;
    border: 1px solid #ccc;
    border-radius: 5px;
    margin-bottom: 10px;
}
.q { font-weight: bold; color: #2c3e50; margin-bottom: 5px; }
.a { white-space: pre-wrap; color: #34495e; margin-bottom: 10px; line-height: 1.5; }
</style>
"""


def export_bytes(history):
    text = "".join(
        f"Q{i}: {item['question']}\nA: {item['answer']}\n\n"
        for i, item in enumerate(history, 1)
    )
    return io.BytesIO(text.encode("utf-8"))


def setup_ui():
    st.set_page_config(
        
        page_icon="",
        layout="centered",
    )

    st.session_state.setdefault("history", [])
    col_clear, col_download = st.columns([1, 1])
    with col_clear:
        if st.button("Clear conversation"):
            st.session_state.history = []
            st.rerun()
   

def looks_incomplete(text: str) -> bool:
    if not text or len(text.strip()) < 10:
        return True

    stripped = text.strip()
    if stripped.endswith(("**", "*", "-", ":", ",", "(", "{", "[")):
        return True
    if re.search(r"\d+\.\s*\*\*$", stripped):
        return True
    if not re.search(r"[.!?]\s*$", stripped):
        return True
    return False


def complete_answer(question: str, max_rounds: int = 2) -> str:
    base_prompt = (
        "Answer the following question clearly. "
        "Use numbered points, complete every sentence and point, "
        "and use accurate, up-to-date facts.\n\n"
        f"Question: {question}"
    )

    answer = generate_response(base_prompt, temperature=0.3, max_tokens=1024)
    rounds = 0

    while rounds < max_rounds and looks_incomplete(answer):
        continuation_prompt = (
            "Continue exactly from the end of the answer below. "
            "Do not repeat earlier text. Complete every unfinished point "
            "and finish the answer.\n\n"
            f"Question: {question}\n\n"
            f"Answer so far:\n{answer}\n\nContinue:"
        )
        more = generate_response(
            continuation_prompt,
            temperature=0.3,
            max_tokens=1024,
        )
        if not more or more.strip() in answer:
            break

        answer = (answer.rstrip() + "\n" + more.lstrip()).strip()
        rounds += 1

    return answer


def main():
    setup_ui()
    st.title("AI Teaching Assistant")
    st.write("Ask any question.")

    if "history" not in st.session_state:
        st.session_state.history = []

    with st.form("question_form", clear_on_submit=True):
        user_input = st.text_area("Enter your question", key="question")
        submitted = st.form_submit_button("Ask")

    if submitted:
        question = user_input.strip()
        if not question:
            st.warning("enter a question.")
        else:
            with st.spinner("cooking your ans"):
                try:
                    response = complete_answer(question)
                except Exception as exc:
                    st.error(f"Unable to generate a response: {exc}")
                else:
                    st.session_state.history.insert(
                        0,
                        {"question": question, "answer": response},
                    )

    if st.session_state.history:
        st.subheader("Conversation")
        for item in st.session_state.history:
            st.markdown(f"<div class='q'>Q: {item['question']}</div>", unsafe_allow_html=True)
            st.markdown(item["answer"])

        st.download_button(
            "Download conversation",
            data=export_bytes(st.session_state.history),
            file_name="ai_teaching_assistant.txt",
            mime="text/plain",
        )


if __name__ == "__main__":
    main()
