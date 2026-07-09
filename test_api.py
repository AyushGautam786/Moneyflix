import os
import pyotp
import requests
from dotenv import load_dotenv
from SmartApi import SmartConnect

def test_angel():
    load_dotenv()
    api_key = os.getenv("ANGEL_API_KEY")
    client_id = os.getenv("ANGEL_CLIENT_ID")
    password = os.getenv("ANGEL_PASSWORD")
    totp_secret = os.getenv("ANGEL_TOTP_SECRET")

    smartApi = SmartConnect(api_key)
    totp = pyotp.TOTP(totp_secret).now()
    
    data = smartApi.generateSession(client_id, password, totp)
    if not data or 'data' not in data:
        print("Login failed:", data)
        return
        
    jwt_token = data['data']['jwtToken']
    
    url = "https://apiconnect.angelone.in/rest/secure/angelbroking/market/v1/quote"
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-UserType": "USER",
        "X-SourceID": "WEB",
        "X-ClientLocalIP": "127.0.0.1",
        "X-ClientPublicIP": "106.193.147.98",
        "X-MACAddress": "b1:a0:2c:37:14:77",
        "X-PrivateKey": api_key
    }
    
    payload = {
        "mode": "QUOTE",
        "exchangeTokens": {
            "NSE": ["1594"]
        }
    }
    
    print("Making raw request...")
    res = requests.post(url, json=payload, headers=headers)
    print(f"Status: {res.status_code}")
    print(f"Headers: {res.headers}")
    print(f"Text: {res.text!r}")

if __name__ == "__main__":
    test_angel()
