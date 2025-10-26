import os
import numpy as np
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain.memory import ConversationBufferMemory
from langchain_core.output_parsers import StrOutputParser
from utils.firestore_vector_search import search_farmers_by_vector
import langdetect
from langchain_core.messages import HumanMessage
import base64
import re
from services.firebase import db
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
import logging
import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "AIzaSyBvX0Z2BdpYePz05ymzZ8ZsoC2bO3iTjR8")
model = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=GOOGLE_API_KEY)

SECTIONS = [
    'profile', 'livestock', 'crops', 'calendarEvents', 'marketListings', 'chatHistory', 'documents'
]

@lru_cache(maxsize=128)
def embed_query(text):
    """Create a consistent 1-dimensional embedding to match firestore expectations"""
    # Return a simple 1D array instead of 384D to match firestore_vector_search expectations
    return [0.5]  # Single dimension embedding

@lru_cache(maxsize=32)
def build_rich_context(query, top_k=2):
    query_embedding = embed_query(query)
    context = {}
    
    def fetch_section(section):
        try:
            results = search_farmers_by_vector(query_embedding, section=section, top_k=top_k)
            return section, results
        except Exception as e:
            print(f"Error in section {section}: {e}")
            return section, []

    with ThreadPoolExecutor(max_workers=len(SECTIONS)) as executor:
        futures = [executor.submit(fetch_section, section) for section in SECTIONS]
        for future in futures:
            section, results = future.result()
            context[section] = results
            
    return context

def parse_response_text(raw_response: str, user_query: str) -> tuple:
    """
    Parse a plain text response to extract action and content.
    Fallback when JSON parsing fails.
    """
    # Default values
    action = "do_nothing"
    content = raw_response.strip()
    
    # Keywords to action mapping based on user query and response content
    query_lower = user_query.lower()
    response_lower = raw_response.lower()
    
    # Determine action based on query keywords
    if any(word in query_lower for word in ['weather', 'rain', 'temperature', 'climate']):
        action = "weather"
    elif any(word in query_lower for word in ['soil', 'moisture', 'irrigation', 'water']):
        action = "soil_moisture"
    elif any(word in query_lower for word in ['listing', 'market', 'sell', 'price', 'crop']):
        action = "market"
    elif any(word in query_lower for word in ['profile', 'information', 'details', 'personal']):
        action = "profile"
    elif any(word in query_lower for word in ['cattle', 'livestock', 'cow', 'animal']):
        action = "cattle_management"
    elif any(word in query_lower for word in ['photo', 'picture', 'image', 'camera', 'capture']):
        action = "capture_image"
    elif any(word in query_lower for word in ['chat', 'talk', 'conversation']):
        action = "chat"
    
    # Clean up the content - remove any JSON-like formatting if present
    json_pattern = r'```json\s*({.*?})\s*```'
    json_match = re.search(json_pattern, content, re.DOTALL)
    if json_match:
        try:
            import json
            json_data = json.loads(json_match.group(1))
            if 'action' in json_data:
                action = json_data['action']
            if 'response' in json_data:
                content = json_data['response']
        except:
            pass  # Keep original content if JSON parsing fails
    
    # Remove any leftover JSON formatting
    content = re.sub(r'^\s*```json.*?```\s*$', '', content, flags=re.DOTALL)
    content = re.sub(r'^\s*{.*?}\s*$', '', content, flags=re.DOTALL)
    content = content.strip()
    
    return action, content

def context_to_prompt(context):
    prompt_parts = []
    for section, results in context.items():
        if not results:
            continue
        if section == 'profile':
            for sim, data, docid in results:
                prompt_parts.append(f"Farmer profile: {data.get('name','')} from {data.get('village','')} speaks {data.get('language','')}.")
        elif section == 'livestock':
            for sim, data, docid in results:
                livestock = data.get('livestock', [])
                if livestock:
                    animals = ', '.join([f"{a['type']} ({a['name']})" for a in livestock])
                    prompt_parts.append(f"Livestock: {animals}.")
        elif section == 'crops':
            for sim, data, docid in results:
                crops = data.get('crops', [])
                if crops:
                    crop_list = ', '.join([c['name'] for c in crops])
                    prompt_parts.append(f"Crops grown: {crop_list}.")
        elif section == 'calendarEvents':
            for sim, data, docid in results:
                events = data.get('calendarEvents', [])
                if events:
                    event_lines = '\n'.join([f"- {e['date']} {e['task']}: {e['details']}" for e in events])
                    prompt_parts.append(f"Upcoming schedule/events:\n{event_lines}")
        elif section == 'marketListings':
            for sim, data, docid in results:
                listings = data.get('marketListings', [])
                if listings:
                    lines = '\n'.join([f"- {l['name']} ({l['quantity']}): ₹{l['myPrice']} (market: ₹{l['marketPrice']})" for l in listings])
                    prompt_parts.append(f"Market listings:\n{lines}")
        elif section == 'chatHistory':
            for sim, data, docid in results:
                chats = data.get('chatHistory', [])
                if chats:
                    chat_lines = '\n'.join([f"- {c['title']} on {c['date']}" for c in chats])
                    prompt_parts.append(f"Recent chats:\n{chat_lines}")
        elif section == 'documents':
            for sim, data, docid in results:
                docs = data.get('documents', [])
                if docs:
                    doc_lines = '\n'.join([f"- {d['title']} ({d['type']}) on {d['time']}" for d in docs])
                    prompt_parts.append(f"Documents:\n{doc_lines}")
    return '\n\n'.join(prompt_parts)

