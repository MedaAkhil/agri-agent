from google.adk.cli.fast_api import get_fast_api_app
from adk_agents.multi_tool_agent.agent import root_agent
from fastapi import FastAPI, File, UploadFile, Form
from pydantic import BaseModel
from google.adk.sessions import DatabaseSessionService
from google.cloud import aiplatform
from google.adk.agents import Agent
from google.adk import Runner
from google.genai import types
from typing import Optional, Any, Dict
from dotenv import load_dotenv
import os
import shutil
import tempfile, pathlib, json
from services.speech_to_text import transcribe_audio
from config.setting import settings
from fastapi.responses import JSONResponse
import logging
import requests
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", settings.DATABASE_URL) or "sqlite:///./sql_app.db"

# Create FastAPI app
app = FastAPI(title=" AgriRaise Backend", version="1.0.0")

# Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AgentRequest(BaseModel):
    user_prompt: str
    metadata: Optional[Dict[str, Any]] = None
    user_id: str
    session_id: str

@app.get("/")
async def root():
    return {"message": "KisanKiAwaaz Backend is running", "status": "healthy"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "database_url": DATABASE_URL}

@app.post("/generate_audio")
async def generate_audio_endpoint(request: dict):
    """Simple endpoint to generate audio for any text"""
    try:
        text = request.get("text", "")
        language = request.get("language", None)
        
        if not text:
            return {"error": "Text is required"}
        
        print(f"🎵 Generating audio for text: {text[:100]}...")
        
        from services.text_to_speech import text_to_speech, detect_language
        
        if not language:
            language = detect_language(text)
        
        audio_base64 = text_to_speech(text, language)
        
        if audio_base64:
            return {
                "success": True,
                "audio": audio_base64,
                "language": language,
                "text_length": len(text)
            }
        else:
            return {
                "success": False,
                "error": "Failed to generate audio"
            }
            
    except Exception as e:
        print(f"❌ Error in generate_audio_endpoint: {e}")
        return {"error": f"Processing error: {str(e)}"}


@app.post("/audio_agent")
async def audio_agent_endpoint(
    audio_file: UploadFile = File(...),
    user_id: str = Form(...),
    session_id: str = Form(...),
    metadata: Optional[str] = Form(None)
):
    temp_path = None
    try:
        # Save upload to a guaranteed unique temp file
        ext = pathlib.Path(audio_file.filename).suffix or ".bin"
        tf = tempfile.NamedTemporaryFile(prefix="audio_", suffix=ext, delete=False)
        temp_path = tf.name
        tf.close()
        with open(temp_path, "wb") as out_f:
            shutil.copyfileobj(audio_file.file, out_f)

        size = os.path.getsize(temp_path)
        print(f"📁 saved {temp_path} size={size}")

        if size == 0:
            return JSONResponse({
                "error": "empty_file",
                "message": "Uploaded file is zero bytes. Ensure recorder stopped/flush before uploading."
            }, status_code=400)

        # Transcribe (your existing function handles v1/v2 logic)
        transcript, detected_language = transcribe_audio(temp_path)

        # cleanup
        try: os.remove(temp_path); temp_path = None
        except: pass

        if not transcript:
            return JSONResponse({"error": "could_not_transcribe"}, status_code=422)

        # Build agent request and call your existing agent_with_audio flow
        parsed_metadata = {}
        if metadata:
            try: parsed_metadata = json.loads(metadata)
            except: parsed_metadata = {}

        agent_request = AgentRequest(
            user_prompt=transcript,
            metadata=parsed_metadata,
            user_id=user_id,
            session_id=session_id
        )
        result = await agent_endpoint_with_audio(agent_request)

        result["transcribed_text"] = transcript
        result["detected_language"] = detected_language or "unknown"
        return result

    except Exception as e:
        print("❌ /audio_agent error:", e)
        return JSONResponse({"error":"processing_error","message":str(e)}, status_code=500)
    finally:
        if temp_path and os.path.exists(temp_path):
            try: os.remove(temp_path)
            except: pass

