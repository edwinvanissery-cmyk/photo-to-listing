
import os
import time
import tempfile
import base64
import html
import streamlit as st

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai import errors
from supabase import create_client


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
SUPABASE_SECRET_KEY = get_setting("SUPABASE_SECRET_KEY")


st.set_page_config(
    page_title="Photo → Listing | Vantage Studio",
    page_icon="🏷️",
    layout="centered",
    initial_sidebar_state="collapsed"
)



if not all([SUPABASE_URL, SUPABASE_SECRET_KEY]):
    st.error(
        "Supabase is not configured. Add SUPABASE_URL and "
        "SUPABASE_SECRET_KEY to Streamlit Secrets."
    )
    st.stop()

is_logged_in = st.user.is_logged_in
google_user_id = None
google_email = ""

if is_logged_in:
    google_user_id = st.user.get("sub")
    google_email = st.user.get("email", "")
    email_verified = st.user.get("email_verified")
    token_expiry = st.user.get("exp")

    if token_expiry:
        try:
            if int(token_expiry) <= int(time.time()):
                st.logout()
                st.stop()
        except (TypeError, ValueError):
            st.error("Your Google login could not be validated. Please sign in again.")
            if st.button("Sign out"):
                st.logout()
            st.stop()

    if not google_user_id or email_verified is not True:
        st.error("A verified Google account is required. Please sign out and sign in again.")
        if st.button("Sign out"):
            st.logout()
        st.stop()

@st.cache_resource
def get_supabase_client(url: str, secret_key: str):
    return create_client(url, secret_key)

