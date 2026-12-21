import os
import time
import tempfile
import threading
import streamlit as st
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
VIP_PASSCODE = os.getenv("VIP_PASSCODE")

st.set_page_config(
    page_title="Photo → E-Commerce Listing Pack",
    page_icon="🏷️",
    layout="centered",
    initial_sidebar_state="collapsed"
)

LOCK = threading.Lock()

@st.cache_resource
def get_genai_client(api_key: str | None):
    if not api_key:
        return None
    return genai.Client(api_key=api_key)

@st.cache_resource
def get_global_limiter():
    return {"count": 0, "reset_time": time.time() + 3600, "lock": threading.Lock()}

limiter = get_global_limiter()
with limiter["lock"]:
    if time.time() > limiter["reset_time"]:
        limiter["count"] = 0
        limiter["reset_time"] = time.time() + 3600

with st.sidebar.expander("Admin Access"):
    vip_code = st.text_input("Passcode", type="password")
is_vip = bool(VIP_PASSCODE and vip_code == VIP_PASSCODE)
MAX_HOURLY_LISTINGS = 15

class ListingPack(BaseModel):
    seo_title: str = Field(description="High-converting, keyword-rich listing title tailored to the chosen platform's search algorithm (max 80 chars)")
    suggested_price_range: str = Field(description="Realistic price range grounded in current web search listings for this item, condition, and marketplace (e.g., '$85 - $110')")
    pricing_notes: str = Field(description="Brief explanation of current listing comps or pricing factors found via search")
    detected_details: str = Field(description="Confirmed item name/model, brand, colors, material, and condition")
    description: str = Field(description="Persuasive, clean product description ready to paste into the listing")
    bullet_highlights: list[str] = Field(description="5 punchy feature/benefit bullet points")
    search_tags: list[str] = Field(description="10 high-intent SEO tags/keywords separated cleanly")
    tiktok_hook_and_caption: str = Field(description="A scroll-stopping 15-second TikTok/Reels hook + short caption with 4 hashtags to promote the item")

st.title("🏷️ Photo → Listing & Ad Pack")
st.caption("Snap 1–4 product photos, optionally specify the exact model, and generate a marketplace-grounded listing + ad pack.")

usage_badge = st.empty()