@app.post("/agent")
async def agent_endpoint(request: AgentRequest):
    try:
        print("✅ Received request:", request.dict())

        # Initialize or reuse session service
        ss = DatabaseSessionService(DATABASE_URL)
        print("✅ DatabaseSessionService initialized")

        prompt = request.metadata or {}
        prompt['user_prompt'] = request.user_prompt
        print("✅ Prepared prompt:", prompt)

        # Get or create session
        session = await ss.get_session(
            app_name="agri_agent",
            user_id=request.user_id,
            session_id=request.session_id
        )
        if session:
            sid = getattr(session, "session_id", None) or session.get("session_id") if isinstance(session, dict) else None
            print(f"✅ Existing session found: {sid}")
        else:
            print("ℹ️ No session found, creating new one...")
            session = await ss.create_session(
                app_name="agri_agent",
                user_id=request.user_id,
                session_id=request.session_id
            )
            sid = getattr(session, "session_id", None) or session.get("session_id") if isinstance(session, dict) else None
            print(f"✅ New session created: {sid}")


        # Build runner
        runner = Runner(
            agent=root_agent,
            app_name="agri_agent",
            session_service=ss
        )
        print("✅ Runner initialized with root_agent")

        pricenz= get_nizamabad_market_data()

        prompt["context_data"]=pricenz

        # Prepare user message
        content = types.Content(role="user", parts=[types.Part(text=str(prompt))])
        print("✅ Content prepared for LLM:", content)

        invoked_tool: Optional[str] = None
        tool_result: Any = None
        response_text: str = ""

        # Stream through events
        async for event in runner.run_async(
            user_id=request.user_id,
            session_id=request.session_id,
            new_message=content
        ):
            print("🔹 Event received:", event)

            # Record tool invocation
            function_call = getattr(event.content.parts[0], 'function_call', None)
            if function_call:
                invoked_tool = function_call.name
                print("🛠 Tool invoked:", invoked_tool)
                continue

            # Capture tool response
            function_response = getattr(event.content.parts[0], 'function_response', None)
            if function_response:
                tool_result = function_response.response
                print("🛠 Tool result:", tool_result)

            # Capture final LLM response
            if event.is_final_response():
                response_text = "".join(part.text for part in event.content.parts)
                print("✅ Final response_text:", response_text)
                break

        return {
            "invoked_tool": invoked_tool,
            "tool_result": tool_result,
            "response_text": response_text,
        }

    except Exception as e:
        import traceback
        print(f"❌ Exception in agent_endpoint: {e}")
        traceback.print_exc()
        return {"error": f"Processing error: {str(e)}"}


def get_nizamabad_market_data():
    try:
        logging.info("Fetching market data from local API...")
        response = requests.post("http://172.20.49.195:8000/market/prices")
        logging.info(f"HTTP response status code: {response.status_code}")
        response.raise_for_status()

        data = response.json()
        logging.info(f"Total records fetched: {len(data)}")

        # Filter for Nizamabad
        nizamabad_data = [d for d in data if d.get("District", "").lower() == "nizamabad"]
        logging.info(f"Nizamabad records found: {len(nizamabad_data)}")

        if not nizamabad_data:
            logging.warning("No Nizamabad market data available currently.")
            return "No Nizamabad market data available currently."

        # Generate readable summary
        summary_lines = []
        for entry in nizamabad_data:
            logging.info(f"Processing entry: {entry}")
            line = (
                f"On {entry['Arrival_Date']}, in {entry['Market']} market, "
                f"{entry['Commodity']} ({entry['Variety']}) had a modal price of {entry['Modal_Price']} rupees, "
                f"with a maximum of {entry['Max_Price']} and a minimum of {entry['Min_Price']}."
            )
            summary_lines.append(line)
        
        summary_text = " ".join(summary_lines)
        logging.info("Summary generated successfully.")
        logging.info(f"Summary preview: {summary_text[:200]}...")  # show first 200 chars
        return summary_text

    except requests.exceptions.RequestException as req_err:
        logging.error(f"Request error: {req_err}")
        return f"Unable to fetch market data due to request error: {req_err}"
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        return f"Unable to fetch market data due to error: {e}"
    
