
import os
import time
import tempfile
import threading
import streamlit as st

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai import errors


load_dotenv()

try:
    API_KEY = os.getenv("GEMINI_API_KEY") or st.secrets.get("GEMINI_API_KEY")
    VIP_PASSCODE = os.getenv("VIP_PASSCODE") or st.secrets.get("VIP_PASSCODE")
except Exception:
    API_KEY = os.getenv("GEMINI_API_KEY")
    VIP_PASSCODE = os.getenv("VIP_PASSCODE")

st.set_page_config(
    page_title="Photo → E-Commerce Listing Pack",
    page_icon="🏷️",
    layout="centered",
    initial_sidebar_state="collapsed"
)

MAX_HOURLY_LISTINGS = 15


@st.cache_resource
def get_genai_client(api_key: str):
    return genai.Client(api_key=api_key)


@st.cache_resource
def get_global_limiter():
    return {
        "count": 0,
        "reset_time": time.time() + 3600,
        "lock": threading.Lock()
    }


limiter = get_global_limiter()


def reset_limiter_if_needed():
    with limiter["lock"]:
        if time.time() >= limiter["reset_time"]:
            limiter["count"] = 0
            limiter["reset_time"] = time.time() + 3600


reset_limiter_if_needed()


with st.sidebar.expander("Admin Access"):
    vip_code = st.text_input("Passcode", type="password")

is_vip = bool(VIP_PASSCODE and vip_code == VIP_PASSCODE)


class ListingPack(BaseModel):

    seo_title: str = Field(
        description="High-converting, keyword-rich listing title tailored to the chosen platform. Maximum 80 characters."
    )

    suggested_price_range: str = Field(
        description="A realistic estimated price range based on the item's identity, condition, and general market knowledge. Do not claim live marketplace verification."
    )

    pricing_notes: str = Field(
        description="Brief explanation of the estimated pricing, relevant factors, and uncertainty. Explicitly disclose that live marketplace listings were not checked."
    )

    detected_details: str = Field(
        description="Confirmed or likely item name, model, brand, colors, material, and condition. Distinguish uncertain details."
    )

    description: str = Field(
        description="Persuasive, clean product description ready to paste into the listing."
    )

    bullet_highlights: list[str] = Field(
        description="Five punchy feature and benefit bullet points."
    )

    search_tags: list[str] = Field(
        description="Ten high-intent SEO tags or keywords."
    )

    tiktok_hook_and_caption: str = Field(
        description="A scroll-stopping 15-second TikTok/Reels hook plus a short caption with four relevant hashtags."
    )


st.title("🏷️ Photo → Listing & Ad Pack")

st.caption(
    "Upload 1–4 product photos, optionally specify the exact model, "
    "and generate a marketplace-ready listing and promotional pack."
)

usage_badge = st.empty()


