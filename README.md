# 🏷️ Photo → Listing & Ad Pack

A multimodal AI e-commerce assistant that turns 1–4 product photos into a sell-ready listing pack—including an SEO-optimized title, persuasive product description, feature bullets, high-intent search tags, resale price estimate, and a short-form TikTok/Reels promo hook.

## Features
- **Multimodal Visual Product Scan:** Uses `gemini-3.5-flash-lite` to inspect up to 4 product images simultaneously, detecting item type, visible brand/style, materials, colors, and condition.
- **Marketplace-Tailored Copy:** Generates platform-specific titles, descriptions, and tags optimized for **eBay / Facebook Marketplace**, **TikTok Shop**, **Etsy**, **Poshmark / Mercari**, or **Shopify / Amazon**.
- **Structured Outputs & One-Click Copy:** Uses Pydantic JSON schemas to guarantee clean sections rendered inside one-click copyable blocks for rapid listing.
- **Rate Limiting & Secrets Management:** Includes a refresh-proof hourly usage pool, admin passcode override, and environment-based credentials (`.env` / Streamlit Secrets).

## Tech Stack
- **Language:** Python 3
- **AI & Structured Outputs:** Google GenAI SDK (`gemini-3.5-flash-lite`), Pydantic
- **Web UI:** Streamlit

## Local Setup
1. Clone the repository and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create a `.env` file in the root directory:
   ```env
   GEMINI_API_KEY=your_api_key_here
   VIP_PASSCODE=your_optional_admin_passcode
   ```
3. Run the web app locally:
   ```bash
   streamlit run app.py
   ```
