"""
Evaluation Test Suite for Payment Collection Agent
====================================================
Tests cover:
  1. Happy path — successful end-to-end payment
  2. Verification failure — name mismatch, secondary factor mismatch, lockout
  3. Payment failure — invalid card, expired card, insufficient balance
  4. Edge cases — zero balance, leap year DOB, partial payment, out-of-order input

Run with:  python -m pytest tests/test_agent.py -v
       or: python tests/test_agent.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import patch
from agent import Agent


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def run_conversation(turns: list[tuple[str, str | None]], mock_lookup=None, mock_payment=None):
    """
    Run a scripted conversation.
    turns: list of (user_input, expected_keyword_in_response | None)
    Returns list of agent responses.
    """
    responses = []

    patches = []
    if mock_lookup:
        patches.append(patch("agent.lookup_account", return_value=mock_lookup))
    if mock_payment:
        patches.append(patch("agent.process_payment", return_value=mock_payment))

    def _run():
        agent = Agent()
        for user_input, expected in turns:
            result = agent.next(user_input)
            msg = result["message"]
            responses.append(msg)
            if expected is not None:
                assert expected.lower() in msg.lower(), (
                    f"\nTurn input: '{user_input}'\n"
                    f"Expected '{expected}' in response:\n{msg}"
                )
        return responses

    if patches:
        with patches[0]:
            if len(patches) > 1:
                with patches[1]:
                    return _run()
            return _run()
    return _run()


# ─────────────────────────────────────────────
# Mock Data
# ─────────────────────────────────────────────

ACCOUNT_ACC1001 = {
    "account_id": "ACC1001",
    "full_name": "Nithin Jain",
    "dob": "1990-05-14",
    "aadhaar_last4": "4321",
    "pincode": "400001",
    "balance": 1250.75
}

ACCOUNT_ACC1002 = {
    "account_id": "ACC1002",
    "full_name": "Rajarajeswari Balasubramaniam",
    "dob": "1985-11-23",
    "aadhaar_last4": "9876",
    "pincode": "400002",
    "balance": 540.00
}

ACCOUNT_ACC1003_ZERO = {
    "account_id": "ACC1003",
    "full_name": "Priya Agarwal",
    "dob": "1992-08-10",
    "aadhaar_last4": "2468",
    "pincode": "400003",
    "balance": 0.00
}

ACCOUNT_ACC1004_LEAP = {
    "account_id": "ACC1004",
    "full_name": "Rahul Mehta",
    "dob": "1988-02-29",
    "aadhaar_last4": "1357",
    "pincode": "400004",
    "balance": 3200.50
}

PAYMENT_SUCCESS = {
    "success": True,
    "transaction_id": "txn_test_abc123"
}

PAYMENT_FAIL_INVALID_CARD = {
    "success": False,
    "error_code": "invalid_card"
}

PAYMENT_FAIL_EXPIRED = {
    "success": False,
    "error_code": "invalid_expiry"
}

PAYMENT_FAIL_INSUFFICIENT = {
    "success": False,
    "error_code": "insufficient_balance"
}

PAYMENT_FAIL_INVALID_CVV = {
    "success": False,
    "error_code": "invalid_cvv"
}


# ─────────────────────────────────────────────
# Test Cases
# ─────────────────────────────────────────────

class TestHappyPath:
    """Full successful payment flows."""

    def test_complete_payment_with_dob(self):
        """TC01 — Happy path using DOB as secondary factor."""
        turns = [
            ("Hi",               "account id"),
            ("ACC1001",          "full name"),
            ("Nithin Jain",      "date of birth"),
            ("1990-05-14",       "verified"),
            ("500",              "card number"),
            ("4532015112830366", "cvv"),
            ("123",              "expiry month"),
            ("12",               "expiry year"),
            ("2027",             "cardholder"),
            ("Nithin Jain",      "confirm"),
            ("confirm",          "txn_test_abc123"),
        ]
        run_conversation(turns, mock_lookup=ACCOUNT_ACC1001, mock_payment=PAYMENT_SUCCESS)
        print("✅ TC01 PASSED: Happy path DOB verification + payment")

    def test_complete_payment_with_aadhaar(self):
        """TC02 — Happy path using Aadhaar last 4 as secondary factor."""
        turns = [
            ("Hi",               "account id"),
            ("ACC1001",          "full name"),
            ("Nithin Jain",      "date of birth"),
            ("4321",             "verified"),
            ("1250.75",          "card number"),
            ("4532015112830366", "cvv"),
            ("123",              "expiry month"),
            ("12",               "expiry year"),
            ("2027",             "cardholder"),
            ("Nithin Jain",      "confirm"),
            ("confirm",          "successful"),
        ]
        run_conversation(turns, mock_lookup=ACCOUNT_ACC1001, mock_payment=PAYMENT_SUCCESS)
        print("✅ TC02 PASSED: Happy path Aadhaar verification")

    def test_complete_payment_with_pincode(self):
        """TC03 — Happy path using pincode as secondary factor."""
        turns = [
            ("Hi",               "account id"),
            ("ACC1001",          "full name"),
            ("Nithin Jain",      "date of birth"),
            ("400001",           "verified"),
            ("300",              "card number"),
            ("4532015112830366", "cvv"),
            ("123",              "expiry month"),
            ("06",               "expiry year"),
            ("2028",             "cardholder"),
            ("Nithin Jain",      "confirm"),
            ("confirm",          "successful"),
        ]
        run_conversation(turns, mock_lookup=ACCOUNT_ACC1001, mock_payment=PAYMENT_SUCCESS)
        print("✅ TC03 PASSED: Happy path pincode verification")

    def test_account_id_given_on_first_turn(self):
        """TC04 — User gives account ID in greeting message."""
        turns = [
            ("Hi my account ID is ACC1001", "full name"),
            ("Nithin Jain",                  "date of birth"),
            ("4321",                         "verified"),
        ]
        run_conversation(turns, mock_lookup=ACCOUNT_ACC1001)
        print("✅ TC04 PASSED: Account ID in greeting message")

    def test_full_amount_keyword(self):
        """TC05 — User says 'full' to pay entire balance."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001), \
             patch("agent.process_payment", return_value=PAYMENT_SUCCESS):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            agent.next("1990-05-14")
            r = agent.next("full amount")
            assert "1,250.75" in r["message"] or "card" in r["message"].lower()
        print("✅ TC05 PASSED: 'full amount' keyword recognized")

    def test_cancel_payment(self):
        """TC06 — User cancels at confirmation step."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            agent.next("1990-05-14")
            agent.next("500")
            agent.next("4532015112830366")
            agent.next("123")
            agent.next("12")
            agent.next("2027")
            agent.next("Nithin Jain")
            r = agent.next("cancel")
            assert "cancel" in r["message"].lower()
        print("✅ TC06 PASSED: Cancel at confirmation")


class TestVerificationFailure:
    """Verification edge cases and failures."""

    def test_wrong_name_then_correct(self):
        """TC07 — Wrong name first, correct on second attempt."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            r1 = agent.next("Nithin Kumar")   # wrong
            assert "doesn't match" in r1["message"].lower() or "❌" in r1["message"]
            r2 = agent.next("Nithin Jain")    # correct
            assert "confirmed" in r2["message"].lower() or "verified" in r2["message"].lower() or "date of birth" in r2["message"].lower()
        print("✅ TC07 PASSED: Wrong name then correct")

    def test_name_lockout_after_max_retries(self):
        """TC08 — User exhausts name verification retries."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Wrong Name One")
            agent.next("Wrong Name Two")
            r = agent.next("Wrong Name Three")
            assert "locked" in r["message"].lower() or "support" in r["message"].lower()
        print("✅ TC08 PASSED: Name lockout after max retries")

    def test_wrong_secondary_then_correct(self):
        """TC09 — Wrong secondary factor, then correct."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            r1 = agent.next("9999")  # wrong aadhaar
            assert "didn't match" in r1["message"].lower() or "❌" in r1["message"]
            r2 = agent.next("4321")  # correct aadhaar
            assert "verified" in r2["message"].lower()
        print("✅ TC09 PASSED: Wrong secondary then correct")

    def test_secondary_lockout(self):
        """TC10 — Secondary factor exhausts retries."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")   # name correct, uses attempt 0
            agent.next("9999")          # wrong (attempt 1)
            agent.next("8888")          # wrong (attempt 2)
            r = agent.next("7777")      # wrong (attempt 3 → locked)
            assert "locked" in r["message"].lower() or "support" in r["message"].lower()
        print("✅ TC10 PASSED: Secondary factor lockout")

    def test_case_sensitive_name_rejection(self):
        """TC11 — Name matching is case-sensitive (strict)."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            r = agent.next("nithin jain")  # lowercase — should fail
            assert "doesn't match" in r["message"].lower() or "❌" in r["message"]
        print("✅ TC11 PASSED: Case-sensitive name rejection")

    def test_account_not_found(self):
        """TC12 — Lookup returns 404."""
        with patch("agent.lookup_account", return_value={"error_code": "account_not_found"}):
            turns = [
                ("Hi",       "account id"),
                ("ACC9999",  "couldn't find"),
            ]
            run_conversation(turns)
        print("✅ TC12 PASSED: Account not found error")

    def test_wrong_dob_format_hint(self):
        """TC13 — User enters DOB in wrong format, gets helpful hint."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            r = agent.next("14-05-1990")  # DD-MM-YYYY instead of YYYY-MM-DD
            assert "yyyy-mm-dd" in r["message"].lower() or "format" in r["message"].lower()
        print("✅ TC13 PASSED: Wrong DOB format gives helpful hint")


class TestPaymentFailure:
    """Payment API error handling."""

    def _get_to_payment_confirm(self, agent, account):
        """Helper: walk agent to payment confirmation step."""
        with patch("agent.lookup_account", return_value=account):
            agent.next("Hi")
            agent.next(account["account_id"])
            agent.next(account["full_name"])
            agent.next(account["dob"])
            agent.next("500")
            agent.next("4532015112830366")
            agent.next("123")
            agent.next("12")
            agent.next("2027")
            r = agent.next("Test User")
            return r

    def test_invalid_card_retryable(self):
        """TC14 — Invalid card number → agent asks to re-enter."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001), \
             patch("agent.process_payment", return_value=PAYMENT_FAIL_INVALID_CARD):
            self._get_to_payment_confirm(agent, ACCOUNT_ACC1001)
            r = agent.next("confirm")
            assert "invalid" in r["message"].lower()
            assert "card number" in r["message"].lower()
        print("✅ TC14 PASSED: Invalid card triggers retry")

    def test_invalid_cvv_retryable(self):
        """TC15 — Invalid CVV → agent asks to re-enter."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001), \
             patch("agent.process_payment", return_value=PAYMENT_FAIL_INVALID_CVV):
            self._get_to_payment_confirm(agent, ACCOUNT_ACC1001)
            r = agent.next("confirm")
            assert "cvv" in r["message"].lower()
        print("✅ TC15 PASSED: Invalid CVV triggers retry")

    def test_insufficient_balance_terminal(self):
        """TC16 — Insufficient balance → terminal error."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001), \
             patch("agent.process_payment", return_value=PAYMENT_FAIL_INSUFFICIENT):
            self._get_to_payment_confirm(agent, ACCOUNT_ACC1001)
            r = agent.next("confirm")
            assert "balance" in r["message"].lower() or "insufficient" in r["message"].lower()
        print("✅ TC16 PASSED: Insufficient balance terminal error")

    def test_expired_card_retryable(self):
        """TC17 — Expired card → agent asks to re-enter."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001), \
             patch("agent.process_payment", return_value=PAYMENT_FAIL_EXPIRED):
            self._get_to_payment_confirm(agent, ACCOUNT_ACC1001)
            r = agent.next("confirm")
            assert "expir" in r["message"].lower() or "invalid" in r["message"].lower()
        print("✅ TC17 PASSED: Expired card triggers retry")

    def test_invalid_card_number_format(self):
        """TC18 — Agent catches invalid card number before API call."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            agent.next("1990-05-14")
            agent.next("500")
            r = agent.next("1234")  # too short
            assert "invalid" in r["message"].lower() or "digit" in r["message"].lower()
        print("✅ TC18 PASSED: Client-side card number validation")