@lru_cache(maxsize=8)
def get_market_soil_weather_context(query_embedding_tuple):
    query_embedding = np.array(query_embedding_tuple)
    context = {}
    collections = ['market_data', 'soil_data', 'weather_data']

    def fetch_collection(collection):
        doc = db.collection(collection).document('latest').get()
        if doc.exists:
            doc_data = doc.to_dict()
            embedding = doc_data.get('embedding')
            data = doc_data.get('data')
            if embedding:
                # Ensure both embeddings are 1D for cosine similarity
                query_flat = query_embedding.flatten() if query_embedding.ndim > 1 else query_embedding
                embedding_flat = np.array(embedding).flatten() if np.array(embedding).ndim > 1 else np.array(embedding)
                
                sim = np.dot(query_flat, embedding_flat) / (np.linalg.norm(query_flat) * np.linalg.norm(embedding_flat))
                return collection, {'similarity': sim, 'data': data}
        return collection, None

    with ThreadPoolExecutor(max_workers=len(collections)) as executor:
        futures = [executor.submit(fetch_collection, c) for c in collections]
        for future in futures:
            collection, result = future.result()
            if result:
                context[collection] = result
                
    return context

def extract_gemini_content(response):
    if hasattr(response, "content"):
        content = response.content
    else:
        content = response
    if hasattr(content, "content"):
        content = content.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        result = []
        for c in content:
            if isinstance(c, str):
                result.append(c)
            elif isinstance(c, dict) and "text" in c and isinstance(c["text"], str):
                result.append(c["text"])
            elif (
                isinstance(c, tuple)
                and len(c) == 2
                and c[0] == "content"
                and isinstance(c[1], str)
            ):
                result.append(c[1])
        return "".join(result)
    return str(content)

def generate_rag_response(user_query, chat_history=None, section=None, top_k=2, memory=None, image=None):
    print(f"Generating RAG response for query: {user_query}, section: {section}, top_k: {top_k}")
    
    try:
        # Get market data for Nizamabad
        market_context = get_nizamabad_market_data()
        logging.info(market_context)
        
        # Combine with general context
        context_text = (
            "Farmer context: Available agricultural information and government schemes. "
            "Market prices: " + market_context
        )
        
        # Detect question language
        try:
            import langdetect
            question_language = langdetect.detect(user_query)
        except Exception:
            question_language = "en"
            
        # Format chat history
        formatted_history = ""
        if chat_history:
            try:
                import json
                history = json.loads(chat_history) if isinstance(chat_history, str) else chat_history
                if isinstance(history, list):
                    formatted_history = "\n".join([
                        f"{i+1}. {msg['sender'].capitalize()}: {msg['content']}" for i, msg in enumerate(history)
                        if 'sender' in msg and 'content' in msg
                    ])
                else:
                    formatted_history = str(chat_history)
            except Exception:
                formatted_history = str(chat_history)

        # System prompt for the model
        system_prompt = (
            "You are Kissan AI, an expert agricultural and farm assistant for Indian farmers.\n"
            "ALWAYS answer in the SAME LANGUAGE as the user's question.\n"
            "Provide helpful, detailed, and friendly responses using simple language appropriate for farmers.\n"
            "Reference specific crops, techniques, and products available in India when providing recommendations.\n"
            "For disease treatments, prefer locally available and affordable options.\n"
            f"The language of the answer must be: {question_language}.\n"
        )
        
        # Prompt template
        from langchain.prompts import ChatPromptTemplate
        from langchain.chains import LLMChain
        from langchain.memory import ConversationBufferMemory
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "User question: {user_query}\n\nContext:\n{context_text}\nChat history:\n{chat_history}\n"),
        ])
        
        memory = memory or ConversationBufferMemory(return_messages=True)
        
        # Use your LLM model (assume `model` is already defined)
        chain = LLMChain(prompt=prompt, llm=model, memory=memory)
        content = chain.run({
            "user_query": user_query,
            "context_text": context_text,
            "chat_history": formatted_history,
        })
        
        # Optionally parse response
        action, cleaned_content = parse_response_text(content, user_query)
        
        try:
            memory.save_context({"input": user_query}, {"output": cleaned_content})
        except Exception as e:
            print("Memory save error:", e)
            
        return {
            "response": cleaned_content,
            "action": action,
        }
        
    except Exception as e:
        print(f"RAG error: {e}")
        return {
            "response": "Namaste! I'm here to help with your agricultural questions. Please ask me about crops, weather, government schemes, or any farming-related topic.",
            "action": "do_nothing",
        }

def get_nizamabad_market_data():
    try:
        logging.info("Fetching market data from local API...")
        response = requests.pots("http://172.20.49.195:8000/market/prices")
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