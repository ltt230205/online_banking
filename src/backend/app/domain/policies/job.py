JOB_MAX_ROWS = 100_000
KIND_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # kind: (roles allowed, formats allowed)
    "transactions_export": (frozenset({"CUSTOMER", "EMPLOYEE", "ADMIN"}), frozenset({"csv", "xlsx"})),
    "customers_export": (frozenset({"EMPLOYEE", "ADMIN"}), frozenset({"csv", "xlsx"})),
    "admin_report": (frozenset({"ADMIN"}), frozenset({"pdf", "csv", "xlsx"})),
}
