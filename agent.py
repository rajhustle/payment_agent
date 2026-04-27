"""
Payment Collection AI Agent
============================
A production-ready, state-machine-driven agent that handles end-to-end
payment collection: account lookup → identity verification → payment processing.

Author: Kaushal Raj
"""

import re
from enum import Enum, auto
from typing import Optional
from tools.api_client import lookup_account, process_payment
from tools.validators import (
    validate_card_number,
    validate_cvv,
    validate_expiry,
    validate_amount,
    validate_date,
)


# ─────────────────────────────────────────────
# State Machine Definition
# ─────────────────────────────────────────────

class State(Enum):
    GREET               = auto()  # Initial greeting, ask for account ID
    LOOKUP_ACCOUNT      = auto()  # Call lookup API
    VERIFY_NAME         = auto()  # Collect full name
    VERIFY_SECONDARY    = auto()  # Collect secondary factor (DOB / Aadhaar / Pincode)
    VERIFIED            = auto()  # Identity confirmed, show balance
    COLLECT_AMOUNT      = auto()  # Ask how much to pay
    COLLECT_CARD        = auto()  # Collect card details step-by-step
    PROCESS_PAYMENT     = auto()  # Call payment API
    DONE                = auto()  # Conversation closed (success or terminal failure)


MAX_VERIFY_RETRIES = 3   # Max attempts before locking out


# ─────────────────────────────────────────────
# Agent Class
# ─────────────────────────────────────────────

