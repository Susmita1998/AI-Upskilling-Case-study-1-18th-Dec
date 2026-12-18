"""Access control. Role comes from the session, never from the question text."""
ROLE_LEVEL = {"public": 0, "l1": 1, "l2": 2, "admin": 3}
DOC_LEVEL = {"public": 0, "l1": 1, "l2": 2, "restricted": 3}


def visible(doc_access: str, role: str) -> bool:
    return DOC_LEVEL[doc_access] <= ROLE_LEVEL[role]