class TestEdgeCases:
    """Edge cases from the assignment spec."""

    def test_zero_balance_account(self):
        """TC19 — Account with ₹0 balance → no payment needed."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1003_ZERO):
            agent.next("Hi")
            agent.next("ACC1003")
            agent.next("Priya Agarwal")
            r = agent.next("400003")  # pincode
            assert "0.00" in r["message"] or "nothing to pay" in r["message"].lower()
        print("✅ TC19 PASSED: Zero balance account handled")

    def test_leap_year_dob_valid(self):
        """TC20 — ACC1004 DOB 1988-02-29 is a valid leap year date."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1004_LEAP):
            agent.next("Hi")
            agent.next("ACC1004")
            agent.next("Rahul Mehta")
            r = agent.next("1988-02-29")  # valid leap year
            assert "verified" in r["message"].lower()
        print("✅ TC20 PASSED: Valid leap year DOB accepted")

    def test_invalid_leap_year_date(self):
        """TC21 — 1987-02-29 is NOT a leap year → invalid date."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1004_LEAP):
            agent.next("Hi")
            agent.next("ACC1004")
            agent.next("Rahul Mehta")
            r = agent.next("1987-02-29")  # invalid — 1987 not a leap year
            # Should reject as invalid date OR as non-matching
            assert "invalid" in r["message"].lower() or "valid" in r["message"].lower() or "didn't match" in r["message"].lower() or "❌" in r["message"]
        print("✅ TC21 PASSED: Invalid leap year date handled correctly")

    def test_partial_payment(self):
        """TC22 — Partial payment (amount < balance) is allowed."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001), \
             patch("agent.process_payment", return_value=PAYMENT_SUCCESS):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            agent.next("1990-05-14")
            r = agent.next("250")  # partial payment
            assert "card" in r["message"].lower() or "250" in r["message"]
        print("✅ TC22 PASSED: Partial payment accepted")

    def test_amount_exceeds_balance(self):
        """TC23 — Amount > balance rejected before API call."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            agent.next("1990-05-14")
            r = agent.next("9999")  # exceeds 1250.75
            assert "exceed" in r["message"].lower() or "balance" in r["message"].lower()
        print("✅ TC23 PASSED: Amount exceeding balance rejected")

    def test_long_name_account(self):
        """TC24 — Long name account (ACC1002) verification."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1002):
            agent.next("Hi")
            agent.next("ACC1002")
            r1 = agent.next("Rajarajeswari Balasubramaniam")
            assert "confirmed" in r1["message"].lower() or "date of birth" in r1["message"].lower() or "verification" in r1["message"].lower()
            r2 = agent.next("1985-11-23")
            assert "verified" in r2["message"].lower()
        print("✅ TC24 PASSED: Long name account verification")

    def test_network_error_on_lookup(self):
        """TC25 — Network error during account lookup."""
        agent = Agent()
        with patch("agent.lookup_account", return_value={"error": "Connection failed"}):
            agent.next("Hi")
            r = agent.next("ACC1001")
            assert "trouble" in r["message"].lower() or "try again" in r["message"].lower()
        print("✅ TC25 PASSED: Network error on lookup handled gracefully")

    def test_session_closed_after_done(self):
        """TC26 — Agent refuses further input after session ends."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1003_ZERO):
            agent.next("Hi")
            agent.next("ACC1003")
            agent.next("Priya Agarwal")
            agent.next("400003")  # triggers zero-balance done
        r = agent.next("Hi again")
        assert "ended" in r["message"].lower() or "new conversation" in r["message"].lower()
        print("✅ TC26 PASSED: Session closed after DONE state")

    def test_name_with_preamble(self):
        """TC27 — User says 'my name is Nithin Jain' instead of just name."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            r = agent.next("my name is Nithin Jain")
            assert "confirmed" in r["message"].lower() or "date of birth" in r["message"].lower()
        print("✅ TC27 PASSED: Name with preamble stripped correctly")

    def test_zero_amount_rejected(self):
        """TC28 — Zero amount rejected."""
        agent = Agent()
        with patch("agent.lookup_account", return_value=ACCOUNT_ACC1001):
            agent.next("Hi")
            agent.next("ACC1001")
            agent.next("Nithin Jain")
            agent.next("1990-05-14")
            r = agent.next("0")
            assert "greater than zero" in r["message"].lower() or "valid" in r["message"].lower()
        print("✅ TC28 PASSED: Zero amount rejected")


