import streamlit as st

from streamlit_app import render
from tests.demo import make_demo_service


@st.cache_resource
def demo_service():
    return make_demo_service()


if "service" not in st.session_state:
    st.session_state["service"] = demo_service()

render()