@app.post("/agent_with_audio")
async def agent_endpoint_with_audio(request: AgentRequest):
    try:
        nizamabad_prices = get_nizamabad_market_data()
        print(nizamabad_prices)
        print("nizam")

        # Check if this is a scheme-related query that might trigger RAG
        scheme_keywords = ['scheme', 'government', 'subsidy', 'loan', 'insurance', 'yojana', 'program']
        user_query = request.user_prompt.lower()
        
        # If it's a scheme query, use our safe RAG instead of the broken one
        if any(keyword in user_query for keyword in scheme_keywords):
            print(f"🔍 Detected scheme query, using safe RAG: {request.user_prompt}")
            
            # Use safe RAG for scheme queries
            rag_response = await safe_rag_search(request.user_prompt)
            
            # Build a modified prompt that includes the RAG results
            enhanced_prompt = {
                'farmer_id': request.metadata.get('farmer_id', 'f001') if request.metadata else 'f001',
                'extra_context': [rag_response],
                'user_prompt': request.user_prompt
            }
            
            # Update the request with enhanced context
            enhanced_prompt['extra_context'].append(nizamabad_prices)

            request.metadata = enhanced_prompt
             

        else:
        # For non-scheme queries, use original metadata
            prompt = request.metadata or {}
            prompt['user_prompt'] = request.user_prompt

            # Ensure 'extra_context' exists
            if 'extra_context' not in prompt:
                prompt['extra_context'] = []

        
            nizamabad_prices = get_nizamabad_market_data()
            print(f"💰 Nizamabad market data added to context: {nizamabad_prices[:200]}...")  # log snippet

            # Append Nizamabad data to extra context
            prompt['extra_context'].append(nizamabad_prices)

            # Update request metadata
            request.metadata = prompt

        # Initialize or reuse session service
        ss = DatabaseSessionService(DATABASE_URL)
        
        # Get or create session
        session = await ss.get_session(
            app_name="agri_agent",
            user_id=request.user_id,
            session_id=request.session_id
        )
        if not session:
            session = await ss.create_session(
                app_name="agri_agent",
                user_id=request.user_id,
                session_id=request.session_id
            )
        
        # Build runner
        runner = Runner(
            agent=root_agent,
            app_name="agri_agent",
            session_service=ss
        )

        print(f"Running agent with prompt: {request.metadata}")

        # Prepare user message
        content = types.Content(role="user", parts=[types.Part(text=str(request.metadata))])

        invoked_tool: Optional[str] = None
        tool_result: Any = None
        response_text: str = ""
        audio_base64: str = ""

        # Stream through events
        async for event in runner.run_async(
            user_id=request.user_id,
            session_id=request.session_id,
            new_message=content
        ):
            # Record tool invocation
            if getattr(event.content.parts[0], 'function_call', None):
                invoked_tool = event.content.parts[0].function_call.name
                continue
            # Capture tool response
            if getattr(event.content.parts[0], 'function_response', None):
                tool_result = event.content.parts[0].function_response.response
                # Check if the tool result contains audio
                if isinstance(tool_result, dict) and 'audio' in tool_result:
                    audio_base64 = tool_result.get('audio', '')
            # Capture final LLM response
            if event.is_final_response():
                response_text = "".join(part.text for part in event.content.parts)
                break
        
        # If no audio was generated by the tool, generate it from the response text
        if not audio_base64 and response_text:
            print(f"🎵 Generating audio for response text: {response_text[:100]}...")
            try:
                from services.text_to_speech import text_to_speech, detect_language
                detected_language = detect_language(response_text)
                print(f"🎵 Detected language: {detected_language}")
                audio_base64 = text_to_speech(response_text, detected_language)
                print(f"🎵 Generated audio length: {len(audio_base64) if audio_base64 else 0}")
            except Exception as e:
                print(f"❌ Error generating audio: {e}")
                audio_base64 = ""
        else:
            print(f"🎵 Audio from tool: {len(audio_base64) if audio_base64 else 0}")
        
        print(f"🎵 Final audio length: {len(audio_base64) if audio_base64 else 0}")
        
        return {
            "invoked_tool": invoked_tool,
            "tool_result": tool_result,
            "response_text": response_text,
            "audio": audio_base64,
        }
    except Exception as e:
        print(f"❌ Error in agent_endpoint_with_audio: {e}")
        return {"error": f"Processing error: {str(e)}"}





async def safe_rag_search(query: str, section: str = None, top_k: int = 2):
    """Safe RAG search that uses the working vector database"""
    try:
        # Import your working vector database service
        from services.vector_database import vector_db_service
        
        print(f"🔍 Safe RAG search for: {query}")
        
        # Use your working vector database
        search_results = await vector_db_service.search_schemes(query, limit=top_k)
        
        # Format the response
        if not search_results:
            return "I couldn't find any relevant government schemes for your query."
        
        response = "Based on your query, here are some relevant government schemes:\n\n"
        for i, result in enumerate(search_results, 1):
            response += f"{i}. **{result['scheme_name']}**\n"
            response += f"   - Type: {result['scheme_type'].replace('_', ' ').title()}\n"
            if result['metadata'].get('key_benefit'):
                response += f"   - Key Benefit: {result['metadata']['key_benefit']}\n"
            if result['metadata'].get('primary_objective'):
                response += f"   - Objective: {result['metadata']['primary_objective']}\n"
            response += "\n"
        
        return response
        
    except Exception as e:
        logging.error(f"Error in safe_rag_search: {e}")
        return "I'm currently updating my knowledge base. Please try a different query or check back later."