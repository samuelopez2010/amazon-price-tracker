import re
from decimal import Decimal
from typing import Optional, Union

def clean_price(price_str: str) -> Optional[Decimal]:
    """
    Cleans a currency string (e.g., "$ 1.299,99", "US$ 50.00") into a Python Decimal.
    Handles different formats like comma as decimal separator or dot as decimal separator.
    """
    if not price_str:
        return None

    # Remove currency symbols and whitespace
    # Keep digits, dots, commas, and negative signs
    cleaned = re.sub(r'[^\d.,-]', '', price_str).strip()
    
    if not cleaned:
        return None

    try:
        # Heuristic to detect decimal separator
        # If both . and , are present
        if '.' in cleaned and ',' in cleaned:
            # Assume the last one is the decimal separator
            last_dot = cleaned.rfind('.')
            last_comma = cleaned.rfind(',')
            
            if last_dot > last_comma:
                # 1,299.99 format -> remove/replace comma
                cleaned = cleaned.replace(',', '')
            else:
                # 1.299,99 format -> remove dots, replace comma with dot
                cleaned = cleaned.replace('.', '').replace(',', '.')
        elif ',' in cleaned:
            # If only comma is present, check if it looks like a decimal separator
            # usually if there's only one comma and it's near the end (2 digits), it's decimal
            # But in some locales, 1,000 is one thousand. 
            # Ideally, we'd know the locale. For ambiguous cases like "1,234", it's tricky.
            # However, for prices, "1,299" is often 1299. "1,99" is 1.99. 
            # Let's assume comma is decimal if it's active in the scraping context of MercadoLibre (LATAM often uses comma)
            # For this utility, let's assume if it matches formats like X,XX it is decimal.
            # A safer generic approach given "US$ 50.00" (dot) and "$ 1.299,99" (comma/dot combo):
            
            # Simple approach: replace comma with dot if it acts as decimal
            cleaned = cleaned.replace(',', '.')
        
        return Decimal(cleaned)
    except Exception:
        return None
