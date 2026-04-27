# Payment Collection AI Agent

A production-ready, state-machine-driven conversational agent that handles end-to-end payment collection: account lookup → identity verification → card payment processing.

---

## Setup & Run

### 1. Install dependencies

```bash
cd payment_agent
pip install -r requirements.txt
```

### 2. Run interactively (CLI)

```bash
python run_agent.py
```

### 3. Run the evaluation/test suite

```bash
python tests/test_agent.py
# or with pytest for detailed output:
pytest tests/test_agent.py -v
```

---

## Project Structure

```
payment_agent/
├── agent.py              # Core Agent class (state machine)
├── run_agent.py          # Interactive CLI
├── requirements.txt
├── README.md
├── tools/
│   ├── __init__.py
│   ├── api_client.py     # Lookup + payment API wrappers
│   └── validators.py     # Card, amount, date validators
└── tests/
    └── test_agent.py     # 28 test cases + metrics reporter
```

---

## Sample Conversations

### 1. Successful End-to-End Payment

```
Agent: Hello! Welcome to the payment service. 👋
       To get started, please share your Account ID (e.g., ACC1001).

You:   ACC1001

Agent: Account found. For security, I need to verify your identity before proceeding.
       Please provide your full name as registered with this account.

You:   Nithin Jain

Agent: ✅ Name confirmed.
       Please provide one of the following for additional verification:
       • Date of birth (format: YYYY-MM-DD)
       • Last 4 digits of your Aadhaar
       • Your pincode

You:   1990-05-14

Agent: ✅ Identity verified successfully.
       Your outstanding balance is ₹1,250.75.
       How much would you like to pay? You can pay the full amount or a partial amount.

You:   500

Agent: You've chosen to pay ₹500.00. I'll now collect your card details securely.
       Please enter your 16-digit card number:

You:   4532015112830366

Agent: Got it. Please enter your CVV (3 or 4 digits on the back of your card):

You:   123

Agent: Please enter your card's expiry month (MM, e.g., 06 for June):

You:   12

Agent: Please enter your card's expiry year (YYYY, e.g., 2027):

You:   2027

Agent: Please enter the cardholder name as printed on your card:

You:   Nithin Jain

Agent: Thank you. Here's a summary of your payment:
       • Amount: ₹500.00
       • Card: **** **** **** 0366
       • Cardholder: Nithin Jain
       • Expiry: 12/2027

       Type confirm to proceed with the payment, or cancel to abort.

You:   confirm

Agent: ✅ Payment Successful!
       • Amount Paid: ₹500.00
       • Transaction ID: txn_1762510325322_l1fl4oy
       • Card: **** **** **** 0366

       Please save your transaction ID for reference.
       Thank you for your payment! Have a great day. 😊
```

---

### 2. Verification Failure — Exhausted Retries

```
Agent: Hello! Welcome to the payment service. 👋
       Please share your Account ID.

You:   ACC1001

Agent: Account found. Please provide your full name as registered.

You:   Nithin Kumar

Agent: ❌ That name doesn't match our records.
       Please enter your full name exactly as registered. (2 attempt(s) remaining)

You:   N Jain

Agent: ❌ That name doesn't match our records. (1 attempt(s) remaining)

You:   Nithin J

Agent: 🔒 Verification failed after multiple attempts.
       For security, this session has been locked.
       Please contact customer support for assistance.
```

---

### 3. Payment Failure — Invalid Card

```
[After successful verification and amount entry...]

Agent: Please enter your 16-digit card number:

You:   1234567890123456

Agent: ❌ Card number is invalid (failed checksum). Please double-check the number.
       Please enter your 16-digit card number:

You:   4532015112830366

[...proceeds through CVV, expiry, name, confirm...]

Agent: ❌ Your card number appears to be invalid (failed verification).
       Please check and re-enter your card details.
       Please re-enter your 16-digit card number:
```

---

### 4. Edge Case — Leap Year DOB (ACC1004)

```
You:   ACC1004

Agent: Account found. Please provide your full name.

You:   Rahul Mehta

Agent: ✅ Name confirmed. Please provide one of: DOB, Aadhaar last 4, or Pincode.

You:   1988-02-29

Agent: ✅ Identity verified successfully.
       [1988 is a leap year — 02-29 is valid ✓]

--- If user had entered 1987-02-29 instead: ---

Agent: ❌ That doesn't appear to be a valid date.
       Please use YYYY-MM-DD format (e.g., 1990-05-14).
       [1987 is NOT a leap year — date is rejected before comparison ✓]
```

---

### 5. Edge Case — Zero Balance Account (ACC1003)

```
[After verifying Priya Agarwal...]

Agent: ✅ Identity verified successfully.
       Your current outstanding balance is ₹0.00.
       There is nothing to pay at this time.
       Thank you for contacting us. Have a great day!
```

---

## Design Document

### Architecture Overview

The agent is built as a **finite state machine (FSM)** with 8 states:

