import os
import time
import tempfile
import base64
import html
from datetime import datetime, timezone

import streamlit as st
import stripe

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


def setting_is_enabled(value):
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


API_KEY = get_setting("GEMINI_API_KEY")
VIP_PASSCODE = get_setting("VIP_PASSCODE")
SUPABASE_URL = get_setting("SUPABASE_URL")
SUPABASE_SECRET_KEY = get_setting("SUPABASE_SECRET_KEY")

STRIPE_SECRET_KEY = get_setting("STRIPE_SECRET_KEY")
STRIPE_CHECKOUT_ENABLED = setting_is_enabled(
    get_setting("STRIPE_CHECKOUT_ENABLED")
)
STRIPE_PRICE_ID = "price_1Us9miCS5OZJaAiAX5VStAAE"

APP_URL = "https://photo-to-listing.streamlit.app/"
APP_ID = "photo"

FREE_DAILY_LIMIT = 2
PRO_DAILY_LIMIT = 30
MAX_PHOTOS_PER_LISTING = 4

stripe.api_key = STRIPE_SECRET_KEY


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


@st.cache_resource
def get_supabase_client(url: str, secret_key: str):
    return create_client(url, secret_key)


try:
    supabase = get_supabase_client(SUPABASE_URL, SUPABASE_SECRET_KEY)
