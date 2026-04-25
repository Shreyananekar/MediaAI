"""MediaGuard AI - Streamlit App for image forensic analysis."""
import base64
import io

import cv2
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from skimage.metrics import structural_similarity as ssim


def render_download_link(data: bytes, filename: str, mime: str, label: str) -> None:
    b64 = base64.b64encode(data).decode("ascii")
    href = f"data:{mime};base64,{b64}"
    st.markdown(
        f"""
        <a href="{href}" download="{filename}"
           style="display:inline-block;padding:8px 16px;border-radius:8px;
                  background:#ffffff;color:#000;text-decoration:none;">
            {label}
        </a>
        """,
        unsafe_allow_html=True,
    )


def build_verification_badge(ssim_score, harm_label, explanation, verdict):
    w, h = 1080, 566
    palette = {
        "High Harm": ((220, 38, 38), "TAMPERED + HIGH RISK"),
        "Medium Harm": ((245, 158, 11), "REVIEW NEEDED"),
        "Low Harm": ((22, 163, 74), "LIKELY SAFE"),
    }
    accent, _ = palette.get(harm_label, ((100, 116, 139), "ANALYSED"))

    img = Image.new("RGB", (w, h), (15, 23, 42))
    d = ImageDraw.Draw(img)

    try:
        font_big = ImageFont.truetype("DejaVuSans-Bold.ttf", 90)
        font_mid = ImageFont.truetype("DejaVuSans-Bold.ttf", 40)
        font_small = ImageFont.truetype("DejaVuSans.ttf", 26)
    except:
        font_big = font_mid = font_small = ImageFont.load_default()

    d.text((60, 40), "MediaGuard AI", fill="white", font=font_mid)
    d.text((60, 120), f"SSIM: {ssim_score:.4f}", fill="white", font=font_big)

    d.rectangle([(60, 300), (600, 380)], fill=accent)
    d.text((80, 310), verdict, fill="white", font=font_mid)

    d.text((60, 420), explanation[:100], fill="white", font=font_small)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


st.set_page_config(page_title="MediaGuard AI", page_icon="🛡️", layout="wide")

hide_st_style = """
<style>
.stAppDeployButton {display:none;}
</style>
"""
st.markdown(hide_st_style, unsafe_allow_html=True)

st.title("🛡️ MediaGuard AI")
st.caption("AI-powered system to detect tampered media and assess misuse impact.")

# Uploads
col1, col2 = st.columns(2)
with col1:
    original_file = st.file_uploader("Upload Original Image")
with col2:
    suspected_file = st.file_uploader("Upload Suspected Image")


def to_cv(file):
    img = Image.open(file).convert("RGB")
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


if original_file and suspected_file:

    img1 = to_cv(original_file)
    img2 = to_cv(suspected_file)

    st.subheader("📷 Uploaded Images")
    c1, c2 = st.columns(2)
    c1.image(img1, caption="Original")
    c2.image(img2, caption="Suspected")

    img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

    gray1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    gray2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)

    score, diff = ssim(gray1, gray2, full=True)
    diff = (diff * 255).astype("uint8")

    st.subheader("🔍 Evidence Match Score")
    st.metric("SSIM Similarity", f"{score:.4f}")

    # Differences
    thresh = cv2.threshold(diff, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    highlighted = img2.copy()
    total_area = 0
    count = 0

    for c in contours:
        if cv2.contourArea(c) > 40:
            x, y, w, h = cv2.boundingRect(c)
            cv2.rectangle(highlighted, (x, y), (x+w, y+h), (0, 0, 255), 2)
            total_area += cv2.contourArea(c)
            count += 1

    st.subheader("🧪 Manipulation Evidence")
    c1, c2 = st.columns(2)
    c1.image(thresh, caption="Difference Mask")
    c2.image(highlighted, caption="Detected Changes")

    ratio = total_area / (img1.shape[0]*img1.shape[1])

    # Explanation
    if ratio > 0.3:
        explanation = "Large portion modified (possible cropping)."
    elif count > 0:
        explanation = f"{count} manipulated regions detected."
    else:
        explanation = "No major manipulation detected."

    st.subheader("📊 Forensic Explanation")
    st.info(explanation)

    # Caption Analysis
    st.subheader("⚠️ Caption Harm Analysis")
    caption = st.text_input("Enter caption")

    harm = "Medium Harm"
    if "fake" in caption.lower():
        harm = "High Harm"
    elif "love" in caption.lower():
        harm = "Low Harm"

    st.write(f"**Harm Level:** {harm}")

    st.subheader("🧠 Misuse Type")
    caption_lower = caption.lower()
    if "fake" in caption_lower or "breaking" in caption_lower:
        misuse_type = "Misinformation"
    elif "edit" in caption_lower or "altered" in caption_lower:
        misuse_type = "Manipulated Content"
    elif "love" in caption_lower or "fan" in caption_lower or "meme" in caption_lower:
        misuse_type = "Benign Usage"
    else:
        misuse_type = "Unclear Usage"
    st.info(misuse_type)

    trust_score = score * 0.6
    if harm == "High Harm":
        trust_score -= 0.3
    elif harm == "Medium Harm":
        trust_score -= 0.1
    trust_score = float(max(0.0, min(1.0, trust_score)))

    st.subheader("🔐 Trust Score")
    st.progress(trust_score)
    st.metric("Trust Score", f"{trust_score*100:.1f}%")

    # FINAL VERDICT (🔥 NEW)
    st.subheader("🏁 Final Verdict")

    if score < 0.5 and harm == "High Harm":
        verdict = "High Risk Misuse Detected"
        st.error(verdict)
    elif score < 0.5:
        verdict = "Modified but Non-Misleading"
        st.warning(verdict)
    elif score > 0.9:
        verdict = "Authentic Content"
        st.success(verdict)
    else:
        verdict = "Needs Review"
        st.warning(verdict)

    st.subheader("🌐 Media Spread Simulation")
    st.markdown("Original → Social Media → News → Viral Spread")

    # Report
    report = f"""
    MediaGuard AI Report
    ---------------------
    SSIM Score: {score}
    Explanation: {explanation}
    Caption: {caption}
    Harm Level: {harm}
    Verdict: {verdict}
    """

    st.subheader("📥 Download Results")
    col1, col2 = st.columns(2)

    with col1:
        render_download_link(report.encode(), "report.txt", "text/plain", "Download Report")

    with col2:
        badge = build_verification_badge(score, harm, explanation, verdict)
        render_download_link(badge, "badge.png", "image/png", "Download Badge")

else:
    st.info("Upload both images to start analysis.")