# ─────────────────────────────────────────────
# Metrics Reporter
# ─────────────────────────────────────────────

def run_all_tests():
    """Run all test cases and report metrics."""
    test_classes = [
        TestHappyPath,
        TestVerificationFailure,
        TestPaymentFailure,
        TestEdgeCases,
    ]

    passed = 0
    failed = 0
    errors = []

    for cls in test_classes:
        instance = cls()
        methods = [m for m in dir(instance) if m.startswith("test_")]
        for method_name in methods:
            try:
                getattr(instance, method_name)()
                passed += 1
            except AssertionError as e:
                failed += 1
                errors.append(f"FAIL {cls.__name__}.{method_name}: {e}")
            except Exception as e:
                failed += 1
                errors.append(f"ERROR {cls.__name__}.{method_name}: {type(e).__name__}: {e}")

    total = passed + failed
    print("\n" + "=" * 60)
    print(f"  RESULTS: {passed}/{total} passed | {failed} failed")
    print(f"  Success Rate: {passed/total*100:.1f}%")
    print("=" * 60)

    if errors:
        print("\nFailed tests:")
        for e in errors:
            print(f"  ❌ {e}")
    else:
        print("\n🎉 All tests passed!")

    return passed, failed


if __name__ == "__main__":
    print("Running Payment Agent Evaluation Suite...\n")
    run_all_tests()
