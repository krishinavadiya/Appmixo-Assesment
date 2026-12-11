import os
import requests
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
st.set_page_config(page_title="Kubernetes Docs Assistant", page_icon="📚")
st.title("Kubernetes Documentation Assistant")
st.caption("Answers are grounded in the indexed Kubernetes v1.33 documentation.")
question = st.text_area("Ask a question", placeholder="What is a Kubernetes Pod?")


def _friendly_api_error(response: requests.Response) -> str:
    if response.status_code == 422:
        return "Please enter a valid question (3–2000 characters)."
    if response.status_code == 503:
        return "The Q&A service is temporarily unavailable. Please try again later."
    return "Unable to process your request right now. Please try again later."


if st.button("Ask", type="primary", disabled=not question.strip()):
    try:
        response = requests.post(f"{API}/ask", json={"question": question}, timeout=90)
        if not response.ok:
            st.error(_friendly_api_error(response))
        else:
            result = response.json()
            if result["refused"]:
                st.warning("Question refused — no sufficiently relevant documentation was found.")
                st.write(result["answer"])
                st.caption(result.get("refusal_reason", ""))
            else:
                st.success("Answer generated")
                st.markdown(result["answer"])
                st.subheader("Sources")
                for s in result["sources"]:
                    st.markdown(f"- **{s['page']}** — {s['section']}  \n  {s['url']}")
    except requests.RequestException:
        st.error("Could not connect to the Q&A backend. Please ensure the API server is running.")
