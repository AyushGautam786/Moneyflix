from app.services.ticker import normalize_symbol


def test_normalize_symbol_strips_exchange_suffix():
    assert normalize_symbol("RELIANCE-EQ") == "RELIANCE"


def test_normalize_symbol_keeps_plain_ticker():
    assert normalize_symbol("AAPL") == "AAPL"
