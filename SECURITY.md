# Security Policy

## Reporting a Vulnerability

KalamIQ Nova handles live financial data and executes real trades on Indian markets. Security is critical.

If you discover a security vulnerability, please report it responsibly:

**Email:** navaneeshnagarajan@gmail.com

**Subject line:** `[SECURITY] KalamIQ — Brief description`

Please include:

- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

## Response Timeline

- **Acknowledgment:** Within 48 hours
- **Initial assessment:** Within 5 business days
- **Resolution target:** Within 30 days for critical issues

## Scope

The following are in scope for security reports:

- Authentication and authorization bypass
- API key or credential exposure
- Injection vulnerabilities (SQL, command, etc.)
- Broker API misuse or order manipulation
- WebSocket hijacking or data leakage
- Sensitive data exposure (account details, trading history, PII)
- Privilege escalation
- Denial of service against trading infrastructure

## Out of Scope

- Vulnerabilities in third-party dependencies (report to the upstream maintainer)
- Issues in OpenAlgo core (report to [marketcalls/openalgo](https://github.com/marketcalls/openalgo))
- Social engineering attacks
- Physical access attacks

## Sensitive Areas

This software handles:

- **Broker API keys and TOTP secrets** — stored in `.env`, never committed
- **Live trade execution** — orders routed through OpenAlgo to real broker accounts
- **Financial data** — portfolio positions, P&L, account balances
- **Authentication tokens** — JWT-based auth with httpOnly cookies

Vulnerabilities in these areas are treated as critical priority.

## Responsible Disclosure

- Do not publicly disclose the vulnerability until a fix has been released
- Do not access or modify data belonging to other users or accounts
- Do not execute trades or modify positions as part of testing
- Do not exploit the vulnerability beyond what is necessary to demonstrate it

## Recognition

Security researchers who responsibly disclose valid vulnerabilities will be acknowledged (with permission) in the project's security advisories.

## Contact

Navaneesh Nagarajan — navaneeshnagarajan@gmail.com
