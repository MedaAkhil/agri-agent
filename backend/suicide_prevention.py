import requests
import json

# Vapi API endpoint for creating a call
url = "https://api.vapi.ai/call"

# Your Vapi API key
api_key = "57a95637-1067-45f3-9433-62411e5039c2"

# Request headers
headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

# Request body
payload = {
    "assistantId": "8e15c2e7-28e9-4c81-bf15-d129133aca1e",
    "customer": {
        "number": "‪+919390539323‬"  # Recipient's phone number in E.164 format (India)
    },
    "type": "outboundPhoneCall",
    "phoneNumber": {
        "twilioAccountSid": "AC36a9b107d849c84e0ec22e2b82c1d262",  # Replace with your Twilio Account SID
        "twilioAuthToken": "a207502a191cce4bc564f1923621c3b1",  # Replace with your Twilio Auth Token
        "twilioPhoneNumber": "‪+19853282229‬"  # Replace with your Twilio number (e.g., +1234567890)
    }
}

try:
    # Make the POST request to Vapi API
    response = requests.post(url, headers=headers, data=json.dumps(payload))
    
    # Check if the request was successful
    if response.status_code == 201:
        print("Call initiated successfully!")
        print("Response:", response.json())
    else:
        print(f"Failed to initiate call. Status code: {response.status_code}")
        print("Error:", response.text)

except Exception as e:
    print(f"An error occurred: {str(e)}")
