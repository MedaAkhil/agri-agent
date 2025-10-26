import os
import logging
import traceback
from typing import Tuple
from google.cloud import speech
from google.cloud.speech_v2 import SpeechClient as SpeechClientV2
from google.cloud.speech_v2.types import cloud_speech
from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import GoogleAPIError, NotFound

# ─────────────────────────────────────────────────────────────
# Logging configuration
# ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)

# ─────────────────────────────────────────────────────────────
# Constants for Telugu-only processing
# ─────────────────────────────────────────────────────────────
PROJECT_ID = "genai-agri"
LOCATION = "us-central1"
RECOGNIZER_ID = "my-indian-language-recognizer"
RECOGNIZER_PATH = f"projects/{PROJECT_ID}/locations/{LOCATION}/recognizers/{RECOGNIZER_ID}"
LANGUAGE_CODE = "te-IN"  # 💬 Telugu only

# ─────────────────────────────────────────────────────────────
# Recognizer setup helper
# ─────────────────────────────────────────────────────────────
def create_or_get_recognizer(client: SpeechClientV2):
    """Ensure Telugu recognizer exists."""
    try:
        logging.info(f"🔍 Checking Telugu recognizer at {RECOGNIZER_PATH} ...")
        client.get_recognizer(name=RECOGNIZER_PATH)
        logging.info("✅ Telugu recognizer already exists.")
    except NotFound:
        logging.warning("⚠️ Telugu recognizer not found. Creating...")
        config = cloud_speech.RecognitionConfig(
            model="chirp_2",
            language_codes=[LANGUAGE_CODE],
            auto_decoding_config=cloud_speech.AutoDetectDecodingConfig(),
        )
        recognizer = cloud_speech.Recognizer(
            name=RECOGNIZER_PATH,
            default_recognition_config=config,
        )
        operation = client.create_recognizer(
            parent=f"projects/{PROJECT_ID}/locations/{LOCATION}",
            recognizer_id=RECOGNIZER_ID,
            recognizer=recognizer,
        )
        operation.result()
        logging.info("✅ Telugu recognizer created successfully.")
    except Exception as e:
        logging.error(f"❌ Failed to create or verify recognizer: {e}", exc_info=True)
        raise

# ─────────────────────────────────────────────────────────────
# v1 API (for 3GP/AMR audio)
# ─────────────────────────────────────────────────────────────
def transcribe_audio_v1(file_path: str) -> Tuple[str, str]:
    """Handle 3GP/AMR files with Speech-to-Text v1 API."""
    try:
        logging.info(f"🎧 v1 transcription for file: {file_path}")
        client = speech.SpeechClient()

        with open(file_path, "rb") as audio_file:
            content = audio_file.read()

        audio = speech.RecognitionAudio(content=content)
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.AMR,
            sample_rate_hertz=8000,
            language_code=LANGUAGE_CODE,
            enable_automatic_punctuation=True,
        )

        response = client.recognize(config=config, audio=audio)
        if not response.results:
            logging.warning("⚠️ No Telugu transcription results (v1).")
            return "", LANGUAGE_CODE

        transcript = " ".join([r.alternatives[0].transcript for r in response.results])
        logging.info(f"✅ Telugu transcription (v1) done: {len(transcript)} chars")
        return transcript, LANGUAGE_CODE

    except Exception as e:
        logging.error(f"💥 Telugu v1 transcription failed: {e}", exc_info=True)
        return "", LANGUAGE_CODE

# ─────────────────────────────────────────────────────────────
# v2 API (main Telugu transcription)
# ─────────────────────────────────────────────────────────────
def transcribe_audio_v2(file_path: str) -> Tuple[str, str]:
    """Transcribe Telugu audio using Google Speech-to-Text v2."""
    try:
        logging.info(f"🎤 Telugu STT v2 for file: {file_path}")
        file_ext = file_path.split(".")[-1].lower()

        # Fallback to v1 for 3GP files
        if file_ext in ["3gp", "3gpp"]:
            logging.info("🎧 Switching to v1 API (3GP detected).")
            return transcribe_audio_v1(file_path)

        with open(file_path, "rb") as f:
            content = f.read()

        client = SpeechClientV2(client_options=ClientOptions(api_endpoint=f"{LOCATION}-speech.googleapis.com"))
        create_or_get_recognizer(client)

        config = cloud_speech.RecognitionConfig(
            model="chirp_2",
            language_codes=[LANGUAGE_CODE],
            auto_decoding_config=cloud_speech.AutoDetectDecodingConfig(),
        )

        request = cloud_speech.RecognizeRequest(
            recognizer=RECOGNIZER_PATH,
            config=config,
            content=content,
        )

        logging.info("🚀 Sending Telugu audio to Google Cloud STT...")
        response = client.recognize(request=request)

        if not response.results:
            logging.warning("⚠️ No Telugu transcription results returned.")
            return "", LANGUAGE_CODE

        transcript = " ".join([r.alternatives[0].transcript for r in response.results])
        logging.info(f"✅ Telugu transcription complete: {len(transcript)} chars")
        return transcript, LANGUAGE_CODE

    except GoogleAPIError as e:
        logging.error(f"🚨 Google API error during Telugu transcription: {e}", exc_info=True)
        return "", LANGUAGE_CODE
    except Exception as e:
        logging.error(f"💥 Unexpected Telugu STT v2 error: {e}", exc_info=True)
        return "", LANGUAGE_CODE

# ─────────────────────────────────────────────────────────────
# Unified Telugu STT function
# ─────────────────────────────────────────────────────────────
def transcribe_audio(file_path: str) -> Tuple[str, str]:
    """Telugu-only speech-to-text unified function."""
    logging.info("📢 Telugu-only transcribe_audio() starting...")
    try:
        # Set credentials
        creds_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "creds", "creds_gcp.json"))
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = creds_path
        logging.info(f"🔑 Credentials loaded from: {creds_path}")

        transcript, lang = transcribe_audio_v2(file_path)

        # Reset to fallback credentials
        fallback_creds = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "creds", "serviceAccountKey.json"))
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = fallback_creds
        logging.info("🔁 Reset credentials to fallback after Telugu STT.")

        if not transcript:
            logging.warning("⚠️ Telugu transcription returned empty result.")
            return "", LANGUAGE_CODE

        logging.info(f"📝 Telugu transcript (first 80 chars): {transcript[:80]}...")
        logging.info("✅ Telugu transcription pipeline completed successfully.")
        return transcript, LANGUAGE_CODE

    except Exception as e:
        logging.error(f"💥 Fatal Telugu STT error: {e}", exc_info=True)
        traceback.print_exc()
        return "", LANGUAGE_CODE
