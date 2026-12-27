
import os
import time
import tempfile
import base64
import html
import json
import hashlib
import streamlit as st

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai import errors
from supabase import create_client
from streamlit_cookies_controller import CookieController
from cryptography.fernet import Fernet


load_dotenv()


def get_setting(name):
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets.get(name)
    except Exception:
        return None


API_KEY = get_setting("GEMINI_API_KEY")
VIP_PASSCODE = get_setting("VIP_PASSCODE")
SUPABASE_URL = get_setting("SUPABASE_URL")
SUPABASE_KEY = get_setting("SUPABASE_PUBLISHABLE_KEY")
COOKIE_PASSWORD = get_setting("SUPABASE_COOKIE_PASSWORD")


st.set_page_config(
    page_title="Photo → Listing | Vantage Studio",
    page_icon="🏷️",
    layout="centered",
    initial_sidebar_state="collapsed"
)


st.markdown("""
<style>
    :root {
        --vantage-purple: #9565f5;
        --vantage-purple-dark: #7545d6;
        --vantage-bg: #11100f;
        --vantage-card: #1b1a19;
        --vantage-border: #35312f;
        --vantage-text: #f4f1f8;
        --vantage-muted: #a39da8;
    }

    .stApp, [data-testid="stAppViewContainer"] {
        background: var(--vantage-bg);
        color: var(--vantage-text);
    }
