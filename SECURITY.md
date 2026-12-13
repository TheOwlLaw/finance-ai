# Security

Report credential exposure or a broker-control vulnerability through [GitHub private vulnerability reporting](https://github.com/TheOwlLaw/finance-ai/security/advisories/new) when available. Do not post credentials, account identifiers, or private broker responses in public issues.

If private reporting is unavailable, open an issue requesting a private contact without including the vulnerability details.

The application supports Alpaca paper trading only. Paper trading still writes orders to an external account; keep credentials local, review configuration before arming, and use a dedicated paper account where possible. Dashboard controls are intended for loopback use and do not provide authentication for an Internet-facing service.

The initial release is experimental. There is no security service-level commitment or audited production guarantee.
