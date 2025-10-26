import os
import base64
import logging
import re
from google.cloud import texttospeech

# ==========================================================
# 🧠 CONFIGURE LOGGING
# ==========================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# ==========================================================
# 🧹 TEXT CLEANER
# ==========================================================
def clean_text_for_speech(text: str) -> str:
    """Clean markdown/symbols before speech synthesis."""
    if not text:
        return ""

    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    text = re.sub(r'__(.*?)__', r'\1', text)
    text = re.sub(r'\*(.*?)\*', r'\1', text)
    text = re.sub(r'_(.*?)_', r'\1', text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    text = re.sub(r'```[^`]*```', '', text, flags=re.DOTALL)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

# ==========================================================
# 🔊 TEXT TO SPEECH (TELUGU ONLY)
# ==========================================================
def detect_language(text: str) -> str:
    """
    Detect the language of the text to use appropriate voice configuration.
    Basic detection based on script characteristics.
    
    Returns:
        A language code key for VOICE_CONFIGS (e.g., "hi", "en", "mr")
    """
    # Simple detection based on character ranges
    # Hindi/Devanagari characters range (used by Hindi, Marathi, etc.)
    devanagari_chars = sum(1 for c in text if '\u0900' <= c <= '\u097F')
    
    # If more than 20% of characters are Devanagari, consider it Hindi by default
    # (A more sophisticated approach would differentiate between Hindi, Marathi, etc.)
    if devanagari_chars / max(len(text), 1) > 0.2:
        return "hi"
    
    # Default to English
    return "tl"

def get_voice_config(language_code: str) -> dict:
    """
    Get the appropriate voice configuration for a language code.
    Handles both base language codes (e.g., "hi") and regional variants (e.g., "hi-IN").
    
    Args:
        language_code: Language code (e.g., "hi", "en", "hi-IN")
        
    Returns:
        Voice configuration dictionary
    """
    # First try exact match
    if language_code in VOICE_CONFIGS:
        return VOICE_CONFIGS[language_code]
    
    # If not found, try base language code (first 2 characters)
    base_code = language_code.split('-')[0] if '-' in language_code else language_code
    if base_code in VOICE_CONFIGS:
        return VOICE_CONFIGS[base_code]
    
    # Default to English if no match found
    logging.warning(f"No voice configuration found for language code: {language_code}. Using English.")
    return VOICE_CONFIGS["en"]

def text_to_speech( text: str,detect: str,) -> str:
    """Convert text to Telugu speech and return base64 MP3."""
    try:
        logging.info("🚀 Starting Telugu TTS...")
        logging.info(text)

        # 🔐 Load credentials
        SERVICE_ACCOUNT_PATH = os.path.join(os.path.dirname(__file__), '..', 'creds', 'creds_gcp.json')
        os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = os.path.abspath(SERVICE_ACCOUNT_PATH)

        clean_text = clean_text_for_speech(text)
        if not clean_text:
            logging.warning("⚠️ No valid text to synthesize.")
            return ""

        client = texttospeech.TextToSpeechClient()

        synthesis_input = texttospeech.SynthesisInput(text=clean_text)
        voice = texttospeech.VoiceSelectionParams(
            language_code="te-IN",
            name="te-IN-Standard-A",
            ssml_gender=texttospeech.SsmlVoiceGender.FEMALE
        )
        audio_config = texttospeech.AudioConfig(audio_encoding=texttospeech.AudioEncoding.MP3)

        logging.info("🎧 Requesting Telugu speech synthesis...")
        response = client.synthesize_speech(input=synthesis_input, voice=voice, audio_config=audio_config)

        audio_base64 = base64.b64encode(response.audio_content).decode("utf-8")
        logging.info(f"✅ Telugu TTS complete. Output size: {len(audio_base64)} chars")

        return audio_base64

    except Exception as e:
        logging.error(f"💥 ERROR during Telugu Text-to-Speech: {e}", exc_info=True)
        return ""

# ==========================================================
# 🎵 FRONTEND AUDIO URL GENERATOR
# ==========================================================
def get_audio_url_telugu(text: str) -> str:
    """Generate a Telugu audio data URL for frontend usage."""
    logging.info("🎵 Generating Telugu audio URL...")
    audio_base64 = text_to_speech_telugu(text)
    if audio_base64:
        return f"data:audio/mp3;base64,{audio_base64}"
    else:
        return ""