supabase = get_supabase_client(SUPABASE_URL, SUPABASE_SECRET_KEY)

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

    @keyframes loginCardGlow {
        0%, 100% {
            box-shadow: 0 0 0 1px rgba(149, 101, 245, 0.30),
                        0 0 14px rgba(149, 101, 245, 0.10);
            border-color: rgba(149, 101, 245, 0.55);
        }
        50% {
            box-shadow: 0 0 0 1px rgba(149, 101, 245, 0.55),
                        0 0 24px rgba(149, 101, 245, 0.22);
            border-color: rgba(169, 130, 255, 0.90);
        }
    }

    .st-key-google_login_card {
        background: linear-gradient(135deg, rgba(149, 101, 245, 0.10), #1b1a19 58%);
        border: 1px solid rgba(149, 101, 245, 0.60);
        border-radius: 14px;
        padding: 5px 16px 10px 16px;
        animation: loginCardGlow 3.4s ease-in-out infinite;
    }

    .st-key-google_login_card [data-testid="stButton"] button {
        background: linear-gradient(100deg, #7545d6, #9565f5);
        border: 1px solid #a982ff;
        box-shadow: 0 0 12px rgba(149, 101, 245, 0.24);
        font-weight: 750;
    }

    .st-key-google_login_card [data-testid="stButton"] button:hover {
        background: linear-gradient(100deg, #9565f5, #aa83ff);
        box-shadow: 0 0 20px rgba(149, 101, 245, 0.48);
        transform: translateY(-1px);
    }

    [data-testid="stHeader"] {
        background: transparent;
    }

    .block-container {
        max-width: 850px;
        padding-top: 2.5rem;
        padding-bottom: 3rem;
    }

    h1, h2, h3, p, label {
        color: var(--vantage-text);
    }

    .brand-header {
        display: flex;
        align-items: center;
        gap: 11px;
        margin-bottom: 35px;
    }

    .brand-header img {
        width: 38px;
        height: 38px;
        object-fit: contain;
    }

    .brand-name {
        font-size: 17px;
        font-weight: 800;
        letter-spacing: -0.4px;
        color: #f4f1f8;
    }

    .app-heading {
        font-size: 2.15rem;
        font-weight: 800;
        letter-spacing: -1.2px;
        margin-bottom: 7px;
        color: #f4f1f8;
    }

    .app-description {
        color: var(--vantage-muted);
        font-size: 0.92rem;
        line-height: 1.6;
        margin-bottom: 23px;
    }

    @keyframes upgradeGlow {
        0%, 100% {
            box-shadow: 0 0 5px rgba(149, 101, 245, 0.25),
                        0 0 12px rgba(149, 101, 245, 0.12);
        }
        50% {
            box-shadow: 0 0 12px rgba(149, 101, 245, 0.55),
                        0 0 25px rgba(149, 101, 245, 0.25);
        }
    }

    div.st-key-upgrade_entry button {
        background: linear-gradient(100deg, #7545d6, #9565f5);
        border: 1px solid #a982ff;
        color: white;
        font-weight: 750;
        animation: upgradeGlow 2.5s ease-in-out infinite;
        transition: 0.2s ease;
    }

    div.st-key-upgrade_entry button:hover {
        background: linear-gradient(100deg, #9565f5, #aa83ff);
        border-color: #c0a5ff;
        transform: translateY(-2px);
        box-shadow: 0 0 18px rgba(149, 101, 245, 0.65);
    }

    .upgrade-card {
        background: #1b1a19;
        border: 1px solid #35312f;
        border-radius: 14px;
        padding: 22px;
        height: 100%;
    }

    .upgrade-card.pro {
        border-color: #9565f5;
        background: linear-gradient(145deg, #211b30, #1b1a19);
    }

    .upgrade-price {
        font-size: 2rem;
        font-weight: 800;
        color: #f4f1f8;
        margin: 8px 0 15px;
    }

    .upgrade-muted {
        color: #a39da8;
        font-size: 0.88rem;
        line-height: 1.6;
    }

    .stButton > button,
    .stDownloadButton > button {
        background: var(--vantage-purple-dark);
        color: white;
        border: 1px solid var(--vantage-purple-dark);
        border-radius: 9px;
        font-weight: 650;
        transition: 0.2s ease;
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        background: var(--vantage-purple);
        border-color: var(--vantage-purple);
        color: white;
    }

    .stButton > button:focus,
    .stDownloadButton > button:focus {
        box-shadow: 0 0 0 2px rgba(149, 101, 245, 0.35);
        border-color: var(--vantage-purple);
        color: white;
    }

    .stButton > button p,
    .stDownloadButton > button p,
    .stButton > button span,
    .stDownloadButton > button span {
        color: #ffffff !important;
        opacity: 1 !important;
    }

    [data-testid="stFileUploader"] {
        background: var(--vantage-card);
        border: 1px solid #3a343e;
        border-radius: 13px;
        padding: 12px;
    }

    [data-testid="stFileUploaderDropzone"] {
        background: #211f20;
        border: 1px dashed #51445e;
        border-radius: 10px;
    }

    [data-testid="stFileUploaderDropzone"]:hover {
        border-color: var(--vantage-purple);
    }

    [data-testid="stMetric"] {
        background: var(--vantage-card);
        border: 1px solid var(--vantage-border);
        border-radius: 12px;
        padding: 15px 17px;
    }

    [data-testid="stMetricLabel"] {
        color: #aaa1b2;
    }

    [data-testid="stMetricValue"] {
        color: var(--vantage-text);
    }

    .price-card {
        background: var(--vantage-card);
        border: 1px solid var(--vantage-border);
        border-radius: 12px;
        padding: 15px 17px;
        min-height: 105px;
        width: 100%;
        box-sizing: border-box;
    }

    .price-label {
        color: #aaa1b2;
        font-size: 14px;
        margin-bottom: 9px;
    }

    .price-value {
        color: var(--vantage-text);
        font-size: clamp(19px, 2.2vw, 27px);
        font-weight: 600;
        line-height: 1.3;
        overflow-wrap: anywhere;
        white-space: normal;
    }

    [data-testid="stTextArea"] textarea,
    [data-testid="stTextInput"] input {
        background: #211f20;
        color: white;
        border: 1px solid var(--vantage-border);
        border-radius: 8px;
    }

    [data-testid="stSelectbox"] > div > div {
        background: #211f20;
        border-color: var(--vantage-border);
        border-radius: 8px;
    }

    [data-testid="stAlert"] {
        border-radius: 10px;
    }

    [data-testid="stProgressBar"] > div > div {
        background-color: var(--vantage-purple);
    }

    [data-testid="stSidebar"] {
        background: #171514;
    }

    hr {
        border-color: var(--vantage-border);
    }

    @media (max-width: 650px) {
        .block-container {
            padding-top: 1.5rem;
        }

        .app-heading {
            font-size: 1.75rem;
        }

        .brand-header {
            margin-bottom: 27px;
        }
    }
</style>
""", unsafe_allow_html=True)


logo_path = "vantage-studio-v-logo.png"

if os.path.exists(logo_path):
    with open(logo_path, "rb") as logo_file:
        logo_data = base64.b64encode(logo_file.read()).decode()

    st.markdown(f"""
    <div class="brand-header">
        <img src="data:image/png;base64,{logo_data}">
        <span class="brand-name">VANTAGE STUDIO</span>
    </div>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <div class="brand-header">
        <span style="font-size:30px;font-weight:900;color:#9565f5;">V</span>
        <span class="brand-name">VANTAGE STUDIO</span>
    </div>
    """, unsafe_allow_html=True)


if st.query_params.get("page") == "upgrade":

    st.markdown("""
    <div style="text-align:center; margin-top:15px;">
        <div style="color:#9565f5;font-weight:750;letter-spacing:1px;">
            VANTAGE STUDIO
        </div>
        <h1 style="font-size:2.2rem;margin-bottom:5px;">
            Photo → Listing Pro
        </h1>
        <p style="color:#a39da8;">
            Create better listings and streamline your selling workflow.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    free_col, pro_col = st.columns(2, gap="medium")

    with free_col:
        st.markdown("""
        <div class="upgrade-card">
            <h3>Free</h3>
            <div class="upgrade-price">
                $0 <span style="font-size:14px;font-weight:400;">/ month</span>
            </div>
            <p class="upgrade-muted">
                Everything currently available in Photo → Listing.
            </p>
            <hr>
            <p>✓ AI-generated listing titles</p>
            <p>✓ Product descriptions and highlights</p>
            <p>✓ Search tags and keywords</p>
            <p>✓ TikTok and Reels captions</p>
            <p>✓ AI-estimated price ranges</p>
            <p>✓ Up to 4 photos per listing</p>
            <p>✓ Shared hourly generation limit</p>
        </div>
        """, unsafe_allow_html=True)

    with pro_col:
        st.markdown("""
        <div class="upgrade-card pro">
            <div style="color:#b99aff;font-weight:750;font-size:12px;">
                VANTAGE PRO
            </div>
            <h3>Pro</h3>
            <div class="upgrade-price">
                $4.99 <span style="font-size:14px;font-weight:400;">/ month</span>
            </div>
            <p class="upgrade-muted">
                Planned additional tools for more serious listing workflows.
            </p>
            <hr>
            <p>✦ Higher listing generation limits</p>
            <p>✦ Expanded photo processing capacity</p>
            <p>✦ Saved listing history</p>
            <p>✦ Reusable listing preferences</p>
            <p>✦ Additional listing tools</p>
            <div style="margin-top:15px;color:#b99aff;font-size:12px;">
                Planned features — not available yet.
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    st.info(
        "Pro subscriptions are not available yet. "
        "We're preparing the payment system and additional features."
    )

    if st.button("← Back to Photo → Listing", use_container_width=True):
        st.query_params.clear()
        st.rerun()

    st.stop()


if st.button(
    "✦  Explore Photo → Listing Pro",
    key="upgrade_entry",
    use_container_width=True
):
    st.query_params["page"] = "upgrade"
    st.rerun()


DAILY_LIMIT = 2

@st.cache_resource
def get_genai_client(api_key: str):
    return genai.Client(api_key=api_key)


def get_daily_usage():
    response = supabase.rpc(
        "get_google_daily_usage",
        {
            "p_user_id": google_user_id,
            "p_app_id": "photo"
        }
    ).execute()

    result = response.data
    if not result:
        raise RuntimeError("Supabase did not return a usage result.")
    return result[0] if isinstance(result, list) else result


def consume_listing_generation():
    response = supabase.rpc(
        "consume_google_daily_usage",
        {
            "p_user_id": google_user_id,
            "p_app_id": "photo"
        }
    ).execute()

    result = response.data
    if not result:
        raise RuntimeError("Supabase did not return a usage result.")
    return result[0] if isinstance(result, list) else result


if is_logged_in:
    st.sidebar.caption(f"Signed in as {google_email}")
    st.sidebar.button("Sign out", on_click=st.logout, use_container_width=True)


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


st.markdown("""
<div class="app-heading">🏷️ Photo → Listing</div>
<div class="app-description">
Upload 1–4 product photos, optionally specify the exact model,
and generate a marketplace-ready listing and promotional pack.
</div>
""", unsafe_allow_html=True)

if not is_logged_in:
    with st.container(key="google_login_card", border=True):
        st.subheader("Save your daily usage")
        st.caption("Sign in with Google to keep your free daily listing generations connected to your account.")
        if st.button(
            "Continue with Google",
            type="primary",
            use_container_width=True,
            key="photo_google_login"
        ):
            st.login()
        st.caption("You can upload product photos below. Sign-in is required only when you start generating a listing.")


usage_badge = st.empty()


def render_usage_badge():
    if is_vip:
        usage_badge.success(
            "👑 **VIP MODE ACTIVE** — Unlimited listing packs unlocked"
        )
        return

    try:
        usage = get_daily_usage()
        used = int(usage["used"])
        daily_limit = int(usage["daily_limit"])
        remaining = max(0, daily_limit - used)

        usage_badge.info(
            f"⚡ **Free plan:** {used}/{daily_limit} listing generations used today"
        )

        st.progress(
            min(used / daily_limit, 1.0),
            text=f"{remaining} of {daily_limit} daily generations remaining"
        )

        if remaining == 0:
            st.warning("You've reached today's listing generation limit.")

        st.markdown("**⏳ Daily limit resets in**")
        st.components.v1.html(
            """
            <div id="photo-countdown"
                 style="font-family: sans-serif; color: #f4f1f8;
                        font-size: 25px; font-weight: 700;
                        padding: 4px 0 10px 0;">
                00:00:00
            </div>
            <script>
            const target = new Date();
            target.setUTCHours(24, 0, 0, 0);

            function updatePhotoCountdown() {
                const now = new Date();
                const remaining = Math.max(0, target - now);
                const hours = Math.floor(remaining / 3600000);
                const minutes = Math.floor((remaining % 3600000) / 60000);
                const seconds = Math.floor((remaining % 60000) / 1000);
                const el = document.getElementById("photo-countdown");

                if (el) {
                    el.textContent =
                        String(hours).padStart(2, "0") + ":" +
                        String(minutes).padStart(2, "0") + ":" +
                        String(seconds).padStart(2, "0");
                }
            }

            updatePhotoCountdown();
            setInterval(updatePhotoCountdown, 1000);
            </script>
            """,
            height=65
        )

    except Exception:
        usage_badge.warning(
            "Couldn't load your usage information. Please refresh the page."
        )


if is_logged_in:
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

    if st.button(
        "⚡ Generate Sell-Ready Listing Pack",
        type="primary",
        use_container_width=True
    ):

        if not is_logged_in:
            st.warning("Sign in with Google to start generating a listing and save your daily usage.")
            st.login()
            st.stop()

        if not is_vip:
            try:
                usage_result = consume_listing_generation()

                if not usage_result["allowed"]:
                    st.warning(
                        "You've reached today's free listing generation limit. "
                        "Your allowance resets at midnight UTC."
                    )
                    st.rerun()

                render_usage_badge()

            except Exception as e:
                st.error("Couldn't verify your daily usage limit.")
                st.code(str(e))
                st.stop()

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
            font-size: 16px !important;
            line-height: 1.6 !important;
            color: #f4f1f8 !important;
            background-color: #211f20 !important;
            border: 1px solid #51445e !important;
            border-radius: 9px !important;
            padding: 14px !important;
            opacity: 1 !important;
        }

        [data-testid="stTextArea"] textarea:focus {
            border-color: #9565f5 !important;
            box-shadow: 0 0 0 1px #9565f5 !important;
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

    with m1:
        st.markdown(
            f"""
            <div class="price-card">
                <div class="price-label">Estimated Price</div>
                <div class="price-value">
                    {html.escape(str(pack.suggested_price_range))}
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with m2:
        st.info(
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