class Agent:
    """
    Conversational payment collection agent.
    Call agent.next(user_input) for each turn. Returns {"message": str}.
    """

    def __init__(self):
        self._reset()

    def _reset(self):
        """Full internal state reset."""
        self.state: State = State.GREET

        # Account data (from API)
        self.account_id: Optional[str] = None
        self.account: Optional[dict] = None       # raw lookup response (kept private)

        # Verification
        self.provided_name: Optional[str] = None
        self.verify_attempts: int = 0
        self.name_matched: bool = False

        # Payment
        self.payment_amount: Optional[float] = None
        self.card: dict = {}   # keys: cardholder_name, card_number, cvv, expiry_month, expiry_year

        # Card collection sub-step
        self.card_step: int = 0   # 0=number, 1=cvv, 2=expiry_month, 3=expiry_year, 4=name

    # ──────────────────────────────────────────
    # Public interface
    # ──────────────────────────────────────────

    def next(self, user_input: str) -> dict:
        """Process one conversational turn."""
        user_input = user_input.strip()

        # Guard: conversation already closed
        if self.state == State.DONE:
            return {"message": "This session has ended. Please start a new conversation to make another payment."}

        handler = {
            State.GREET:            self._handle_greet,
            State.LOOKUP_ACCOUNT:   self._handle_lookup,
            State.VERIFY_NAME:      self._handle_verify_name,
            State.VERIFY_SECONDARY: self._handle_verify_secondary,
            State.VERIFIED:         self._handle_verified,
            State.COLLECT_AMOUNT:   self._handle_collect_amount,
            State.COLLECT_CARD:     self._handle_collect_card,
            State.PROCESS_PAYMENT:  self._handle_process_payment,
        }.get(self.state)

        if handler is None:
            return {"message": "An unexpected error occurred. Please try again."}

        return {"message": handler(user_input)}

    # ──────────────────────────────────────────
    # State Handlers
    # ──────────────────────────────────────────

    def _handle_greet(self, user_input: str) -> str:
        """Extract account ID if already given, else ask for it."""
        account_id = self._extract_account_id(user_input)
        if account_id:
            self.account_id = account_id
            self.state = State.LOOKUP_ACCOUNT
            return self._do_lookup()
        else:
            self.state = State.LOOKUP_ACCOUNT
            return (
                "Hello! Welcome to the payment service. 👋\n\n"
                "To get started, please share your **Account ID** (e.g., ACC1001)."
            )

    def _handle_lookup(self, user_input: str) -> str:
        """Accept account ID and perform lookup."""
        if not self.account_id:
            account_id = self._extract_account_id(user_input)
            if not account_id:
                return (
                    "I couldn't find an account ID in your message. "
                    "Please provide your account ID (e.g., ACC1001)."
                )
            self.account_id = account_id
        return self._do_lookup()

    def _do_lookup(self) -> str:
        """Call lookup API and transition state."""
        result = lookup_account(self.account_id)

        if result.get("error_code") == "account_not_found":
            self.account_id = None
            return (
                "❌ I couldn't find an account with that ID. "
                "Please double-check and provide a valid Account ID."
            )

        if "error" in result:
            # Network / server error — stay in same state
            return (
                "⚠️ I'm having trouble connecting to our system right now. "
                "Please try again in a moment."
            )

        self.account = result
        self.state = State.VERIFY_NAME
        return (
            f"Account found. For security, I need to verify your identity before proceeding.\n\n"
            f"Please provide your **full name** as registered with this account."
        )

    def _handle_verify_name(self, user_input: str) -> str:
        """Collect name and check exact match."""
        name = self._clean_name(user_input)
        if not name:
            return "Please enter your full name to continue."

        # Check if name already volunteered and correct
        if name == self.account["full_name"]:
            self.provided_name = name
            self.name_matched = True
            self.state = State.VERIFY_SECONDARY
            return (
                "✅ Name confirmed.\n\n"
                "Please provide **one** of the following for additional verification:\n"
                "• Date of birth (format: YYYY-MM-DD)\n"
                "• Last 4 digits of your Aadhaar\n"
                "• Your pincode"
            )
        else:
            self.verify_attempts += 1
            if self.verify_attempts >= MAX_VERIFY_RETRIES:
                self.state = State.DONE
                return (
                    "🔒 Verification failed after multiple attempts. "
                    "For security, this session has been locked. "
                    "Please contact customer support for assistance."
                )
            remaining = MAX_VERIFY_RETRIES - self.verify_attempts
            return (
                f"❌ That name doesn't match our records. "
                f"Please enter your full name exactly as registered. "
                f"({remaining} attempt(s) remaining)"
            )

    def _handle_verify_secondary(self, user_input: str) -> str:
        """Check secondary factor: DOB, Aadhaar last 4, or Pincode."""
        raw = user_input.strip()
        account = self.account
        matched = False

        # Try DOB match (strict YYYY-MM-DD)
        if re.match(r'^\d{4}-\d{2}-\d{2}$', raw):
            if validate_date(raw) and raw == account["dob"]:
                matched = True
            elif not validate_date(raw):
                return (
                    "❌ That doesn't appear to be a valid date. "
                    "Please use YYYY-MM-DD format (e.g., 1990-05-14)."
                )

        # Try Aadhaar last 4 (exactly 4 digits)
        elif re.match(r'^\d{4}$', raw):
            if raw == account["aadhaar_last4"]:
                matched = True

        # Try Pincode (6 digits)
        elif re.match(r'^\d{6}$', raw):
            if raw == account["pincode"]:
                matched = True

        # Could be DOB in wrong format — give a hint
        elif re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}', raw):
            return (
                "Please use **YYYY-MM-DD** format for date of birth (e.g., 1990-05-14)."
            )

        if matched:
            self.state = State.VERIFIED
            balance = self.account["balance"]
            if balance == 0:
                self.state = State.DONE
                return (
                    f"✅ Identity verified successfully.\n\n"
                    f"Your current outstanding balance is ₹0.00. There is nothing to pay at this time.\n\n"
                    f"Thank you for contacting us. Have a great day!"
                )
            return (
                f"✅ Identity verified successfully.\n\n"
                f"Your outstanding balance is **₹{balance:,.2f}**.\n\n"
                f"How much would you like to pay? "
                f"You can pay the full amount or a partial amount (up to ₹{balance:,.2f})."
            )
        else:
            self.verify_attempts += 1
            if self.verify_attempts >= MAX_VERIFY_RETRIES:
                self.state = State.DONE
                return (
                    "🔒 Verification failed after multiple attempts. "
                    "For security, this session has been locked. "
                    "Please contact customer support for assistance."
                )
            remaining = MAX_VERIFY_RETRIES - self.verify_attempts
            return (
                f"❌ That didn't match our records. Please try another verification option:\n"
                f"• Date of birth (YYYY-MM-DD)\n"
                f"• Last 4 digits of Aadhaar\n"
                f"• Pincode\n"
                f"({remaining} attempt(s) remaining)"
            )

    def _handle_verified(self, user_input: str) -> str:
        """Redirect to amount collection after verification if user types something."""
        # User might just confirm — push to amount
        self.state = State.COLLECT_AMOUNT
        return self._handle_collect_amount(user_input)

    def _handle_collect_amount(self, user_input: str) -> str:
        """Parse and validate payment amount."""
        amount = self._extract_amount(user_input)

        if amount is None:
            return (
                f"Please enter the amount you'd like to pay "
                f"(up to ₹{self.account['balance']:,.2f}). For example: 500 or 1250.75"
            )

        error = validate_amount(amount, self.account["balance"])
        if error:
            return f"❌ {error} Please enter a valid amount."

        self.payment_amount = amount
        self.state = State.COLLECT_CARD
        self.card_step = 0
        return (
            f"You've chosen to pay ₹{amount:,.2f}. "
            f"I'll now collect your card details securely.\n\n"
            f"Please enter your **16-digit card number**:"
        )

    def _handle_collect_card(self, user_input: str) -> str:
        """Step-by-step card detail collection."""
        raw = user_input.strip()

        if self.card_step == 0:
            # Card number
            digits = re.sub(r'[\s\-]', '', raw)
            error = validate_card_number(digits)
            if error:
                return f"❌ {error}\nPlease enter your 16-digit card number:"
            self.card["card_number"] = digits
            self.card_step = 1
            return "Got it. Please enter your **CVV** (3 or 4 digits on the back of your card):"

        elif self.card_step == 1:
            # CVV
            cvv = re.sub(r'\s', '', raw)
            error = validate_cvv(cvv)
            if error:
                return f"❌ {error}\nPlease enter your CVV:"
            self.card["cvv"] = cvv
            self.card_step = 2
            return "Please enter your card's **expiry month** (MM, e.g., 06 for June):"

        elif self.card_step == 2:
            # Expiry month
            month_raw = re.sub(r'\s', '', raw)
            if not re.match(r'^\d{1,2}$', month_raw) or not (1 <= int(month_raw) <= 12):
                return "❌ Invalid month. Please enter a month between 01 and 12:"
            self.card["expiry_month"] = int(month_raw)
            self.card_step = 3
            return "Please enter your card's **expiry year** (YYYY, e.g., 2027):"

        elif self.card_step == 3:
            # Expiry year
            year_raw = re.sub(r'\s', '', raw)
            if not re.match(r'^\d{4}$', year_raw):
                return "❌ Invalid year. Please enter a 4-digit year (e.g., 2027):"
            expiry_error = validate_expiry(self.card["expiry_month"], int(year_raw))
            if expiry_error:
                return f"❌ {expiry_error}\nPlease re-enter the expiry month (MM):"
                self.card_step = 2  # reset to month
            self.card["expiry_year"] = int(year_raw)
            self.card_step = 4
            return "Please enter the **cardholder name** as printed on your card:"

        elif self.card_step == 4:
            # Cardholder name
            name = raw.strip()
            if not name or len(name) < 2:
                return "Please enter the cardholder name as it appears on your card:"
            self.card["cardholder_name"] = name
            self.state = State.PROCESS_PAYMENT
            # Show summary before charging
            return (
                f"Thank you. Here's a summary of your payment:\n\n"
                f"  • Amount: ₹{self.payment_amount:,.2f}\n"
                f"  • Card: **** **** **** {self.card['card_number'][-4:]}\n"
                f"  • Cardholder: {self.card['cardholder_name']}\n"
                f"  • Expiry: {self.card['expiry_month']:02d}/{self.card['expiry_year']}\n\n"
                f"Type **confirm** to proceed with the payment, or **cancel** to abort."
            )

        return "Something went wrong collecting card details. Please try again."

    def _handle_process_payment(self, user_input: str) -> str:
        """Confirm and process payment."""
        intent = user_input.strip().lower()

        if intent in ("cancel", "no", "abort", "stop"):
            self.state = State.DONE
            return (
                "Payment cancelled. No charges have been made. "
                "Thank you for using our payment service. Have a great day!"
            )

        if intent not in ("confirm", "yes", "ok", "proceed", "y"):
            return (
                "Please type **confirm** to proceed with the payment, "
                "or **cancel** to abort."
            )

        # Build payload
        payload = {
            "account_id": self.account_id,
            "amount": self.payment_amount,
            "payment_method": {
                "type": "card",
                "card": {
                    "cardholder_name": self.card["cardholder_name"],
                    "card_number": self.card["card_number"],
                    "cvv": self.card["cvv"],
                    "expiry_month": self.card["expiry_month"],
                    "expiry_year": self.card["expiry_year"],
                }
            }
        }

        result = process_payment(payload)

        if result.get("success"):
            txn_id = result.get("transaction_id", "N/A")
            self.state = State.DONE
            return (
                f"✅ **Payment Successful!**\n\n"
                f"  • Amount Paid: ₹{self.payment_amount:,.2f}\n"
                f"  • Transaction ID: {txn_id}\n"
                f"  • Card: **** **** **** {self.card['card_number'][-4:]}\n\n"
                f"Please save your transaction ID for reference. "
                f"Thank you for your payment! Have a great day. 😊"
            )

        # Payment failed — interpret error code
        error_code = result.get("error_code", "unknown_error")
        error_messages = {
            "insufficient_balance": (
                f"❌ The amount ₹{self.payment_amount:,.2f} exceeds your outstanding balance. "
                f"Please start again with a valid amount.",
                True  # terminal — balance issue
            ),
            "invalid_card": (
                "❌ Your card number appears to be invalid (failed verification). "
                "Please check and re-enter your card details.",
                False
            ),
            "invalid_cvv": (
                "❌ The CVV entered is incorrect. Please re-enter your card CVV:",
                False
            ),
            "invalid_expiry": (
                "❌ The card expiry date is invalid or the card has expired. "
                "Please re-enter your card details.",
                False
            ),
            "invalid_amount": (
                "❌ The payment amount is invalid. Please start again with a valid amount.",
                True
            ),
        }

        message, is_terminal = error_messages.get(
            error_code,
            (f"❌ Payment failed ({error_code}). Please try again or contact support.", True)
        )

        if is_terminal:
            self.state = State.DONE
            return message + "\n\nThis session has ended. Please start a new conversation."
        else:
            # Retryable — go back to card collection
            self.state = State.COLLECT_CARD
            self.card = {}
            self.card_step = 0
            return message + "\n\nPlease re-enter your **16-digit card number**:"

    # ──────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────

    def _extract_account_id(self, text: str) -> Optional[str]:
        """Extract account ID pattern like ACC1001 from text."""
        match = re.search(r'\bACC\d{4}\b', text, re.IGNORECASE)
        return match.group(0).upper() if match else None

    def _extract_amount(self, text: str) -> Optional[float]:
        """Extract a numeric amount from user input."""
        # Handle "full", "all", "total", "everything"
        if re.search(r'\b(full|all|total|everything|complete)\b', text, re.IGNORECASE):
            return float(self.account["balance"])

        # Extract number with optional ₹, Rs, commas
        clean = re.sub(r'[₹,Rrs\s]', '', text, flags=re.IGNORECASE)
        match = re.search(r'\d+(\.\d+)?', clean)
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                return None
        return None

    def _clean_name(self, text: str) -> str:
        """Strip common preamble like 'my name is', 'I am', etc."""
        cleaned = re.sub(
            r'^(my name is|i am|it\'?s|name[:\s]+|i\'m)\s*',
            '', text, flags=re.IGNORECASE
        ).strip()
        # Remove punctuation at end
        cleaned = re.sub(r'[.,!?]+$', '', cleaned).strip()
        return cleaned
