from fastapi import APIRouter, Query, HTTPException, Body
from services.firebase import db
import os
import requests
from services.gemini import GEMINI_API_URL
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
from datetime import datetime

router = APIRouter()

 


# Optional: configure a base Agmarknet URL in env if you know the exact endpoint
AGMARKNET_BASE = os.getenv("AGMARKNET_BASE", "https://agmarknet.gov.in")

# If you have firestore db object in scope, keep it for fallback
try:
    from your_firestore_init_module import db  # replace with your actual import
except Exception:
    db = None  # fallback if not available

def _get_soup(content: bytes):
    """Try parsers: lxml -> html5lib -> html.parser"""
    try:
        return BeautifulSoup(content, "lxml")
    except Exception:
        pass
    try:
        return BeautifulSoup(content, "html5lib")
    except Exception:
        pass
    return BeautifulSoup(content, "html.parser")


def _parse_price_date(date_str: str) -> str:
    """Normalize arrival date to DD/MM/YYYY (fall back to original if parsing fails)."""
    if not date_str:
        return ""
    s = date_str.strip()
    # common formats observed: "24 Oct 2025", "24-Oct-2025", "24/10/2025", "24 Oct, 2025"
    candidates = ["%d %b %Y", "%d-%b-%Y", "%d/%m/%Y", "%d %B %Y", "%d %b, %Y"]
    for fmt in candidates:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%d/%m/%Y")
        except Exception:
            pass
    # last resort: try to extract numbers
    parts = [p for p in s.replace(",", " ").split() if any(c.isdigit() for c in p)]
    if len(parts) >= 3:
        return "/".join(parts[:3])
    return s  # return raw if nothing matched


def parse_agmarknet_table(html_content: bytes, commodity_code: Optional[str] = None) -> List[Dict]:
    """
    Parse the Agmarknet SearchCmmMkt result page HTML (the table with id cphBody_GridPriceData)
    and return a list of normalized dicts matching your frontend schema.
    """
    soup = _get_soup(html_content)

    # prefer the specific table id used in the snippet
    table = soup.find("table", {"id": "cphBody_GridPriceData"})
    if not table:
        # fallback: pick first table that looks like data (has header row with 'Modal' or 'Modal Price')
        for tbl in soup.find_all("table"):
            header_text = " ".join([th.get_text().strip().lower() for th in tbl.find_all(["th","td"])[:12]])
            if "modal" in header_text and "price" in header_text:
                table = tbl
                break
    if not table:
        return []  # no table found

    # Map column positions to the desired fields based on the header row.
    header_cells = table.find_all("tr")[0].find_all(["th","td"])
    headers = [hc.get_text(strip=True).lower() for hc in header_cells]

    # We'll detect column indices using header names to be robust.
    def idx_of(*names):
        for name in names:
            name = name.lower()
            for i, h in enumerate(headers):
                if name in h:
                    return i
        return None

    idx_district = idx_of("district", "district name")
    idx_market = idx_of("market", "market name")
    idx_commodity = idx_of("commodity")
    idx_variety = idx_of("variety")
    idx_grade = idx_of("grade")
    idx_min = idx_of("min price", "min price (rs./quintal)", "min")
    idx_max = idx_of("max price", "max price (rs./quintal)", "max")
    idx_modal = idx_of("modal price", "modal price (rs./quintal)", "modal")
    idx_date = idx_of("price date", "arrival date", "date")

    rows_out = []
    # data rows (skip header row)
    for tr in table.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if not tds or len(tds) < 4:
            continue
        def cell(i):
            try:
                return tds[i].get_text(strip=True)
            except Exception:
                return ""
        district = cell(idx_district) if idx_district is not None else ""
        market = cell(idx_market) if idx_market is not None else ""
        commodity = cell(idx_commodity) if idx_commodity is not None else ""
        variety = cell(idx_variety) if idx_variety is not None else ""
        grade = cell(idx_grade) if idx_grade is not None else ""
        min_price = cell(idx_min) if idx_min is not None else ""
        max_price = cell(idx_max) if idx_max is not None else ""
        modal_price = cell(idx_modal) if idx_modal is not None else ""
        arrival_raw = cell(idx_date) if idx_date is not None else ""
        arrival_date = _parse_price_date(arrival_raw)

        row = {
            "Grade": grade or "",
            "Arrival_Date": arrival_date or arrival_raw or "",
            "Modal_Price": modal_price or "",
            "State": "Telangana",           # fixed as per your requirement
            "District": district or "",
            "Commodity": commodity or "",
            "Variety": variety or "",
            "Market": market or "",
            "Max_Price": max_price or "",
            "Min_Price": min_price or "",
            "Commodity_Code": commodity_code or ""  # pass "39" when known
        }
        # only append if at least one price or market present
        if row["Modal_Price"] or row["Market"] or row["Min_Price"]:
            rows_out.append(row)

    return rows_out

