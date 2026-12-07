from dataclasses import dataclass, field
from typing import Dict, List


@dataclass(frozen=True)
class Finding:
    cusip: str
    auction_date: str
    check_id: str
    severity: str
    message: str


@dataclass
class Report:
    file: str
    findings: List[Finding] = field(default_factory=list)
    stopped: bool = False
    rows: int = 0

    def add(self, cusip: str, auction_date: str, check_id: str, severity: str, message: str) -> None:
        self.findings.append(Finding(cusip, auction_date, check_id, severity, message))

    def count(self, severity: str) -> int:
        return sum(f.severity == severity for f in self.findings)

    def counts(self) -> Dict[str, int]:
        return {key: sum(f.check_id == key for f in self.findings)
                for key in sorted(set(f.check_id for f in self.findings))}
