"""화면과 기능이 공유하는 데이터 구조 (wx 비의존)."""
from dataclasses import dataclass, field
import re
from datetime import datetime
from enum import Enum


class Status(Enum):
    PENDING = "대기"
    REVIEW = "검토"
    CONFIRMED = "확인"
    DONE = "완료"
    FAILED = "실패"


@dataclass
class LineItem:
    name: str = ""
    qty: int = 1
    unit_price: int = 0
    amount: int | None = None  # 영수증에 적힌 금액(OCR이 읽은 값). 비우면 수량×단가

    def __post_init__(self):
        if self.amount is None:
            self.amount = self.qty * self.unit_price

    @property
    def consistent(self) -> bool:
        """수량×단가가 금액과 맞는가."""
        return self.qty * self.unit_price == self.amount


@dataclass
class Receipt:
    image_path: str = ""
    store: str = ""
    business_no: str = ""
    date: str = ""
    payment: str = ""
    items: list[LineItem] = field(default_factory=list)
    vat: int = 0
    total: int = 0
    status: Status = Status.PENDING

    @property
    def title(self) -> str:
        return self.store or self.image_path.replace("\\", "/").split("/")[-1] or "(이름 없음)"

    @property
    def items_total(self) -> int:
        return sum(i.amount for i in self.items)

    @property
    def date_valid(self) -> bool:
        """날짜가 YYYY-MM-DD 형식의 실제 날짜인가."""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.date):
            return False
        try:
            datetime.strptime(self.date, "%Y-%m-%d")
        except ValueError:
            return False
        return True

    @property
    def missing_fields(self) -> list[str]:
        """비었거나 형식이 틀린 핵심 필드 이름 (상호명·날짜·합계)."""
        out = []
        if not self.store.strip():
            out.append("store")
        if not self.date_valid:
            out.append("date")
        if not self.total:
            out.append("total")
        return out

    @property
    def needs_review(self) -> bool:
        return (bool(self.missing_fields) or not self.total_matches or "?" in self.business_no
                or any(not i.consistent for i in self.items))

    @property
    def total_matches(self) -> bool:
        return self.items_total == self.total
