"""
DNS checker — validates MX records and SSL certificates for domains.
"""
import logging
import socket
import ssl
from typing import Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Attempt to import dnspython — graceful degradation
try:
    import dns.resolver
    import dns.exception

    DNS_AVAILABLE = True
    logger.debug("dnspython is available for MX record checks.")
except ImportError:
    DNS_AVAILABLE = False
    logger.warning("dnspython not installed. MX checks will use socket fallback.")


class DNSChecker:
    """
    Validates email deliverability and SSL status via DNS and HTTPS checks.
    """

    def extract_domain(self, url_or_email: str) -> Optional[str]:
        """
        Extract the domain component from a URL or email address.

        Args:
            url_or_email: A full URL (https://example.com) or email (user@example.com).

        Returns:
            Domain string like 'example.com', or None if extraction fails.
        """
        if not url_or_email:
            return None

        url_or_email = url_or_email.strip()

        # Handle email address
        if "@" in url_or_email and not url_or_email.startswith("http"):
            parts = url_or_email.split("@")
            if len(parts) == 2:
                return parts[1].lower().strip()
            return None

        # Handle URL
        if not url_or_email.startswith(("http://", "https://")):
            url_or_email = "https://" + url_or_email

        try:
            parsed = urlparse(url_or_email)
            domain = parsed.netloc.lower()
            # Remove www.
            if domain.startswith("www."):
                domain = domain[4:]
            # Remove port if present
            domain = domain.split(":")[0]
            return domain if domain else None
        except Exception:
            return None

    def check_mx(self, domain: str) -> bool:
        """
        Check whether the domain has valid MX records.

        Args:
            domain: Domain name to check (e.g. 'example.com').

        Returns:
            True if at least one MX record exists, False otherwise.
        """
        if not domain:
            return False

        # Clean up domain
        domain = domain.strip().lower()
        if domain.startswith("www."):
            domain = domain[4:]

        if DNS_AVAILABLE:
            try:
                answers = dns.resolver.resolve(domain, "MX", lifetime=10)
                has_mx = len(list(answers)) > 0
                logger.debug("MX check for %s: %s", domain, "valid" if has_mx else "no records")
                return has_mx
            except (
                dns.exception.DNSException,
                dns.resolver.NXDOMAIN,
                dns.resolver.NoAnswer,
                dns.resolver.NoNameservers,
                dns.resolver.Timeout,
            ) as exc:
                logger.debug("MX lookup failed for %s: %s", domain, exc)
                return False
            except Exception as exc:
                logger.debug("Unexpected MX error for %s: %s", domain, exc)
                return False
        else:
            # Fallback: try A record lookup as a proxy for domain existence
            try:
                socket.gethostbyname(domain)
                return True  # Domain exists, assume MX
            except socket.gaierror:
                return False

    def check_ssl(self, url: str) -> bool:
        """
        Check whether the URL uses HTTPS and has a valid (non-expired) SSL cert.

        Args:
            url: Full URL or domain. If no scheme, assumes https://.

        Returns:
            True if HTTPS and SSL cert is valid, False otherwise.
        """
        if not url:
            return False

        # Check if already using HTTPS
        if url.startswith("http://"):
            # Try the HTTPS version instead
            url = "https://" + url[7:]
        elif not url.startswith("https://"):
            url = "https://" + url

        try:
            parsed = urlparse(url)
            hostname = parsed.netloc.split(":")[0]
            port = int(parsed.port or 443)

            context = ssl.create_default_context()
            with socket.create_connection((hostname, port), timeout=8) as sock:
                with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                    cert = ssock.getpeercert()
                    # If we get here, SSL is valid
                    logger.debug("SSL valid for %s", hostname)
                    return True

        except ssl.SSLCertVerificationError:
            logger.debug("SSL cert verification failed for %s", url)
            return False
        except ssl.SSLError as exc:
            logger.debug("SSL error for %s: %s", url, exc)
            return False
        except (socket.timeout, socket.gaierror, ConnectionRefusedError) as exc:
            logger.debug("SSL connection error for %s: %s", url, exc)
            return False
        except Exception as exc:
            logger.debug("Unexpected SSL check error for %s: %s", url, exc)
            return False

    def get_mx_servers(self, domain: str) -> list[str]:
        """
        Return the list of MX server hostnames for a domain.

        Args:
            domain: Domain to query.

        Returns:
            List of MX server hostname strings, ordered by priority.
            Empty list if no MX records or on error.
        """
        if not domain or not DNS_AVAILABLE:
            return []

        domain = domain.strip().lower()
        try:
            answers = dns.resolver.resolve(domain, "MX", lifetime=10)
            # Sort by preference (lower = higher priority)
            sorted_answers = sorted(answers, key=lambda r: r.preference)
            return [str(r.exchange).rstrip(".") for r in sorted_answers]
        except Exception as exc:
            logger.debug("get_mx_servers failed for %s: %s", domain, exc)
            return []
