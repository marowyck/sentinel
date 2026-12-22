"""Metadata for findings that come from external scanners."""

from __future__ import annotations

from ..model import Category, Origin, Severity
from .registry import RuleSpec, declare

SECRET = declare(
    RuleSpec(
        "SNT-SE001", "Exposed secret", Category.SECURITY, Severity.HIGH, Origin.DETERMINISTIC,
        "Gitleaks matched a credential pattern. The value is redacted before it is stored.",
        "Anyone who can read the repository can use the credential, even after it is deleted from "
        "the latest commit.",
        "Revoke the credential first, then load it from the environment or a secret manager.",
        ("https://cwe.mitre.org/data/definitions/798.html", "https://github.com/gitleaks/gitleaks"),
    )
)  # fmt: skip

VULNERABLE_DEPENDENCY = declare(
    RuleSpec(
        "SNT-SE002", "Vulnerable dependency", Category.SECURITY, Severity.HIGH,
        Origin.DETERMINISTIC,
        "The installed version of a package matches a published advisory in the OSV database.",
        "The flaw is public. Whether this project reaches the vulnerable code is not verified.",
        "Upgrade to a fixed version and check the advisory for the affected functions.",
        ("https://osv.dev",),
    )
)  # fmt: skip

CODE_PATTERN = declare(
    RuleSpec(
        "SNT-SE003", "Dangerous code pattern", Category.SECURITY, Severity.MEDIUM,
        Origin.HEURISTIC,
        "Semgrep matched one of Sentinel's security patterns. The pattern is real; whether it can "
        "be exploited depends on where the data comes from.",
        "These constructs are common causes of injection, unsafe deserialisation and weak "
        "authentication.",
        "Follow the mitigation described in the finding.",
        ("https://owasp.org/Top10/",), None, 0.7,
    )
)  # fmt: skip
