
import re


SENSITIVE_PATTERNS = [
    r"\bpassword\s*(?:is|:|=)",
    r"\bpasswd\s*(?:is|:|=)",
    r"\bapi[_ -]?key\s*(?:is|:|=)",
    r"\b(?:access|refresh)[_ -]?token\s*(?:is|:|=)",
    r"\bsecret[_ -]?key\s*(?:is|:|=)",
    r"비밀번호\s*(?:는|은|:|=)",
    r"인증\s*토큰\s*(?:은|는|:|=)",
]


def contains_sensitive_data(text: str) -> bool:
    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in SENSITIVE_PATTERNS
    )


def validate_memory(
    source_message: str,
    memory: str,
) -> bool:
    if not memory or not memory.strip():
        return False

    if contains_sensitive_data(source_message):
        return False

    if contains_sensitive_data(memory):
        return False

    return True