```
GREET → LOOKUP_ACCOUNT → VERIFY_NAME → VERIFY_SECONDARY
      → VERIFIED → COLLECT_AMOUNT → COLLECT_CARD → PROCESS_PAYMENT → DONE
```

Each call to `agent.next(user_input)` dispatches to the handler for the current state. State transitions are deterministic and driven entirely by the outcome of each step (user input validity, API responses, verification results).

**Key components:**
- `agent.py` — FSM core, all conversation logic
- `tools/api_client.py` — Thin HTTP wrappers with full error handling (timeouts, connection errors, unexpected status codes)
- `tools/validators.py` — Pure functions for card number (Luhn), CVV, expiry date, amount, and calendar date validation
- `tests/test_agent.py` — 28 test cases with a custom metrics reporter

---

### Key Design Decisions

**1. Rule-based verification, not LLM-driven**

Verification is implemented with strict string comparison and regex — not an LLM judgment call. This is intentional: identity verification must be deterministic, auditable, and not susceptible to prompt injection or LLM hallucination. An LLM might be convinced that "nithin jain" matches "Nithin Jain" — a rule-based check won't be.

**2. Retry limit spans both verification steps**

The `verify_attempts` counter is shared across name and secondary factor steps. This means if a user fails name once and secondary factor twice, they hit the limit on the third wrong attempt regardless of which step it occurred in. This is stricter and prevents a strategy of exhausting secondary retries after a wrong name.

**3. Client-side validation before API calls**

Card number (Luhn check), CVV length, expiry date, and amount range are all validated locally before calling `process-payment`. This prevents unnecessary API calls and gives users faster, more specific error messages.

**4. Card collection is step-by-step, not free-form**

Instead of asking for all card details at once, the agent collects them one field at a time. This reduces user error, makes retry handling precise (re-ask only the failing field), and avoids complex multi-field parsing.

**5. Leap year handling**

The `validate_date()` function uses Python's `datetime.date()` constructor, which natively raises `ValueError` for invalid dates including Feb 29 on non-leap years. ACC1004's DOB `1988-02-29` is valid (1988 is a leap year); `1987-02-29` would be correctly rejected.

**6. Sensitive data never surfaced**

Account fields (DOB, Aadhaar, pincode) are stored only in `self.account` which is internal state. The agent never echoes these values back to the user in any message. Even on successful verification, the agent only confirms success — it doesn't repeat what the user entered.

---

### Tradeoffs Accepted

| Tradeoff | Decision | Reason |
|---|---|---|
| Step-by-step card vs. one-shot | Step-by-step | Cleaner error handling, better UX on mobile |
| Shared vs. per-step retry counter | Shared | Stricter security posture |
| No fuzzy name matching | Strict match | Assignment requirement; reduces false positives |
| No persistence | In-memory only | Assignment scope; production would use encrypted session store |
| No async API calls | Synchronous | Simplicity; production would use async for better timeout handling |

---

### What I Would Improve With More Time

1. **Async API calls** — Use `httpx` with `asyncio` for non-blocking API calls and better timeout management
2. **Structured logging** — Log state transitions and API call outcomes (without sensitive data) for observability
3. **Session expiry** — Add a timeout that locks the session after inactivity
4. **Retry backoff** — For network errors on API calls, implement exponential backoff before surfacing the error to the user
5. **Amount confirmation for large payments** — Add an extra confirmation step for payments above a threshold
6. **Multi-language support** — Internationalize messages for Hindi, Tamil etc. given the Indian market context
7. **Card type detection** — Detect Visa/Mastercard/Amex from card number prefix to set correct CVV length expectation upfront

---

## Evaluation Approach

### Test Coverage (28 cases)

| Category | Tests | What's Measured |
|---|---|---|
| Happy Path | TC01–TC06 | Full successful payments via all 3 secondary factors, cancel flow, account ID in greeting |
| Verification Failure | TC07–TC13 | Wrong name, name lockout, wrong secondary, secondary lockout, case sensitivity, 404, wrong DOB format |
| Payment Failure | TC14–TC18 | Invalid card (retryable), invalid CVV (retryable), insufficient balance (terminal), expired card (retryable), client-side card validation |
| Edge Cases | TC19–TC28 | Zero balance, leap year valid/invalid, partial payment, amount > balance, long name, network error, session after DONE, name with preamble, zero amount |

### Metrics

- **Pass rate**: Tests passed / total tests (target: 100%)
- **State correctness**: Agent is in expected state after each key turn
- **Error surfacing**: Correct error messages for each API error code
- **Security compliance**: Sensitive data never appears in agent messages
- **Retry enforcement**: Lockout triggers at exactly MAX_VERIFY_RETRIES

### Where the Agent Could Struggle

- **Ambiguous amounts**: "Pay five hundred rupees" (text, not digits) — currently not handled; user would get a re-prompt
- **Combined input**: User provides all card details in one message — agent parses only the first step
- **Very long sessions**: No session timeout — a session left mid-flow stays alive indefinitely
- **API rate limiting**: No backoff logic for repeated API failures

---

## Author
Kaushal Raj
