"""
Fetches all instruments from Zerodha and builds a matched
NSE+BSE token map for every stock that trades on both exchanges.
"""

from kiteconnect import KiteConnect
from config.settings import ZERODHA_API_KEY, ZERODHA_ACCESS_TOKEN


def get_all_pairs() -> dict:
    """
    Returns dict: {symbol: {"nse": token, "bse": token}}
    for every EQ stock that exists on both NSE and BSE.
    """
    kite = KiteConnect(api_key=ZERODHA_API_KEY)
    kite.set_access_token(ZERODHA_ACCESS_TOKEN)

    nse_instruments = kite.instruments("NSE")
    bse_instruments = kite.instruments("BSE")

    nse_map = {
        i["tradingsymbol"]: i["instrument_token"]
        for i in nse_instruments
        if i["instrument_type"] == "EQ"
    }
    bse_map = {
        i["tradingsymbol"]: i["instrument_token"]
        for i in bse_instruments
        if i["instrument_type"] == "EQ"
    }

    # Only keep stocks that exist on both exchanges
    common = set(nse_map.keys()) & set(bse_map.keys())
    pairs = {
        sym: {"nse": nse_map[sym], "bse": bse_map[sym]}
        for sym in sorted(common)
    }
    return pairs
