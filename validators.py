"""
Input validators for card details and payment amounts.
All functions return None on success, or an error string on failure.
"""

import re
from datetime import date
from typing import Optional
import calendar


def validate_card_number(digits: str) -> Optional[str]:
    """
    Validates card number:
    - Must be 13–19 digits
    - Must pass Luhn algorithm
    - Must not be masked (no * or X)
    """
    if not re.match(r'^\d{13,19}$', digits):
        return "Card number must be 13–19 digits with no spaces or special characters."

    if not _luhn_check(digits):
        return "Card number is invalid (failed checksum). Please double-check the number."

    return None


def validate_cvv(cvv: str) -> Optional[str]:
    """CVV must be 3 or 4 digits."""
    if not re.match(r'^\d{3,4}$', cvv):
        return "CVV must be 3 or 4 digits."
    return None


def validate_expiry(month: int, year: int) -> Optional[str]:
    """Expiry must be a valid future date."""
    if not (1 <= month <= 12):
        return "Expiry month must be between 01 and 12."

    today = date.today()
    # Card is valid through end of expiry month
    last_day = calendar.monthrange(year, month)[1]
    expiry_date = date(year, month, last_day)

    if expiry_date < today:
        return "This card has expired. Please use a valid card."

    if year > today.year + 20:
        return "Expiry year seems too far in the future. Please check."

    return None


def validate_amount(amount: float, balance: float) -> Optional[str]:
    """
    Amount must be:
    - Positive
    - No more than 2 decimal places
    - Not exceed the account balance
    """
    if amount <= 0:
        return "Amount must be greater than zero."

    # Check decimal places — avoid floating point issues
    amount_str = f"{amount:.10f}".rstrip('0')
    if '.' in amount_str:
        decimals = len(amount_str.split('.')[1])
        if decimals > 2:
            return "Amount cannot have more than 2 decimal places."

    if amount > balance:
        return f"Amount ₹{amount:,.2f} exceeds outstanding balance of ₹{balance:,.2f}."

    return None


def validate_date(date_str: str) -> bool:
    """
    Returns True if date_str is a real calendar date in YYYY-MM-DD format.
    Handles leap year edge cases (e.g., 1988-02-29 is valid — 1988 is a leap year).
    """
    try:
        parts = date_str.split("-")
        if len(parts) != 3:
            return False
        year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
        date(year, month, day)  # raises ValueError for invalid dates
        return True
    except (ValueError, AttributeError):
        return False


def _luhn_check(number: str) -> bool:
    """Standard Luhn algorithm checksum."""
    digits = [int(d) for d in number]
    digits.reverse()
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0