def render_usage_badge():
    with limiter["lock"]:
        if time.time() > limiter["reset_time"]:
            limiter["count"] = 0
            limiter["reset_time"] = time.time() + 3600
        count = limiter["count"]
        reset_time = limiter["reset_time"]

    if is_vip:
        usage_badge.success("👑 **VIP MODE ACTIVE** — Unlimited listing packs unlocked")
    else:
        remaining = max(0, MAX_HOURLY_LISTINGS - count)
        minutes_left = max(1, int((reset_time - time.time()) // 60) + 1)
        if remaining > 0:
            usage_badge.info(f"⚡ **Free Community Pool:** **{remaining} / {MAX_HOURLY_LISTINGS}** listing packs left this hour *(resets in ~{minutes_left} min)*")
        else:
            usage_badge.warning(f"⏳ **Hourly Limit Reached:** **0 / {MAX_HOURLY_LISTINGS}** packs left *(resets in ~{minutes_left} min)*")

render_usage_badge()

col_plat, col_cond = st.columns(2)
with col_plat:
    platform = st.selectbox(
        "Target Marketplace:",
        ["eBay", "Facebook Marketplace", "TikTok Shop", "Etsy", "Poshmark", "Mercari", "Shopify / Amazon"]
    )
with col_cond:
    condition = st.selectbox(
        "Item Condition:",
        ["Brand New / With Tags", "Like New / Open Box", "Good (Lightly Used)", "Vintage / Pre-Owned"]
    )

product_name = st.text_input(
    "Product Name / Brand / Model (Optional, prevents mis-IDs):",
    placeholder="e.g., Nike Ja 3 basketball shoes, Sony WH-1000XM5, Vintage Levi's 501"
)

extra_notes = st.text_input(
    "Additional Details (Size, colorway, flaws, measurements):",
    placeholder="e.g., Men's US 10.5, minor scuff on midsole, includes original box..."
)

uploaded_photos = st.file_uploader(
    "Upload 1–4 Product Photos (JPG, PNG, WEBP)",
    type=["jpg", "jpeg", "png", "webp"],
    accept_multiple_files=True
)

if uploaded_photos:
    if len(uploaded_photos) > 4:
        st.warning("Please upload up to 4 photos per item.")
        st.stop()

    cols = st.columns(len(uploaded_photos))
    for i, img in enumerate(uploaded_photos):
        cols[i].image(img, use_container_width=True)

    client = get_genai_client(API_KEY)
    if not client:
        st.error("Missing GEMINI_API_KEY! Add it to your .env file or Streamlit Secrets.")
    else:
        with limiter["lock"]:
            current_count = limiter["count"]
            reset_time = limiter["reset_time"]

        if not is_vip and current_count >= MAX_HOURLY_LISTINGS:
            minutes_left = max(1, int((reset_time - time.time()) // 60) + 1)
            st.warning(f"Hourly free limit reached ({MAX_HOURLY_LISTINGS} packs/hr). Resets in ~{minutes_left} min!")
            st.stop()

        if st.button("⚡ Generate Sell-Ready Listing Pack", type="primary", use_container_width=True):
            with st.spinner("Checking live marketplace comps & writing listing pack..."):
                uploaded_gemini_files = []
                temp_paths = []

                try:
                    for photo in uploaded_photos:
                        suffix = os.path.splitext(photo.name)[1].lower()
                        mime = f"image/{suffix.lstrip('.').replace('jpg', 'jpeg')}"
                        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                            tmp.write(photo.getvalue())
                            temp_paths.append(tmp.name)
                        with open(temp_paths[-1], "rb") as f:
                            uploaded_gemini_files.append(
                                client.files.upload(file=f, config={"mime_type": mime})
                            )

                    model_hint = product_name.strip() or "Not specified — identify carefully from photos"
                    notes_hint = extra_notes.strip() or "None"

                    prompt = (
                        f"You are an expert reselling and e-commerce listing specialist for **{platform}**.\n"
                        f"User-provided Product / Brand / Model: **{model_hint}** (treat this as authoritative if given, and verify against the photos).\n"
                        f"Stated Condition: **{condition}**.\n"
                        f"Additional Seller Notes: **{notes_hint}**.\n\n"
                        f"Use Google Search to check current listings and market pricing for this exact item and condition on **{platform}** "
                        f"(or closest comparable marketplace listings if platform-specific data is limited). "
                        f"Ground `suggested_price_range` and `pricing_notes` in what you find, write a high-converting title and description "
                        f"tailored to **{platform}** buyers, and create a strong 15-second TikTok/Reels hook + caption."
                    )

                    from google.genai import errors

                    response = None
                    quota_hit = False

                    for model_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
                        try:
                            response = client.models.generate_content(
                                model=model_name,
                                contents=[*uploaded_gemini_files, prompt],
                                config=types.GenerateContentConfig(
                                    tools=[{"google_search": {}}],
                                    response_mime_type="application/json",
                                    response_schema=ListingPack,
                                ),
                            )
                            if response and response.parsed:
                                break
                        except errors.APIError as api_err:
                            if api_err.code == 429:
                                quota_hit = True
                                continue  # Check if fallback model has separate quota, else stop
                            if api_err.code in (500, 503, 504):
                                time.sleep(1.5)
                                continue
                            raise

                    if response is None or response.parsed is None:
                        if quota_hit:
                            raise RuntimeError(
                                "Gemini API quota limit reached (429 RESOURCE_EXHAUSTED). "
                                "Check AI Studio rate limits/billing or try again after quota resets."
                            )
                        raise RuntimeError("Could not generate listing pack after trying fallback models.")
                    for gf in uploaded_gemini_files:
                        try:
                            client.files.delete(name=gf.name)
                        except Exception:
                            pass

                    if not is_vip:
                        with limiter["lock"]:
                            limiter["count"] += 1
                    render_usage_badge()

                    st.session_state["listing_pack"] = response.parsed
                    st.rerun()

                except Exception as e:
                    st.error(f"Something went wrong: {e}")
                finally:
                    for p in temp_paths:
                        if os.path.exists(p):
                            os.remove(p)

if "listing_pack" in st.session_state:
    pack = st.session_state["listing_pack"]
    st.divider()

    m1, m2 = st.columns([1, 2])
    m1.metric("Suggested Price", pack.suggested_price_range)
    m2.info(f"**Confirmed Item:** {pack.detected_details}\n\n**Price Comps:** {pack.pricing_notes}")

    st.subheader("1. SEO Listing Title (Click Copy Icon →)")
    st.code(pack.seo_title, language=None)

    st.subheader("2. Product Description & Highlights")
    full_desc = pack.description + "\n\nKey Highlights:\n" + "\n".join(f"• {b}" for b in pack.bullet_highlights)
    st.code(full_desc, language=None)

    st.subheader("3. Search Tags / Keywords")
    st.code(", ".join(pack.search_tags), language=None)

    st.subheader("4. TikTok / Reels Promo Hook & Caption")
    st.code(pack.tiktok_hook_and_caption, language=None)