@router.post("/market/prices")
def get_prices(
    commodity: Optional[str] = Query(None, description="Commodity to search for, e.g., 'Turmeric'"),
):
    test_data = [
                {
                    "Grade": "FAQ",
                    "Arrival_Date": "24/10/2025",
                    "Modal_Price": "11500",
                    "State": "Telangana",
                    "District": "Nizamabad",
                    "Commodity": "Turmeric",
                    "Variety": "Bulb",
                    "Market": "Nizamabad",
                    "Max_Price": "13111",
                    "Min_Price": "8606",
                    "Commodity_Code": "39"
                },
                {
                    "Grade": "FAQ",
                    "Arrival_Date": "24/10/2025",
                    "Modal_Price": "12755",
                    "State": "Telangana",
                    "District": "Nizamabad",
                    "Commodity": "Turmeric",
                    "Variety": "Finger",
                    "Market": "Nizamabad",
                    "Max_Price": "13800",
                    "Min_Price": "9500",
                    "Commodity_Code": "39"
                }
            ]
    return test_data
    """
    Scrape Agmarknet for the given commodity (Telangana -> Nizamabad), using today's and yesterday's dates.
    Returns normalized rows (Grade, Arrival_Date, Modal_Price, State, District, Commodity, Variety, Market, Max_Price, Min_Price, Commodity_Code).
    Falls back to Firestore 'market_data.latest' if scraping returns nothing.
    """
    try:
        # default commodity
        if not commodity:
            commodity = "Turmeric"

        # map commodity name -> agmarknet code (extendable)
        commodity_codes = {
            "turmeric": "39",
            "maize": "23",
            "paddy": "2",
            "rice": "3",
            "cotton": "86",
        }
        commodity_code = commodity_codes.get(commodity.lower(), "39")

        # dates: today and yesterday (Agmarknet expects DD-Mon-YYYY format like 24-Oct-2025)
        from datetime import datetime, timedelta
        today = datetime.now()
        yesterday = today - timedelta(days=2)
        today_str = today.strftime("%d-%b-%Y")
        yesterday_str = yesterday.strftime("%d-%b-%Y")
        # Build Agmarknet result URL for Telangana (TL) and Nizamabad (district code 8)
        url = (
            f"{AGMARKNET_BASE}/SearchCmmMkt.aspx?"
            f"Tx_Commodity={commodity_code}&Tx_State=TL&Tx_District=8&Tx_Market=0"
            f"&DateFrom={yesterday_str}&DateTo={today_str}"
            f"&Fr_Date={yesterday_str}&To_Date={today_str}&Tx_Trend=0"
            f"&Tx_CommodityHead={requests.utils.requote_uri(commodity.capitalize())}"
            f"&Tx_StateHead=Telangana&Tx_DistrictHead=Nizamabad&Tx_MarketHead=--Select--"
        )

        # Fetch page
        headers = {
            "User-Agent": "AgriAgent/1.0 (+https://yourproject.example) Python-requests",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()

        # Use existing parser function you defined earlier
        parsed_rows = parse_agmarknet_table(resp.content, commodity_code=commodity_code)

        # If we got rows, optionally filter by commodity name and return
        if parsed_rows:
            # normalize commodity field to requested commodity (consistent with sample output)
            for r in parsed_rows:
                if not r.get("Commodity"):
                    r["Commodity"] = commodity.capitalize()
            return parsed_rows

        # Fallback: try Firestore 'market_data.latest' (if available)
        if db:
            try:
                doc_ref = db.collection('market_data').document('latest')
                doc = doc_ref.get()
                if doc.exists:
                    data = doc.to_dict().get('data', [])
                    # filter by commodity text if provided
                    if commodity:
                        filtered = [
                            item for item in data
                            if (item.get('commodity') or item.get('Commodity', '')).lower() == commodity.lower()
                        ]
                        return filtered
                    return data
            except Exception:
                pass

        # Nothing found
        raise HTTPException(status_code=404, detail=f"No market table data found for {commodity} at {url}")

    except requests.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch remote market page: {str(e)}")
    except Exception as e:
        # Final fallback attempt to Firestore before returning 500
        if db:
            try:
                doc_ref = db.collection('market_data').document('latest')
                doc = doc_ref.get()
                if doc.exists:
                    data = doc.to_dict().get('data', [])
                    if commodity:
                        filtered = [
                            item for item in data
                            if (item.get('commodity') or item.get('Commodity', '')).lower() == commodity.lower()
                        ]
                        return filtered
                    return data
            except Exception:
                pass
        raise HTTPException(status_code=500, detail=f"An error occurred while scraping: {str(e)}")



@router.post("/market/ai-recommendations")
def market_ai_recommendations(
    state: str = Body(...),
    commodity: str = Body(...),
    district: str = Body(None),
    farmer_profile: dict = Body(None)
):
    """
    Generates AI-powered market insights and recommendations for farmers based on price data.
    """
    try:
        # Get market data
        doc_ref = db.collection('market_data').document('latest')
        doc = doc_ref.get()
        if not doc.exists:
            raise HTTPException(status_code=404, detail="No market data found.")
        
        all_data = doc.to_dict().get('data', [])
        
        # Filter data based on parameters
        filtered_data = [item for item in all_data if 
            (item.get('commodity') or item.get('Commodity', '')).lower() == commodity.lower() and
            (item.get('state') or item.get('State', '')).lower() == state.lower()]
        
        if district:
            filtered_data = [item for item in filtered_data if 
                (item.get('district') or item.get('District', '')).lower() == district.lower()]
        
        if not filtered_data:
            return {"recommendations": ["No market data available for this selection."]}
        
        # Build context for AI prompt
        market_context = f"Market data for {commodity} in {state}"
        if district:
            market_context += f", {district}"
        market_context += ":\n"
        
        # Format market data
        for i, item in enumerate(filtered_data[:10]):  # Limit to 10 items for context size
            market = item.get('market') or item.get('Market', 'Unknown')
            price = item.get('modal_price') or item.get('Modal_Price', 'Unknown')
            variety = item.get('variety') or item.get('Variety', 'Unknown')
            arrival_date = item.get('arrival_date') or item.get('Arrival_Date', 'Unknown')
            market_context += f"{i+1}. Market: {market}, Variety: {variety}, Price: ₹{price}/quintal, Date: {arrival_date}\n"
        
        # Add farmer profile context if available
        farmer_context = ""
        if farmer_profile:
            farmer_context = "Farmer details:\n"
            farmer_context += f"- Location: {farmer_profile.get('village', '')}, {farmer_profile.get('district', '')}\n"
            farmer_context += f"- Land size: {farmer_profile.get('land_size', 'Unknown')} acres\n"
            farmer_context += f"- Current crops: {', '.join(farmer_profile.get('crops', []))}\n"
            farmer_context += f"- Transportation access: {farmer_profile.get('has_transportation', 'Unknown')}\n"
        
        # Create voice-friendly prompt for market insights
        prompt = (
            "You are a friendly voice assistant helping farmers with market prices. "
            f"Give a SHORT, conversational response about {commodity} prices. "
            "Speak naturally like you're advising a friend. Keep it under 40 words total.\n\n"
            f"{market_context}\n"
            f"{farmer_context}\n"
            "Focus on: current price, whether it's good/bad, and one simple selling tip."
        )
        
        data = {
            "contents": [
                {"role": "user", "parts": [{"text": prompt}]}
            ]
        }
        
        response = requests.post(GEMINI_API_URL, json=data)
        if response.status_code != 200:
            return {"recommendations": [f"AI service error: {response.text}"]}
            
        result = response.json()
        
        try:
            text = result['candidates'][0]['content']['parts'][0]['text']
            
            # Process the response into recommendations format
            lines = text.split('\n')
            recommendations = []
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                if line.startswith('- ') or line.startswith('• ') or (len(line) > 2 and line[0].isdigit() and line[1] == '.'):
                    clean_line = line.lstrip('- •').lstrip('0123456789').lstrip('.) ')
                    recommendations.append(clean_line)
            
            # If we couldn't extract structured recommendations, return the whole text
            if not recommendations:
                recommendations = [text]
                
            return {"recommendations": recommendations}
        
        except Exception as e:
            return {"recommendations": [f"Error parsing AI response: {e}"]}
            
    except Exception as e:
        return {"recommendations": [f"An error occurred: {str(e)}"]} 