except Exception as error:
    st.error(
        "Could not connect to Supabase: "
        f"{type(error).__name__}: {str(error)[:250]}"
    )
    st.stop()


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

    .subscription-note {
        color: #928b99;
        font-size: 0.76rem;
        line-height: 1.5;
        text-align: center;
        margin-top: 10px;
        margin-bottom: 12px;
    }

    .pro-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(149, 101, 245, 0.13);
        border: 1px solid rgba(149, 101, 245, 0.55);
        color: #c5aaff;
        border-radius: 999px;
        padding: 7px 12px;
        font-size: 0.78rem;
        font-weight: 750;
        letter-spacing: 0.35px;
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

    [data-testid="stLinkButton"] a,
    [data-testid="stLinkButton"] a *,
    [data-testid="stLinkButton"] a p,
    [data-testid="stLinkButton"] a span {
        color: #ffffff !important;
        opacity: 1 !important;
        filter: none !important;
        font-weight: 700 !important;
    }

    [data-testid="stLinkButton"] a {
        background: #7545d6 !important;
        border-color: #7545d6 !important;
    }

    [data-testid="stLinkButton"] a:hover {
        background: #9565f5 !important;
        border-color: #9565f5 !important;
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

    .st-key-google_login_card [data-testid="stVerticalBlockBorderWrapper"] {
        border: none !important;
        background: transparent !important;
    }

    @media (prefers-reduced-motion: reduce) {
        .st-key-google_login_card,
        div.st-key-upgrade_entry button {
            animation: none;
        }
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


def get_google_user_id():
    if not st.user.is_logged_in:
        return None

    try:
        expires_at = int(st.user.get("exp", 0))

        if expires_at and expires_at <= int(time.time()):
            st.logout()
            return None

        if st.user.get("email_verified") is not True:
            return None

        subject = st.user.get("sub")
        return str(subject) if subject else None

    except Exception:
        return None


google_user_id = get_google_user_id()
is_authenticated = google_user_id is not None
google_email = st.user.get("email", "") if is_authenticated else ""


def get_daily_usage(user_id):
    response = supabase.rpc(
        "get_google_daily_usage",
        {"p_user_id": user_id, "p_app_id": APP_ID}
    ).execute()

    result = response.data
    if not result:
        raise RuntimeError("Supabase did not return a usage result.")

    return result[0] if isinstance(result, list) else result


def consume_listing_generation(user_id):
    response = supabase.rpc(
        "consume_google_daily_usage",
        {"p_user_id": user_id, "p_app_id": APP_ID}
    ).execute()

    result = response.data
    if not result:
        raise RuntimeError("Supabase did not return a usage result.")

    return result[0] if isinstance(result, list) else result


def stripe_object_to_dict(value):
    if isinstance(value, dict):
        return value

    if hasattr(value, "to_dict_recursive"):
        converted = value.to_dict_recursive()
        if isinstance(converted, dict):
            return converted

    if hasattr(value, "to_dict"):
        converted = value.to_dict()
        if isinstance(converted, dict):
            return converted

    if hasattr(value, "__dict__"):
        return dict(vars(value))

    return {}


def stripe_period_end(subscription):
    subscription = stripe_object_to_dict(subscription)
    timestamps = []

    legacy_end = subscription.get("current_period_end")
    if legacy_end:
        try:
            timestamps.append(int(legacy_end))
        except (TypeError, ValueError, OverflowError):
            pass

    items = stripe_object_to_dict(subscription.get("items") or {})
    for item_value in items.get("data") or []:
        item = stripe_object_to_dict(item_value)
        item_end = item.get("current_period_end")
        if item_end:
            try:
                timestamps.append(int(item_end))
            except (TypeError, ValueError, OverflowError):
                pass

    if not timestamps:
        return None

    try:
        return datetime.fromtimestamp(
            max(timestamps),
            tz=timezone.utc
        ).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def read_entitlement_record(user_id):
    response = (
        supabase.table("google_app_entitlements")
        .select(
            "user_id, app_id, stripe_customer_id, stripe_subscription_id, "
            "stripe_price_id, subscription_status, current_period_end"
        )
        .eq("user_id", user_id)
        .eq("app_id", APP_ID)
        .limit(1)
        .execute()
    )

    rows = response.data or []
    return rows[0] if rows else None


def get_pro_entitlement(user_id):
    entitlement = read_entitlement_record(user_id)

    if not entitlement:
        return None

    status = (entitlement.get("subscription_status") or "").lower()
    if status not in ("active", "trialing"):
        return None

    if entitlement.get("stripe_price_id") != STRIPE_PRICE_ID:
        return None

    period_end = entitlement.get("current_period_end")
    if period_end:
        try:
            if isinstance(period_end, datetime):
                end_date = period_end
            else:
                end_date = datetime.fromisoformat(
                    str(period_end).replace("Z", "+00:00")
                )

            if end_date.tzinfo is None:
                end_date = end_date.replace(tzinfo=timezone.utc)

            if end_date <= datetime.now(timezone.utc):
                return None

        except (ValueError, TypeError, AttributeError, OverflowError):
            return None

    return entitlement


def sync_checkout_session(session_id, signed_in_user_id):
    """Verify a completed Photo Pro Checkout Session and save its entitlement."""
    if not STRIPE_SECRET_KEY:
        raise RuntimeError("Stripe is not configured in Streamlit Secrets.")

    stripe.api_key = STRIPE_SECRET_KEY

    session_object = stripe.checkout.Session.retrieve(
        session_id,
        expand=["subscription", "line_items"]
    )
    session = stripe_object_to_dict(session_object)
    session_metadata = session.get("metadata") or {}

    if session.get("mode") != "subscription":
        raise ValueError("This Checkout Session is not a subscription.")

    if session.get("status") != "complete":
        raise ValueError(
            f"Stripe Checkout Session status is {session.get('status')!r}, not complete."
        )

    if session.get("client_reference_id") != signed_in_user_id:
        raise PermissionError(
            "This purchase belongs to a different Google account. "
            "Sign in with the same Google account used before checkout."
        )

    if session_metadata.get("user_id") != signed_in_user_id:
        raise PermissionError(
            "The Checkout Session metadata does not match the signed-in Google account."
        )

    if session_metadata.get("app_id") != APP_ID:
        raise ValueError(
            f"The Checkout Session app_id is {session_metadata.get('app_id')!r}; "
            f"Photo → Listing requires {APP_ID!r}."
        )

    subscription_value = session.get("subscription")
    if not subscription_value:
        raise ValueError(
            "Stripe marked Checkout complete but did not attach a subscription."
        )

    if isinstance(subscription_value, dict):
        subscription_id = subscription_value.get("id")
    else:
        subscription_id = str(subscription_value)

    if not subscription_id:
        raise ValueError("Stripe did not return a subscription ID.")

    subscription_object = stripe.Subscription.retrieve(
        subscription_id,
        expand=["items.data.price"]
    )
    subscription = stripe_object_to_dict(subscription_object)
    subscription_metadata = subscription.get("metadata") or {}

    if subscription_metadata.get("user_id") != signed_in_user_id:
        raise PermissionError(
            "The Stripe subscription metadata does not match the signed-in Google account."
        )

    if subscription_metadata.get("app_id") != APP_ID:
        raise ValueError(
            f"The Stripe subscription app_id is {subscription_metadata.get('app_id')!r}; "
            f"Photo → Listing requires {APP_ID!r}."
        )

    subscription_items = stripe_object_to_dict(
        subscription.get("items") or {}
    ).get("data") or []

    actual_price_ids = []
    for item_value in subscription_items:
        item = stripe_object_to_dict(item_value)
        price_value = item.get("price") or {}

        if isinstance(price_value, str):
            price_id = price_value
        else:
            price_id = stripe_object_to_dict(price_value).get("id")

        if price_id:
            actual_price_ids.append(price_id)

    if STRIPE_PRICE_ID not in actual_price_ids:
        raise ValueError(
            "The Stripe subscription does not contain the Photo → Listing Pro price. "
            f"Expected {STRIPE_PRICE_ID}; received "
            f"{actual_price_ids or 'no subscription items'}."
        )

    subscription_status = (subscription.get("status") or "").lower()
    if subscription_status not in ("active", "trialing"):
        raise ValueError(
            f"Stripe subscription status is {subscription_status!r}, "
            "not active or trialing."
        )

    customer_value = subscription.get("customer")
    if isinstance(customer_value, dict):
        customer_id = customer_value.get("id")
    else:
        customer_id = customer_value

    entitlement = {
        "user_id": signed_in_user_id,
        "app_id": APP_ID,
        "stripe_customer_id": customer_id,
        "stripe_subscription_id": subscription_id,
        "stripe_price_id": STRIPE_PRICE_ID,
        "subscription_status": subscription_status,
        "current_period_end": stripe_period_end(subscription),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }

    supabase.table("google_app_entitlements").upsert(
        entitlement,
        on_conflict="user_id,app_id"
    ).execute()

    saved_entitlement = get_pro_entitlement(signed_in_user_id)
    if not saved_entitlement:
        raw_record = read_entitlement_record(signed_in_user_id)

        if not raw_record:
            raise RuntimeError(
                "Stripe verified the subscription, but Supabase has no "
                "google_app_entitlements row for this Google account with "
                "app_id='photo'. Check the Supabase project and service-role secret."
            )

        raise RuntimeError(
            "Stripe verified the subscription, but the saved Supabase entitlement "
            f"is not active. Supabase returned status="
            f"{raw_record.get('subscription_status')!r}, "
            f"current_period_end={raw_record.get('current_period_end')!r}, "
            f"app_id={raw_record.get('app_id')!r}."
        )

    if saved_entitlement.get("stripe_subscription_id") != subscription_id:
        raise RuntimeError(
            "Supabase returned an active Photo entitlement, but its subscription "
            "ID does not match the Checkout Session just verified."
        )

    if saved_entitlement.get("stripe_price_id") != STRIPE_PRICE_ID:
        raise RuntimeError(
            "Supabase saved an entitlement with a different Photo Pro price ID."
        )

    return saved_entitlement


def create_checkout_session(user_id, email):
    if not STRIPE_SECRET_KEY:
        raise RuntimeError("Stripe is not configured in Streamlit Secrets.")

    stripe.api_key = STRIPE_SECRET_KEY

    checkout_parameters = {
        "mode": "subscription",
        "allow_promotion_codes": True,
        "line_items": [
            {
                "price": STRIPE_PRICE_ID,
                "quantity": 1
            }
        ],
        "client_reference_id": user_id,
        "metadata": {
            "user_id": user_id,
            "app_id": APP_ID
        },
        "subscription_data": {
            "metadata": {
                "user_id": user_id,
                "app_id": APP_ID
            }
        },
        "success_url": (
            APP_URL
            + "?payment=success&session_id={CHECKOUT_SESSION_ID}"
        ),
        "cancel_url": APP_URL + "?page=upgrade&payment=cancelled"
    }

    if email:
        checkout_parameters["customer_email"] = email

    session = stripe.checkout.Session.create(**checkout_parameters)
    checkout_url = getattr(session, "url", None)

    if not checkout_url:
        checkout_url = stripe_object_to_dict(session).get("url")

    if not checkout_url:
        raise RuntimeError("Stripe did not return a Checkout URL.")

    return checkout_url


def get_checkout_url_for_user(user_id, email):
    checkout_url = st.session_state.get("photo_checkout_url")
    checkout_user = st.session_state.get("photo_checkout_user")
    checkout_created_at = st.session_state.get(
        "photo_checkout_created_at",
        0
    )

    expired = (
        not checkout_created_at
        or time.time() - checkout_created_at >= 23 * 60 * 60
    )

    if checkout_user != user_id or expired:
        st.session_state.pop("photo_checkout_url", None)
        st.session_state.pop("photo_checkout_user", None)
        st.session_state.pop("photo_checkout_created_at", None)
        checkout_url = None

    if not checkout_url:
        checkout_url = create_checkout_session(user_id, email)
        st.session_state["photo_checkout_url"] = checkout_url
        st.session_state["photo_checkout_user"] = user_id
        st.session_state["photo_checkout_created_at"] = time.time()

    return checkout_url


def create_customer_portal_url(customer_id):
    if not STRIPE_SECRET_KEY:
        raise RuntimeError("Stripe is not configured in Streamlit Secrets.")

    stripe.api_key = STRIPE_SECRET_KEY
    portal_session = stripe.billing_portal.Session.create(
        customer=customer_id,
        return_url=APP_URL
    )

    portal_url = getattr(portal_session, "url", None)
    if not portal_url:
        portal_url = stripe_object_to_dict(portal_session).get("url")

    if not portal_url:
        raise RuntimeError("Stripe did not return a subscription management URL.")

    return portal_url


pro_entitlement = None
is_pro = False

if is_authenticated:
    try:
        pro_entitlement = get_pro_entitlement(google_user_id)
        is_pro = bool(pro_entitlement)
    except Exception as error:
        st.error(
            "Couldn't verify your subscription status: "
            f"{type(error).__name__}: {str(error)[:240]}"
        )
        st.stop()


payment_status = st.query_params.get("payment")
checkout_session_id = st.query_params.get("session_id")

if checkout_session_id:
    st.session_state["photo_checkout_return_session_id"] = checkout_session_id
elif payment_status == "success":
    checkout_session_id = (
        st.session_state.get("photo_checkout_return_session_id")
        or st.session_state.get("photo_checkout_synced_session")
    )

payment_sync_error = None

if payment_status == "success":
    st.session_state.pop("photo_checkout_url", None)
    st.session_state.pop("photo_checkout_user", None)
    st.session_state.pop("photo_checkout_created_at", None)

    if is_authenticated and checkout_session_id:
        try:
            sync_checkout_session(checkout_session_id, google_user_id)
        except Exception as error:
            payment_sync_error = (
                f"{type(error).__name__}: {str(error)[:500]}"
            )

    if is_authenticated:
        try:
            pro_entitlement = get_pro_entitlement(google_user_id)
            is_pro = bool(pro_entitlement)
        except Exception as error:
            payment_sync_error = payment_sync_error or (
                f"{type(error).__name__}: {str(error)[:500]}"
            )
            is_pro = False

    if is_pro:
        st.query_params.pop("session_id", None)
        st.query_params.pop("payment", None)
        st.session_state.pop("photo_checkout_return_session_id", None)
        st.session_state.pop("photo_checkout_synced_session", None)

    elif not is_authenticated:
        st.info(
            "Your checkout is complete. Sign in with the same Google "
            "account used before checkout to verify and activate Pro."
        )

    elif payment_sync_error:
        st.error(
            "Stripe checkout returned, but Photo → Listing Pro could not be confirmed: "
            + payment_sync_error
        )
        st.caption(
            "Do not purchase again. This message shows why the existing "
            "subscription could not be verified or saved."
        )

    elif not checkout_session_id:
        st.warning(
            "Stripe returned successfully, but the Checkout Session ID is "
            "missing and no active Photo Pro entitlement was found. The "
            "subscription may still be recoverable through the Stripe webhook. "
            "Do not purchase again."
        )

    else:
        st.warning(
            "Stripe returned the Checkout Session, but Supabase does not "
            "currently show an active Photo Pro entitlement. Refresh this "
            "page once to retry verification; do not purchase again."
        )

elif payment_status == "cancelled":
    st.session_state.pop("photo_checkout_url", None)
    st.session_state.pop("photo_checkout_user", None)
    st.session_state.pop("photo_checkout_created_at", None)
    st.session_state.pop("photo_checkout_return_session_id", None)
    st.session_state.pop("photo_checkout_synced_session", None)
    st.info("Checkout was cancelled. No subscription was started.")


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
            More daily listing generations for your selling workflow.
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
                Everything you need to create product listings from photos.
            </p>
            <hr>
            <p>✓ 2 listing generations per day</p>
            <p>✓ Up to 4 photos per listing</p>
            <p>✓ AI-generated titles and descriptions</p>
            <p>✓ Product highlights and search tags</p>
            <p>✓ TikTok and Reels captions</p>
            <p>✓ AI-estimated price ranges</p>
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
                More room to create listings throughout the day.
            </p>
            <hr>
            <p>✦ Everything in Free</p>
            <p>✦ 30 listing generations per day</p>
            <p>✦ All current listing tools and outputs</p>
            <p>✦ Monthly subscription</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("""
    <div class="subscription-note">
        Renews monthly until canceled. Cancel anytime; access continues
        through the end of your billing period. Refunds are subject to
        our refund policy and applicable law.
    </div>
    """, unsafe_allow_html=True)

    if is_pro and pro_entitlement:
        st.markdown("""
        <div style="
            background:linear-gradient(115deg,rgba(117,69,214,.17),rgba(27,26,25,.98) 75%);
            border:1px solid rgba(149,101,245,.48);
            border-radius:12px;
            padding:15px 17px;
            margin:10px 0 12px;
        ">
            <div style="color:#c5aaff;font-weight:800;letter-spacing:.8px;font-size:.78rem;">
                ✦ PRO ACTIVE
            </div>
            <div style="color:#f4f1f8;font-weight:700;margin-top:5px;">
                You're all set.
            </div>
            <div style="color:#b8afc4;font-size:.85rem;margin-top:5px;">
                Your Photo → Listing Pro subscription is active.
            </div>
        </div>
        """, unsafe_allow_html=True)

        try:
            portal_url = create_customer_portal_url(
                pro_entitlement["stripe_customer_id"]
            )
            st.link_button(
                "Manage Subscription",
                portal_url,
                use_container_width=True
            )
        except Exception as error:
            st.error(
                "Couldn't prepare subscription management: "
                f"{type(error).__name__}: {str(error)[:200]}"
            )

    elif not is_authenticated:
        st.info("Sign in with Google before subscribing.")
        st.button(
            "Continue with Google",
            type="primary",
            use_container_width=True,
            on_click=st.login
        )

    elif not STRIPE_CHECKOUT_ENABLED:
        st.info(
            "Pro checkout is not enabled yet. Set STRIPE_CHECKOUT_ENABLED "
            "to true in this app's Streamlit Secrets when you're ready."
        )

    elif not STRIPE_SECRET_KEY:
        st.error("Stripe is not configured. Please try again later.")

    elif payment_status == "success":
        st.info(
            "We're verifying your Stripe subscription. Pro will activate "
            "after Stripe confirms the matching Google account and product."
        )

    else:
        try:
            checkout_url = get_checkout_url_for_user(
                google_user_id,
                google_email
            )
            st.link_button(
                "Upgrade to Photo → Listing Pro — $4.99/month",
                checkout_url,
                type="primary",
                use_container_width=True
            )
        except Exception as error:
            st.error(
                "Couldn't prepare Stripe Checkout. "
                f"{type(error).__name__}: {str(error)[:220]}"
            )

    if st.button("← Back to Photo → Listing", use_container_width=True):
        st.query_params.clear()
        st.session_state.pop("photo_checkout_url", None)
        st.session_state.pop("photo_checkout_user", None)
        st.session_state.pop("photo_checkout_created_at", None)
        st.rerun()

    st.stop()


with st.sidebar:
    if is_pro:
        st.markdown(
            '<div class="pro-badge">✦ PRO ACTIVE</div>',
            unsafe_allow_html=True
        )
    else:
        if st.button(
            "✦ Explore Photo → Listing Pro",
            use_container_width=True
        ):
            st.query_params["page"] = "upgrade"
            st.rerun()

    st.divider()

    if is_authenticated:
        st.caption(f"Signed in as {google_email}")
        if st.button("Sign out", use_container_width=True):
            st.logout()

    with st.expander("Admin Access"):
        vip_code = st.text_input("Passcode", type="password")


is_vip = bool(VIP_PASSCODE and st.session_state.get("vip_passcode", "") == VIP_PASSCODE)
if "vip_code" in locals():
    is_vip = bool(VIP_PASSCODE and vip_code == VIP_PASSCODE)


@st.cache_resource
def get_genai_client(api_key: str):
    return genai.Client(api_key=api_key)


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


if not is_pro:
    if st.button(
        "✦  Explore Photo → Listing Pro",
        key="upgrade_entry",
        use_container_width=True
    ):
        st.query_params["page"] = "upgrade"
        st.rerun()


if not is_authenticated and not is_vip:
    with st.container(key="google_login_card", border=True):
        st.subheader("Save your daily usage")
        st.caption(
            "Sign in with Google to keep your daily listing generations "
            "connected to your account."
        )
        st.button(
            "Continue with Google",
            type="primary",
            use_container_width=True,
            key="photo_google_login",
            on_click=st.login
        )
        st.caption(
            "You can upload product photos below. Sign-in is required "
            "only when you start generating a listing."
        )


if is_vip:
    st.success("👑 **VIP MODE ACTIVE** — Unlimited listing packs unlocked")

elif is_authenticated:
    try:
        usage = get_daily_usage(google_user_id)
        used = int(usage["used"])
        daily_limit = int(usage["daily_limit"])
        remaining = max(0, daily_limit - used)

        if is_pro:
            portal_url = None
            portal_error = None
            if pro_entitlement and pro_entitlement.get("stripe_customer_id"):
                try:
                    portal_url = create_customer_portal_url(
                        pro_entitlement["stripe_customer_id"]
                    )
                except Exception as error:
                    portal_error = f"{type(error).__name__}: {str(error)[:180]}"

            right_action = (
                f'<a class="manage-subscription" href="{html.escape(portal_url, quote=True)}" '
                'target="_blank" rel="noopener noreferrer">Manage Subscription</a>'
                if portal_url else
                '<span class="manage-subscription-disabled">Manage Subscription unavailable</span>'
            )

            st.components.v1.html(
                f"""
                <style>
                    * {{ box-sizing: border-box; }}
                    html, body {{
                        margin: 0;
                        padding: 0;
                        background: transparent;
                        font-family: sans-serif;
                    }}
                    .photo-pro-card {{
                        width: 100%;
                        display: flex;
                        justify-content: space-between;
                        align-items: center;
                        gap: 20px;
                        background: linear-gradient(
                            115deg,
                            rgba(117, 69, 214, 0.17),
                            rgba(27, 26, 25, 0.98) 75%
                        );
                        border: 1px solid rgba(149, 101, 245, 0.48);
                        border-radius: 12px;
                        padding: 16px 18px;
                        color: #f4f1f8;
                    }}
                    .photo-pro-left {{
                        display: flex;
                        flex-direction: column;
                        align-items: flex-start;
                        justify-content: center;
                        min-width: 0;
                        flex: 1;
                    }}
                    .photo-pro-title {{
                        color: #c5aaff;
                        font-size: 0.78rem;
                        font-weight: 800;
                        letter-spacing: 0.8px;
                        line-height: 1.3;
                    }}
                    .photo-pro-usage {{
                        color: #f4f1f8;
                        font-size: 1.08rem;
                        font-weight: 750;
                        line-height: 1.35;
                        margin-top: 5px;
                    }}
                    .photo-pro-subtitle {{
                        color: #b8afc4;
                        font-size: 0.78rem;
                        line-height: 1.4;
                        margin-top: 4px;
                    }}
                    .photo-pro-right {{
                        display: flex;
                        flex-direction: column;
                        align-items: flex-end;
                        justify-content: center;
                        gap: 8px;
                        flex-shrink: 0;
                    }}
                    .manage-subscription {{
                        display: inline-flex;
                        align-items: center;
                        justify-content: center;
                        white-space: nowrap;
                        text-decoration: none;
                        background: #211f20;
                        border: 1px solid #49434d;
                        border-radius: 999px;
                        color: #c8bdd5;
                        padding: 7px 12px;
                        font-size: 0.75rem;
                        font-weight: 650;
                        line-height: 1.2;
                        transition: 0.2s ease;
                    }}
                    .manage-subscription:hover {{
                        background: #29252d;
                        border-color: #655875;
                        color: #e0d6ed;
                    }}
                    .manage-subscription-disabled {{
                        display: inline-flex;
                        white-space: nowrap;
                        background: #211f20;
                        border: 1px solid #49434d;
                        border-radius: 999px;
                        color: #827a88;
                        padding: 7px 12px;
                        font-size: 0.72rem;
                    }}
                    .photo-pro-reset-note {{
                        color: #a39da8;
                        font-size: 0.69rem;
                        line-height: 1.3;
                        white-space: nowrap;
                        text-align: right;
                    }}
                    #photo-pro-countdown {{
                        color: #d7c4ff;
                        font-weight: 700;
                        font-variant-numeric: tabular-nums;
                        letter-spacing: 0.2px;
                    }}
                    @media (max-width: 560px) {{
                        .photo-pro-card {{
                            gap: 10px;
                            padding: 14px 12px;
                        }}
                        .photo-pro-title {{ font-size: 0.69rem; }}
                        .photo-pro-usage {{ font-size: 0.92rem; }}
                        .photo-pro-subtitle {{ font-size: 0.68rem; }}
                        .photo-pro-right {{ gap: 7px; }}
                        .manage-subscription,
                        .manage-subscription-disabled {{
                            padding: 6px 9px;
                            font-size: 0.67rem;
                        }}
                        .photo-pro-reset-note {{ font-size: 0.59rem; }}
                    }}
                </style>

                <div class="photo-pro-card">
                    <div class="photo-pro-left">
                        <div class="photo-pro-title">✦ PHOTO → LISTING PRO ACTIVE</div>
                        <div class="photo-pro-usage">
                            {used} / {daily_limit} generations used today
                        </div>
                        <div class="photo-pro-subtitle">
                            {remaining} daily generations remaining ·
                            Up to {MAX_PHOTOS_PER_LISTING} photos per listing
                        </div>
                    </div>
                    <div class="photo-pro-right">
                        {right_action}
                        <div class="photo-pro-reset-note">
                            Resets in <span id="photo-pro-countdown">--:--:--</span>
                            · Midnight UTC
                        </div>
                    </div>
                </div>

                <script>
                    function updatePhotoProCountdown() {{
                        const now = new Date();
                        const reset = new Date(Date.UTC(
                            now.getUTCFullYear(),
                            now.getUTCMonth(),
                            now.getUTCDate() + 1,
                            0, 0, 0
                        ));
                        let seconds = Math.max(0, Math.floor((reset - now) / 1000));
                        const hours = Math.floor(seconds / 3600);
                        seconds %= 3600;
                        const minutes = Math.floor(seconds / 60);
                        seconds %= 60;
                        const countdown = document.getElementById("photo-pro-countdown");
                        if (countdown) {{
                            countdown.textContent =
                                String(hours).padStart(2, "0") + ":" +
                                String(minutes).padStart(2, "0") + ":" +
                                String(seconds).padStart(2, "0");
                        }}
                    }}
                    updatePhotoProCountdown();
                    setInterval(updatePhotoProCountdown, 1000);
                </script>
                """,
                height=118,
                scrolling=False
            )

            if portal_error:
                st.caption(f"Subscription portal unavailable: {portal_error}")

        else:
            st.info(
                f"⚡ **Free plan:** {used}/{daily_limit} listing generations used today"
            )
            st.progress(
                min(used / daily_limit, 1.0) if daily_limit else 0,
                text=f"{remaining} of {daily_limit} daily generations remaining"
            )

            if remaining == 0:
                st.warning("You've reached today's listing generation limit.")

            st.markdown("**⏳ Daily limit resets in**")
            st.components.v1.html(
                """
                <div style="
                    color:#f4f1f8;
                    font-family:sans-serif;
                    font-size:25px;
                    font-weight:700;
                    letter-spacing:1px;
                    padding:4px 0 8px 0;
                ">
                    <span id="photo-free-countdown">00:00:00</span>
                </div>
                <div style="color:#a39da8;font-family:sans-serif;font-size:12px;">
                    Resets at midnight UTC
                </div>
                <script>
                    function updatePhotoFreeCountdown() {
                        const now = new Date();
                        const target = new Date(Date.UTC(
                            now.getUTCFullYear(),
                            now.getUTCMonth(),
                            now.getUTCDate() + 1,
                            0, 0, 0
                        ));
                        const remaining = Math.max(0, target - now);
                        const hours = Math.floor(remaining / 3600000);
                        const minutes = Math.floor((remaining % 3600000) / 60000);
                        const seconds = Math.floor((remaining % 60000) / 1000);
                        const el = document.getElementById("photo-free-countdown");
                        if (el) {
                            el.textContent =
                                String(hours).padStart(2, "0") + ":" +
                                String(minutes).padStart(2, "0") + ":" +
                                String(seconds).padStart(2, "0");
                        }
                    }
                    updatePhotoFreeCountdown();
                    setInterval(updatePhotoFreeCountdown, 1000);
                </script>
                """,
                height=65
            )

    except Exception as error:
        st.warning(
            "Couldn't load your usage information. "
            f"Supabase returned {type(error).__name__}: {str(error)[:180]}"
        )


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
    if len(uploaded_photos) > MAX_PHOTOS_PER_LISTING:
        st.warning(f"Please upload up to {MAX_PHOTOS_PER_LISTING} photos per item.")
        st.stop()

    cols = st.columns(len(uploaded_photos))
    for index, photo in enumerate(uploaded_photos):
        cols[index].image(photo, use_container_width=True)

    if not API_KEY:
        st.error(
            "Missing GEMINI_API_KEY! Add it to your .env file or Streamlit Secrets."
        )
        st.stop()

    client = get_genai_client(API_KEY)

    if st.button(
        "⚡ Generate Sell-Ready Listing Pack",
        type="primary",
        use_container_width=True
    ):
        if not is_authenticated and not is_vip:
            st.warning(
                "Sign in with Google to start generating a listing "
                "and save your daily usage."
            )
            st.stop()

        if not is_vip:
            try:
                usage_result = consume_listing_generation(google_user_id)

                if not usage_result.get("allowed"):
                    st.warning(
                        "You've reached your daily listing generation limit. "
                        "Your allowance resets at midnight UTC."
                    )
                    st.stop()

            except Exception as error:
                st.error(
                    "Couldn't verify your daily usage limit: "
                    f"{type(error).__name__}: {str(error)[:240]}"
                )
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
                        raise ValueError(f"Unsupported image format: {suffix}")

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=suffix
                    ) as tmp:
                        tmp.write(photo.getvalue())
                        temp_paths.append(tmp.name)

                    with open(temp_paths[-1], "rb") as file:
                        gemini_file = client.files.upload(
                            file=file,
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

                        except errors.APIError as api_error:
                            last_api_error = api_error

                            if api_error.code == 429:
                                quota_hit = True
                                break

                            if api_error.code in (500, 503, 504):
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
                        raise RuntimeError(f"Gemini API error: {last_api_error}")

                    raise RuntimeError(
                        "Gemini could not generate a valid structured "
                        "listing after trying both models."
                    )

                st.session_state["listing_pack"] = response.parsed
                st.rerun()

        except Exception as error:
            st.error(f"Something went wrong: {type(error).__name__}")
            st.code(str(error))

        finally:
            for gemini_file in uploaded_gemini_files:
                try:
                    client.files.delete(name=gemini_file.name)
                except Exception:
                    pass

            for path in temp_paths:
                try:
                    if os.path.exists(path):
                        os.remove(path)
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

    metric_col, details_col = st.columns([1, 2])

    with metric_col:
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

    with details_col:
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
        + "\n".join(f"• {bullet}" for bullet in pack.bullet_highlights)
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
