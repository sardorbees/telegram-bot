import aiohttp
import hashlib
import os
import re
from dotenv import load_dotenv

load_dotenv()

SOLIQ_API_URL = os.getenv("SOLIQ_API_URL", "https://api.soliq.uz/api/v1")
SOLIQ_API_KEY = os.getenv("SOLIQ_API_KEY", "")


def hash_qr(qr_data: str) -> str:
    """Create unique hash for QR data."""
    return hashlib.sha256(qr_data.encode()).hexdigest()


def parse_qr_data(qr_text: str) -> dict | None:
    """
    Parse Soliq QR code text.
    Soliq QR format: https://soliq.uz/check?t=...&s=...&f=...&r=...
    or similar URL format
    """
    patterns = [
        r"t=([^&\s]+)",   # time/date
        r"s=([^&\s]+)",   # sum/amount
        r"f=([^&\s]+)",   # fiscal number
        r"r=([^&\s]+)",   # receipt number
        r"i=([^&\s]+)",   # inn
    ]

    result = {}
    for pattern in patterns:
        match = re.search(pattern, qr_text)
        if match:
            key = pattern[0]
            result[key[0]] = match.group(1)

    if not result:
        return None

    return {
        "raw": qr_text,
        "fiscal_number": result.get("f", ""),
        "receipt_number": result.get("r", ""),
        "amount": float(result.get("s", 0)) if result.get("s") else 0,
        "date": result.get("t", ""),
        "inn": result.get("i", ""),
    }


async def verify_soliq_qr(qr_data: str) -> dict:
    """
    Verify QR code via Soliq API.
    Returns verification result with purchase details.
    """
    parsed = parse_qr_data(qr_data)

    if not parsed:
        return {
            "success": False,
            "error": "Неверный формат QR-кода. Убедитесь, что это чек от Soliq."
        }

    # If no API key, use parsed data directly (for testing/demo)
    if not SOLIQ_API_KEY:
        return {
            "success": True,
            "verified": True,
            "method": "qr_parse",
            "data": {
                "fiscal_number": parsed["fiscal_number"],
                "receipt_number": parsed["receipt_number"],
                "amount": parsed["amount"],
                "date": parsed["date"],
                "store_name": "Магазин (Soliq)",
                "items": []
            }
        }

    try:
        async with aiohttp.ClientSession() as session:
            headers = {
                "Authorization": f"Bearer {SOLIQ_API_KEY}",
                "Content-Type": "application/json"
            }
            params = {
                "fiscal_sign": parsed["fiscal_number"],
                "receipt_seq": parsed["receipt_number"],
            }

            async with session.get(
                f"{SOLIQ_API_URL}/receipts/verify",
                params=params,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "success": True,
                        "verified": True,
                        "method": "soliq_api",
                        "data": {
                            "fiscal_number": parsed["fiscal_number"],
                            "receipt_number": parsed["receipt_number"],
                            "amount": data.get("totalSum", parsed["amount"]),
                            "date": data.get("receiptDateStr", parsed["date"]),
                            "store_name": data.get("merchantName", "Магазин"),
                            "items": data.get("items", [])
                        }
                    }
                else:
                    return {
                        "success": False,
                        "error": "Чек не найден в базе Soliq. Проверьте данные."
                    }

    except aiohttp.ClientTimeout:
        # Fallback to parsed data if API timeout
        return {
            "success": True,
            "verified": True,
            "method": "qr_parse_fallback",
            "data": {
                "fiscal_number": parsed["fiscal_number"],
                "receipt_number": parsed["receipt_number"],
                "amount": parsed["amount"],
                "date": parsed["date"],
                "store_name": "Магазин",
                "items": []
            }
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Ошибка проверки: {str(e)}"
        }


def count_delato5_items(items: list) -> int:
    """Count Delato5 products in receipt items."""
    delato5_keywords = ["delato5", "делато5", "делато 5", "delato 5"]
    count = 0

    for item in items:
        name = item.get("name", "").lower()
        if any(kw in name for kw in delato5_keywords):
            count += int(item.get("count", 1))

    # If no items parsed, count as 1 (manual verification)
    return max(count, 1) if items else 1
