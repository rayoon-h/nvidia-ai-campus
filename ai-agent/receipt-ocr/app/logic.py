"""wx와 무관한 화면 보조 로직 (pytest 대상)."""
from app.models import Receipt, Status


def parse_int(text: str, fallback: int) -> int:
    """'1,200', '1200원' 같은 입력을 정수로. 숫자가 아니면 fallback."""
    digits = text.replace(",", "").replace("원", "").strip()
    return int(digits) if digits.lstrip("-").isdigit() else fallback


def status_counts(receipts: list[Receipt]) -> dict[Status, int]:
    return {s: sum(r.status == s for r in receipts) for s in Status}


def grand_total(receipts: list[Receipt]) -> int:
    return sum(r.total for r in receipts)
