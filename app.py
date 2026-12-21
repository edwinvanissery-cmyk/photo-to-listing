import os
import time
import tempfile
import streamlit as st
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# Load private keys from .env locally or Streamlit Secrets in the cloud
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
VIP_PASSCODE = os.getenv("VIP_PASSCODE")

st.set_page_config(
    page_title="Photo → E-Commerce Listing Pack",
    page_icon="🏷️",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Global server-side limiter (survives page refreshes across all visitors)
@st.cache_resource
def get_global_limiter():
    return {"count": 0, "reset_time": time.time() + 3600}

limiter = get_global_limiter()
if time.time() > limiter["reset_time"]:
    limiter["count"] = 0
    limiter["reset_time"] = time.time() + 3600

# Secret VIP bypass in the sidebar
with st.sidebar.expander("Admin Access"):
    vip_code = st.text_input("Passcode", type="password")
is_vip = bool(VIP_PASSCODE and vip_code == VIP_PASSCODE)
MAX_HOURLY_LISTINGS = 15

# Strict schema so Gemini returns clean, structured listing sections every time
class ListingPack(BaseModel):
    seo_title: str = Field(description="High-converting, keyword-rich listing title tailored to the chosen platform's search algorithm (max 80 chars)")
    suggested_price_range: str = Field(description="Realistic resale/retail price range based on visible item brand, material, and condition (e.g., '$45 - $60')")
    detected_details: str = Field(description="Item type, brand/style if visible, colors, material, and visible condition")
    description: str = Field(description="Persuasive, clean product description ready to paste into the listing")
    bullet_highlights: list[str] = Field(description="5 punchy feature/benefit bullet points")
    search_tags: list[str] = Field(description="10 high-intent SEO tags/keywords separated cleanly")
    tiktok_hook_and_caption: str = Field(description="A scroll-stopping 15-second TikTok/Reels hook + short caption with 4 hashtags to promote the item")

st.title("🏷️ Photo → Listing & Ad Pack")
st.caption("Snap 1–4 product photos and instantly generate an SEO title, persuasive description, tags, and TikTok promo caption.")

usage_badge = st.empty()

def render_usage_badge():
    if is_vip:
        usage_badge.success("👑 **VIP MODE ACTIVE** — Unlimited listing packs unlocked")
    else:
        remaining = max(0, MAX_HOURLY_LISTINGS - limiter["count"])
        minutes_left = max(1, int((limiter["reset_time"] - time.time()) // 60) + 1)
        if remaining > 0:
            usage_badge.info(f"⚡ **Free Community Pool:** **{remaining} / {MAX_HOURLY_LISTINGS}** listing packs left this hour *(resets in ~{minutes_left} min)*")
        else:
            usage_badge.warning(f"⏳ **Hourly Limit Reached:** **0 / {MAX_HOURLY_LISTINGS}** packs left *(resets in ~{minutes_left} min)*")

render_usage_badge()

col_plat, col_cond = st.columns(2)
with col_plat:
    platform = st.selectbox(
        "Target Marketplace:",
        ["eBay / Facebook Marketplace", "TikTok Shop", "Etsy", "Poshmark / Mercari", "Shopify / Amazon"]
    )
with col_cond:
    condition = st.selectbox(
        "Item Condition:",
        ["Brand New / With Tags", "Like New / Open Box", "Good (Lightly Used)", "Vintage / Pre-Owned"]
    )

extra_notes = st.text_input("Optional Details (Brand, size, flaws, measurements):", placeholder="e.g., Size Large, minor scuff on heel, handmade soy wax...")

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

    if not API_KEY:
        st.error("Missing GEMINI_API_KEY! Add it to your .env file or Streamlit Secrets.")
    else:
        if not is_vip and limiter["count"] >= MAX_HOURLY_LISTINGS:
            minutes_left = max(1, int((limiter["reset_time"] - time.time()) // 60) + 1)
            st.warning(f"Hourly free limit reached ({MAX_HOURLY_LISTINGS} packs/hr). Resets in ~{minutes_left} min!")
            st.stop()

        if st.button("⚡ Generate Sell-Ready Listing Pack", type="primary", use_container_width=True):
            with st.spinner("Analyzing product photos & writing SEO listing..."):
                client = genai.Client(api_key=API_KEY)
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
                            uploaded_gemini_files.append(client.files.upload(file=f, config={"mime_type": mime}))

                    prompt = (
                        f"Inspect these product photos carefully and generate a high-converting listing pack for **{platform}**. "
                        f"Stated condition: **{condition}**. Additional seller notes: **{extra_notes or 'None'}**. "
                        "Make the title keyword-rich without spam, write a persuasive description tailored to buyers on that platform, "
                        "and create an engaging TikTok/Reels promo hook."
                    )

                    response = None
                    for model_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash-lite"]:
                        try:
                            response = client.models.generate_content(
                                model=model_name,
                                contents=[*uploaded_gemini_files, prompt],
                                config=types.GenerateContentConfig(
                                    response_mime_type="application/json",
                                    response_schema=ListingPack
                                )
                            )
                            break  # Worked! Stop trying backup models
                        except Exception as model_err:
                            if "503" in str(model_err) or "429" in str(model_err):
                                continue  # Try the next backup model automatically
                            raise model_err

                    if response is None:
                        raise RuntimeError("All AI models are temporarily busy—please click Generate again in 10 seconds.")


                    for gf in uploaded_gemini_files:
                        client.files.delete(name=gf.name)

                    if not is_vip:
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
    m2.info(f"**AI Visual Scan:** {pack.detected_details}")

    st.subheader("1. SEO Listing Title (Click Copy Icon →)")
    st.code(pack.seo_title, language=None)

    st.subheader("2. Product Description & Highlights")
    full_desc = pack.description + "\n\nKey Highlights:\n" + "\n".join(f"• {b}" for b in pack.bullet_highlights)
    st.code(full_desc, language=None)

    st.subheader("3. Search Tags / Keywords")
    st.code(", ".join(pack.search_tags), language=None)

    st.subheader("4. TikTok / Reels Promo Hook & Caption")
    st.code(pack.tiktok_hook_and_caption, language=None)
