"""
Zerodha daily login helper.

Run this script once each morning to get a fresh access token:
    python data/zerodha_auth.py

Then paste the printed access token into config/settings.py → ZERODHA_ACCESS_TOKEN.

How it works:
  1. Opens the Zerodha login URL in your browser
  2. After you log in, Zerodha redirects to your redirect URL with ?request_token=...
  3. Paste that request_token here → script prints your access token
"""

import webbrowser
from kiteconnect import KiteConnect
from config.settings import ZERODHA_API_KEY


def generate_access_token():
    kite = KiteConnect(api_key=ZERODHA_API_KEY)
    login_url = kite.login_url()

    print("\nStep 1: Opening Zerodha login in your browser...")
    print(f"        URL: {login_url}\n")
    webbrowser.open(login_url)

    print("Step 2: After login, Zerodha redirects to your redirect URL.")
    print("        Copy the 'request_token' value from the redirect URL.\n")
    request_token = input("Paste request_token here: ").strip()

    data = kite.generate_session(request_token, api_secret="<YOUR_API_SECRET>")
    access_token = data["access_token"]

    print(f"\nAccess token: {access_token}")
    print("\nPaste this into config/settings.py → ZERODHA_ACCESS_TOKEN")
    return access_token


if __name__ == "__main__":
    generate_access_token()
