"""
API Client — wraps all external HTTP calls.
Handles timeouts, connection errors, and unexpected responses gracefully.
"""

import requests

BASE_URL = "https://se-payment-verification-api.service.external.usea2.aws.prodigaltech.com/openapi"
TIMEOUT = 10  # seconds


def lookup_account(account_id: str) -> dict:
    """
    POST /api/lookup-account
    Returns the account dict on success, or an error dict.
    """
    try:
        resp = requests.post(
            f"{BASE_URL}/api/lookup-account",
            json={"account_id": account_id},
            timeout=TIMEOUT,
        )
        if resp.status_code == 200:
            return resp.json()
        elif resp.status_code == 404:
            return {"error_code": "account_not_found", "message": "No account found."}
        else:
            return {"error": f"Unexpected status {resp.status_code}"}
    except requests.exceptions.Timeout:
        return {"error": "Request timed out"}
    except requests.exceptions.ConnectionError:
        return {"error": "Connection failed"}
    except Exception as e:
        return {"error": str(e)}


def process_payment(payload: dict) -> dict:
    """
    POST /api/process-payment
    Returns success dict with transaction_id, or failure dict with error_code.
    """
    try:
        resp = requests.post(
            f"{BASE_URL}/api/process-payment",
            json=payload,
            timeout=TIMEOUT,
        )
        if resp.status_code == 200:
            return resp.json()
        elif resp.status_code == 422:
            return resp.json()
        else:
            return {"success": False, "error_code": f"http_{resp.status_code}"}
    except requests.exceptions.Timeout:
        return {"success": False, "error_code": "timeout"}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error_code": "connection_error"}
    except Exception as e:
        return {"success": False, "error_code": "unknown", "detail": str(e)}
