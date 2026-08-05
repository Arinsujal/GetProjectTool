"""
SMTP-based email verifier for GetProject.
Verifies whether an email address is deliverable by performing an SMTP
handshake with the mail server — NO email is ever actually sent.
"""
import re
import socket
import smtplib
import logging
from typing import Optional

import dns.resolver

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

# Sender we pretend to be during the SMTP handshake
HELO_DOMAIN = "getproject-verify.local"
MAIL_FROM = "verify@getproject-verify.local"

# Domains known to be catch-all (accept anything)
KNOWN_CATCHALL_DOMAINS: set[str] = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "protonmail.com",
    "me.com",
    "mac.com",
}


class SMTPVerifier:
    """Verifies email deliverability via SMTP handshake (no email sent)."""

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def verify(self, email: str) -> dict:
        """
        Verify email deliverability.

        Steps:
          1. Validate email format
          2. Get MX records for the domain
          3. Connect to MX server (port 25)
          4. HELO → MAIL FROM → RCPT TO → check response
          5. QUIT immediately — no email sent

        Returns:
            {
                'valid': bool,
                'status': str,  # 'valid'|'invalid'|'catch_all'|'timeout'|'error'|'format_invalid'
                'response_code': int | None,
                'mx_host': str | None,
                'reason': str
            }
        """
        result: dict = {
            "valid": False,
            "status": "error",
            "response_code": None,
            "mx_host": None,
            "reason": "",
        }

        # --- Step 1: Format validation ---
        if not EMAIL_REGEX.match(email):
            result["status"] = "format_invalid"
            result["reason"] = "Invalid email format"
            return result

        domain = email.split("@")[1].lower()

        # Free email providers — treat as catch-all (no SMTP verify needed)
        if domain in KNOWN_CATCHALL_DOMAINS:
            result["valid"] = True
            result["status"] = "catch_all"
            result["reason"] = f"{domain} accepts all addresses (free email provider)"
            return result

        # --- Step 2: Get MX records ---
        mx_host = self._get_mx_host(domain)
        if not mx_host:
            result["status"] = "error"
            result["reason"] = f"No MX records found for {domain}"
            return result

        result["mx_host"] = mx_host

        # --- Step 3-5: SMTP handshake ---
        try:
            with smtplib.SMTP(timeout=self.timeout) as smtp:
                smtp.connect(mx_host, 25)
                smtp.ehlo_or_helo_if_needed()

                # MAIL FROM
                code, _ = smtp.mail(MAIL_FROM)
                if code != 250:
                    result["status"] = "error"
                    result["reason"] = f"MAIL FROM rejected with code {code}"
                    return result

                # RCPT TO — this is the key check
                code, msg = smtp.rcpt(email)
                result["response_code"] = code

                if code == 250:
                    result["valid"] = True
                    result["status"] = "valid"
                    result["reason"] = "Mailbox confirmed by server"
                elif code == 251:
                    # User not local — will be forwarded
                    result["valid"] = True
                    result["status"] = "valid"
                    result["reason"] = "Mailbox exists (forwarded)"
                elif code in (550, 551, 552, 553, 554):
                    result["status"] = "invalid"
                    result["reason"] = (
                        f"Server rejected recipient: {msg.decode('utf-8', errors='replace')}"
                    )
                elif code == 450 or code == 451:
                    # Temporary failure — assume might be valid
                    result["valid"] = True
                    result["status"] = "catch_all"
                    result["reason"] = "Temporary server response — treating as possibly valid"
                else:
                    result["status"] = "catch_all"
                    result["reason"] = (
                        f"Ambiguous response code {code} — server may accept all"
                    )
                    result["valid"] = True

                smtp.quit()

        except smtplib.SMTPConnectError:
            result["status"] = "error"
            result["reason"] = "Could not connect to mail server (port 25 may be blocked)"
            # Many ISPs block port 25 — treat as unknown (not invalid)
            result["valid"] = True
        except socket.timeout:
            result["status"] = "timeout"
            result["reason"] = "Connection timed out"
            result["valid"] = True  # Don't discard on timeout
        except ConnectionRefusedError:
            result["status"] = "error"
            result["reason"] = "Connection refused by mail server"
        except Exception as e:
            result["status"] = "error"
            result["reason"] = f"SMTP error: {str(e)}"
            result["valid"] = True  # Err on the side of keeping

        return result

    def _get_mx_host(self, domain: str) -> Optional[str]:
        """
        Get the highest-priority MX host for a domain.
        Returns None if no MX records found.
        """
        try:
            answers = dns.resolver.resolve(domain, "MX", lifetime=5)
            # Sort by priority (lower = higher priority)
            sorted_mx = sorted(answers, key=lambda r: r.preference)
            return str(sorted_mx[0].exchange).rstrip(".")
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer,
                dns.resolver.NoNameservers, dns.exception.Timeout):
            return None
        except Exception as e:
            logger.debug(f"MX lookup error for {domain}: {e}")
            return None

    def verify_batch(self, emails: list[str]) -> list[dict]:
        """
        Verify multiple emails, returning results in same order.
        """
        results = []
        for email in emails:
            try:
                result = self.verify(email)
                result["email"] = email
                results.append(result)
            except Exception as e:
                logger.warning(f"Batch verify error for {email}: {e}")
                results.append({
                    "email": email,
                    "valid": False,
                    "status": "error",
                    "reason": str(e),
                })
        return results