def render_usage_badge():

    reset_limiter_if_needed()

    with limiter["lock"]:
        count = limiter["count"]
        reset_time = limiter["reset_time"]

    if is_vip:
        usage_badge.success(
            "👑 **VIP MODE ACTIVE** — Unlimited listing packs unlocked"
        )

    else:
        remaining = max(0, MAX_HOURLY_LISTINGS - count)

        minutes_left = max(
            1,
            int((reset_time - time.time()) // 60) + 1
        )

        if remaining > 0:
            usage_badge.info(
                f"⚡ **Free Community Pool:** "
                f"**{remaining} / {MAX_HOURLY_LISTINGS}** listing packs left "
                f"this hour *(resets in ~{minutes_left} min)*"
            )

        else:
            usage_badge.warning(
                f"⏳ **Hourly Limit Reached:** "
                f"**0 / {MAX_HOURLY_LISTINGS}** packs left "
                f"*(resets in ~{minutes_left} min)*"
            )


render_usage_badge()


col_plat, col_cond = st.columns(2)

with col_plat:
    platform = st.selectbox(
        "Target Marketplace:",
        [
            "eBay",
            "Facebook Marketplace",
            "TikTok Shop",
            "Etsy",
            "Poshmark",
            "Mercari",
            "Shopify / Amazon"
        ]
    )

with col_cond:
    condition = st.selectbox(
        "Item Condition:",
        [
            "Brand New / With Tags",
            "Like New / Open Box",
            "Good (Lightly Used)",
            "Vintage / Pre-Owned"
        ]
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

    if not API_KEY:
        st.error(
            "Missing GEMINI_API_KEY! "
            "Add it to your .env file or Streamlit Secrets."
        )
        st.stop()

    client = get_genai_client(API_KEY)

    reset_limiter_if_needed()

    with limiter["lock"]:
        current_count = limiter["count"]
        reset_time = limiter["reset_time"]

    if not is_vip and current_count >= MAX_HOURLY_LISTINGS:

        minutes_left = max(
            1,
            int((reset_time - time.time()) // 60) + 1
        )

        st.warning(
            f"Hourly free limit reached ({MAX_HOURLY_LISTINGS} packs/hr). "
            f"Resets in ~{minutes_left} min!"
        )

        st.stop()

    if st.button(
        "⚡ Generate Sell-Ready Listing Pack",
        type="primary",
        use_container_width=True
    ):

        uploaded_gemini_files = []
        temp_paths = []

        try:

            with st.spinner(
                "Analyzing product photos & generating your listing pack..."
            ):

                for photo in uploaded_photos:

                    suffix = os.path.splitext(photo.name)[1].lower()

                    mime = {
                        ".jpg": "image/jpeg",
                        ".jpeg": "image/jpeg",
                        ".png": "image/png",
                        ".webp": "image/webp"
                    }.get(suffix)

                    if not mime:
                        raise ValueError(
                            f"Unsupported image format: {suffix}"
                        )

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=suffix
                    ) as tmp:

                        tmp.write(photo.getvalue())
                        temp_paths.append(tmp.name)

                    with open(temp_paths[-1], "rb") as f:

                        gemini_file = client.files.upload(
                            file=f,
                            config={"mime_type": mime}
                        )

                        uploaded_gemini_files.append(gemini_file)


                model_hint = (
                    product_name.strip()
                    or "Not specified — identify carefully from photos"
                )

                notes_hint = extra_notes.strip() or "None"

                prompt = (
                    f"You are an expert reselling and e-commerce "
                    f"listing specialist for {platform}.\n\n"

                    f"USER-PROVIDED PRODUCT / BRAND / MODEL:\n"
                    f"{model_hint}\n\n"

                    f"Treat the user's supplied product identity as "
                    f"authoritative when provided. Check it against "
                    f"the photos and do not substitute a different "
                    f"product model based on superficial resemblance.\n\n"

                    f"ITEM CONDITION: {condition}\n\n"

                    f"ADDITIONAL SELLER NOTES: {notes_hint}\n\n"

                    f"Analyze the uploaded photos carefully.\n\n"

                    f"IMPORTANT PRICING INSTRUCTIONS:\n"
                    f"You do NOT have live marketplace search available. "
                    f"Do not claim that you checked current listings, "
                    f"completed sales, or live marketplace comparisons. "
                    f"Provide a reasonable approximate price estimate "
                    f"using your general product and market knowledge. "
                    f"Clearly disclose that the estimate is unverified "
                    f"and may differ from current marketplace prices. "
                    f"If the exact product cannot be identified "
                    f"confidently, communicate that uncertainty.\n\n"

                    f"Generate a high-converting listing tailored to "
                    f"{platform} buyers.\n\n"

                    f"Create:\n"
                    f"1. An SEO-optimized title (maximum 80 characters).\n"
                    f"2. A realistic estimated price range.\n"
                    f"3. Honest pricing notes explaining uncertainty.\n"
                    f"4. Accurate product identification and details.\n"
                    f"5. A persuasive product description.\n"
                    f"6. Five useful bullet highlights.\n"
                    f"7. Ten relevant search tags.\n"
                    f"8. A 15-second TikTok/Reels promotional hook "
                    f"and caption with four hashtags.\n\n"

                    f"Never invent product specifications, authenticity, "
                    f"or included accessories that cannot be established "
                    f"from the photos or seller notes."
                )



                response = None
                quota_hit = False
                last_api_error = None

                models = [
                    "gemini-3.5-flash-lite",
                    "gemini-3.5-flash"
                ]

                for model_name in models:
                    for attempt in range(3):
                        try:
                            response = client.models.generate_content(
                                model=model_name,
                                contents=[
                                    *uploaded_gemini_files,
                                    prompt
                                ],
                                config=types.GenerateContentConfig(
                                    response_mime_type="application/json",
                                    response_schema=ListingPack
                                )
                            )

                            if response and response.parsed:
                                break

                        except errors.APIError as api_err:
                            last_api_error = api_err

                            if api_err.code == 429:
                                quota_hit = True
                                break

                            if api_err.code in (500, 503, 504):
                                if attempt < 2:
                                    time.sleep(2 ** (attempt + 1))
                                    continue
                                break

                            raise

                    if response and response.parsed:
                        break

                    response = None


                if response is None or response.parsed is None:

                    if quota_hit:

                        raise RuntimeError(
                            "Gemini returned HTTP 429 RESOURCE_EXHAUSTED "
                            "for both generation attempts.\n\n"
                            f"Last API error: {last_api_error}"
                        )

                    if last_api_error:

                        raise RuntimeError(
                            f"Gemini API error: {last_api_error}"
                        )

                    raise RuntimeError(
                        "Gemini could not generate a valid structured "
                        "listing after trying both models."
                    )


                st.session_state["listing_pack"] = response.parsed


                if not is_vip:

                    with limiter["lock"]:
                        limiter["count"] += 1

                render_usage_badge()

                st.rerun()


        except Exception as e:

            st.error(
                f"Something went wrong: {type(e).__name__}"
            )

            st.code(str(e))


        finally:

            for gf in uploaded_gemini_files:

                try:
                    client.files.delete(name=gf.name)

                except Exception:
                    pass


            for p in temp_paths:

                try:

                    if os.path.exists(p):
                        os.remove(p)

                except Exception:
                    pass


if "listing_pack" in st.session_state:

    pack = st.session_state["listing_pack"]

    def output_height(text, chars_per_line=78):
        lines = sum(
            max(1, (len(line) + chars_per_line - 1) // chars_per_line)
            for line in text.splitlines()
        )
        return max(90, min(650, lines * 30 + 35))

    st.markdown("""
        <style>
        [data-testid="stTextArea"] textarea {
            font-size: 17px !important;
            line-height: 1.6 !important;
            color: #ffffff !important;
            background-color: #242220 !important;
            border: 1px solid #55504b !important;
            padding: 14px !important;
            opacity: 1 !important;
        }
        </style>
    """, unsafe_allow_html=True)

    st.divider()

    st.subheader("Your Listing Pack")

    st.caption(
        "Pricing is an AI-generated estimate, not a live-verified "
        "marketplace comparison. Check current listings before pricing."
    )

    m1, m2 = st.columns([1, 2])

    m1.metric(
        "Estimated Price",
        pack.suggested_price_range
    )

    m2.info(
        f"**Confirmed Item:** {pack.detected_details}\n\n"
        f"**Pricing Notes:** {pack.pricing_notes}"
    )

    st.subheader("1. SEO Listing Title")

    st.text_area(
        "SEO Title",
        value=pack.seo_title,
        height=output_height(pack.seo_title),
        label_visibility="collapsed"
    )

    st.subheader("2. Product Description & Highlights")

    full_desc = (
        pack.description
        + "\n\nKey Highlights:\n"
        + "\n".join(f"• {b}" for b in pack.bullet_highlights)
    )

    st.text_area(
        "Product Description",
        value=full_desc,
        height=output_height(full_desc),
        label_visibility="collapsed"
    )

    st.subheader("3. Search Tags / Keywords")

    tags_text = ", ".join(pack.search_tags)

    st.text_area(
        "Search Tags",
        value=tags_text,
        height=output_height(tags_text),
        label_visibility="collapsed"
    )

    st.subheader("4. TikTok / Reels Promo Hook & Caption")

    st.text_area(
        "TikTok Caption",
        value=pack.tiktok_hook_and_caption,
        height=output_height(pack.tiktok_hook_and_caption),
        label_visibility="collapsed"
    )
