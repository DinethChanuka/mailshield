"""
MailShield – Advanced Security Engine v10.0
High-accuracy multi-layer phishing detection & calibrated Deep ML classifier.

Detection layers:
  1. URL Structure Inspection   – effective-domain extraction, subdomain deception
  2. Punycode / Homograph       – Unicode & IDNA lookalike domain attacks
  3. Brand Lookalike & Typosquat– leetspeak + edit-distance + hyphenated brand lures
  4. Percent-Encoding Norm.     – %70%61%79%70%61%6c → paypal decoded check
  5. Tunnel / Free-host         – ngrok, trycloudflare, serveo, loca.lt …
  6. Invisible-text Detection   – zero-width chars, hidden elements, stealth white-on-white
  7. Link-Display Mismatch      – <a href=evil>paypal.com</a>
  8. Sender Forensics           – SPF/DKIM/DMARC parse, Return-Path & brand mismatch
  9. Behavioural Intent         – multi-signal correlation across subject + body + links
 10. Attachment Exploitation    – double-ext, macro-enabled, disk images
 11. HTML / JS Obfuscation      – data:text/html base64, JS eval, event handlers
 12. Calibrated Deep ML         – 14-feature logistic regression + user feedback store
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

from PyQt5.QtCore import QThread, pyqtSignal

try:
    from bs4 import BeautifulSoup

    _BS4 = True
except ImportError:
    _BS4 = False


# ── Safe string helpers ────────────────────────────────────────────────
def safe_str(v) -> str:
    """Return empty string if v is None or not a string."""
    return v if isinstance(v, str) else ""


def safe_split(v, sep: str = "@") -> List[str]:
    """Safe split that never crashes on None."""
    if not isinstance(v, str):
        return []
    return v.split(sep)


# ══════════════════════════════════════════════════════════════════════
#  THREAT INTELLIGENCE TABLES
# ══════════════════════════════════════════════════════════════════════

SUSPICIOUS_TLDS = {
    ".tk", ".ml", ".ga", ".cf", ".gq", ".xyz", ".top", ".click", ".link",
    ".live", ".stream", ".download", ".win", ".loan", ".men", ".work",
    ".party", ".racing", ".review", ".science", ".country", ".cricket",
    ".webcam", ".faith", ".bid", ".trade", ".date", ".space", ".fun",
    ".uno", ".monster", ".buzz", ".bar", ".hair", ".makeup", ".zip",
    ".mov", ".phd", ".prof", ".icu", ".cyou", ".vip", ".gdn", ".cfd",
    ".sbs", ".rest", ".quest",
}

FREE_EMAIL_DOMAINS = {
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "aol.com",
    "protonmail.com", "proton.me", "mail.com", "yandex.com", "gmx.com",
    "icloud.com", "zoho.com", "tutanota.com", "fastmail.com",
    "mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com",
    "throwam.com", "sharklasers.com", "guerrillamailblock.com", "grr.la",
}

SHORTENER_DOMAINS = {
    "bit.ly", "tinyurl.com", "cutt.ly", "rb.gy", "short.link", "is.gd",
    "v.gd", "ow.ly", "buff.ly", "rebrand.ly", "shorturl.at", "bl.ink",
    "snip.ly", "tr.im", "x.co", "po.st", "tiny.cc", "bitly.com",
    "short.io", "shorte.st", "t.co", "goo.gl", "smarturl.it", "lnkd.in",
    "youtu.be", "fb.me", "waa.ai", "clk.sh", "url.ie", "qr.ae",
    "mcaf.ee", "clicky.me", "budurl.com", "trib.al",
}

FREE_HOSTING_DOMAINS = {
    "000webhostapp.com", "weebly.com", "wixsite.com", "jimdo.com",
    "yolasite.com", "site123.me", "webflow.io", "netlify.app",
    "vercel.app", "github.io", "pages.dev", "surge.sh", "glitch.me",
    "replit.co", "repl.co", "stackblitz.io", "render.com", "fly.dev",
    "railway.app", "herokuapps.com", "pythonanywhere.com", "beeceptor.com",
    "requestcatcher.com", "infinityfreeapp.com", "byethost.com",
    "freehosting.com", "awardspace.com", "freehostia.com", "x10hosting.com",
    "workers.dev", "web.app", "firebaseapp.com",
}

CRITICAL_TUNNEL_DOMAINS = {
    "ngrok.io", "ngrok.com", "ngrok-free.app", "ngrok-free.dev",
    "eu.ngrok.io", "loca.lt", "localtunnel.me", "serveo.net",
    "pagekite.me", "loclx.io", "trycloudflare.com", "cfargotunnel.com",
    "bore.pub", "expose.sh", "telebit.app", "zrok.io", "a.pinggy.io",
    "pinggy.link", "pktriot.net", "portmap.io", "localhost.run",
    "loophole.site", "sslip.io", "nip.io", "xip.io", "hookdeck.com",
    "hookbin.com", "webhook.site", "requestbin.com",
}

_TUNNEL_KEYWORDS = (
    "ngrok", "localtunnel", "trycloudflare", "serveo", "pagekite",
    "loclx", "zrok", "pinggy", "pktriot", "portmap", "loophole",
    "expose.sh", "bore.pub",
)

BRAND_IMPERSONATION = {
    "paypal", "amazon", "google", "microsoft", "apple", "netflix",
    "bank of america", "chase", "wells fargo", "facebook", "instagram",
    "twitter", "linkedin", "dropbox", "spotify", "adobe", "zoom",
    "fedex", "ups", "dhl", "usps", "walmart", "target", "best buy",
    "hulu", "disney", "att", "verizon", "tmobile", "comcast",
    "american express", "capital one", "citi", "discover", "hsbc",
    "barclays", "santander", "natwest", "lloyds", "halifax", "steam",
    "epic games", "blizzard", "riot games", "coinbase", "binance",
    "kraken", "blockchain", "docusign", "sharepoint", "onedrive",
    "office365", "stripe", "github", "icloud", "outlook",
}

# Official domain stems mapped to legitimate effective domains & CDN infrastructure
_OFFICIAL_BRAND_DOMAINS: Dict[str, Tuple[str, ...]] = {
    "paypal": ("paypal.com", "paypalobjects.com", "paypal-communication.com"),
    "amazon": (
        "amazon.com", "amazon.co.uk", "amazon.de", "amazon.ca", "amazon.in",
        "amazonaws.com", "ssl-images-amazon.com", "media-amazon.com", "awsstatic.com", "amzn.to",
    ),
    "google": (
        "google.com", "gmail.com", "accounts.google.com", "googleapis.com",
        "googleusercontent.com", "gstatic.com", "ggpht.com", "youtube.com",
        "ytimg.com", "g.co", "googlemail.com", "googlegroups.com",
        "withgoogle.com", "googleblog.com",
    ),
    "microsoft": (
        "microsoft.com", "live.com", "outlook.com", "office.com", "office365.com",
        "office.net", "sharepoint.com", "onedrive.com", "msn.com", "bing.com",
        "azure.com", "microsoftonline.com", "aka.ms", "s-msft.com", "gfx.ms",
    ),
    "apple": ("apple.com", "icloud.com", "mzstatic.com", "cdn-apple.com"),
    "netflix": ("netflix.com", "nflximg.net", "nflxext.com"),
    "chase": ("chase.com", "jpmorganchase.com"),
    "wellsfargo": ("wellsfargo.com",),
    "bankofamerica": ("bankofamerica.com",),
    "facebook": ("facebook.com", "fb.com", "fb.me", "fbcdn.net", "meta.com", "fbsbx.com"),
    "instagram": ("instagram.com", "cdninstagram.com"),
    "twitter": ("twitter.com", "x.com", "twimg.com"),
    "linkedin": ("linkedin.com", "licdn.com"),
    "dropbox": ("dropbox.com", "dropboxstatic.com", "dropboxusercontent.com"),
    "adobe": ("adobe.com", "adobelogin.com", "typekit.net"),
    "docusign": ("docusign.com", "docusign.net"),
    "coinbase": ("coinbase.com",),
    "binance": ("binance.com", "bnbstatic.com"),
    "stripe": ("stripe.com", "stripecdn.com"),
    "github": ("github.com", "githubusercontent.com", "githubassets.com"),
    "spotify": ("spotify.com", "scdn.co"),
    "zoom": ("zoom.us", "zoom.com"),
    "fedex": ("fedex.com",),
    "dhl": ("dhl.com",),
    "ups": ("ups.com",),
}

_BRAND_WORD_RE_CACHE: Dict[str, re.Pattern] = {
    b: re.compile(rf"(?<![a-z0-9]){re.escape(b)}(?![a-z0-9])", re.IGNORECASE)
    for b in BRAND_IMPERSONATION
}


def _has_brand_word(brand: str, text_lower: str) -> bool:
    """Whole-word/token brand match (prevents 'att' matching 'battle' or 'Matthew')."""
    pat = _BRAND_WORD_RE_CACHE.get(brand)
    if pat is not None:
        return bool(pat.search(text_lower))
    return brand in text_lower

_BRAND_LURE_WORDS = (
    "login", "signin", "sign-in", "verify", "verification", "secure",
    "security", "support", "alert", "alerts", "update", "account",
    "billing", "unlock", "restore", "auth", "confirm", "helpdesk", "id",
)

URGENCY_PHRASES = [
    "limited time", "act now", "immediately", "urgent", "confirm now",
    "verify now", "within 24 hours", "expires soon", "last chance",
    "time sensitive", "action required", "immediate action", "deadline",
    "don't delay", "hurry", "expiring", "final notice",
    "important update", "attention required", "respond immediately",
    "asap", "no later than", "before it's too late", "ends today",
    "offer expires", "last day", "final warning", "account will be",
    "account has been", "unusual sign-in", "suspicious activity",
    "unusual activity detected", "security alert", "verify your identity",
    "has been locked", "will be suspended", "suspended",
]

REWARD_PATTERNS = [
    "you are selected", "exclusive invite", "you won", "claim your prize",
    "congratulations you won", "free gift", "claim your", "selected user",
    "lucky winner", "cash prize", "gift card", "free access",
    "limited reward", "claim now", "your reward", "cashback",
    "one time offer", "voucher inside", "secret offer",
    "you have been chosen", "lottery", "sweepstakes",
    "cash grant", "government grant",
]

CREDENTIAL_PATTERNS = [
    r"(login|verify|sign[\s-]in|account|unlock).{0,35}(password|credential|security|access|identity)",
    r"(enter|provide|confirm|update|re-?enter).{0,25}(username|password|pin|otp|passcode|ssn)",
    r"(your|account|apple id).{0,25}(has been|will be|is).{0,25}(suspend|lock|terminat|disabl|block|restrict)",
    r"(click|tap|visit).{0,25}(here|button|link|below).{0,25}(to|and).{0,25}(verify|confirm|access|restore|unlock)",
    r"(update|confirm|verify).{0,20}(payment|billing|card|bank)",
    r"(re-?enter|re-?verify|re-?confirm).{0,20}(password|details|info)",
]

JS_RISK_PATTERNS = [
    r"window\.location", r"document\.location", r"eval\s*\(", r"atob\s*\(",
    r"unescape\s*\(", r"setTimeout\s*\(", r"setInterval\s*\(",
    r"new\s+Function\s*\(", r"XMLHttpRequest", r"fetch\s*\(", r"\.src\s*=",
    r"\.href\s*=", r"document\.write\s*\(", r"innerHTML\s*=",
    r"outerHTML\s*=", r"document\.createElement",
]

DANGEROUS_ATTACHMENT_EXTS = {
    ".exe", ".scr", ".com", ".pif", ".bat", ".cmd", ".vbs", ".js", ".jse",
    ".wsf", ".wsh", ".msi", ".msp", ".dll", ".sys", ".drv", ".ps1", ".psm1",
    ".psd1", ".hta", ".jar", ".class", ".docm", ".xlsm", ".pptm", ".dotm",
    ".xlam", ".xla", ".iso", ".img", ".vhd", ".vmdk", ".lnk", ".url",
    ".reg", ".inf", ".html", ".htm",
}

SUSPICIOUS_ATTACHMENT_EXTS = {
    ".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz",
    ".pdf", ".doc", ".xls", ".ppt", ".rtf", ".odt", ".ods",
}

_CONFUSABLES: Dict[str, str] = {
    "a": "a", "e": "e", "o": "o", "p": "p", "c": "c", "x": "x",
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p",
    "\u0441": "c", "\u0445": "x", "\u0456": "i", "\u0404": "e",
    "\u0455": "s", "\u0443": "y", "\u0501": "d", "\u0261": "g",
}


# ══════════════════════════════════════════════════════════════════════
#  FEEDBACK STORE & SENSITIVITY HELPERS
# ══════════════════════════════════════════════════════════════════════

_FEEDBACK_PATH = Path.home() / ".mailshield" / "models" / "feedback.json"


def _load_feedback() -> Dict[str, int]:
    try:
        if _FEEDBACK_PATH.exists():
            data = json.loads(_FEEDBACK_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): int(v) for k, v in data.items() if v in (0, 1)}
    except Exception:
        pass
    return {}


def _save_feedback(data: Dict[str, int]) -> None:
    try:
        _FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        _FEEDBACK_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def _learning_path() -> Path:
    return _FEEDBACK_PATH.parent / "learned_model.json"


def _default_learning_state() -> Dict[str, Any]:
    return {
        "version": 11,
        "samples": 0,
        "sender_stats": {},
        "domain_stats": {},
        "weight_deltas": {},
        "bias_delta": 0.0,
    }


def _load_learning_state() -> Dict[str, Any]:
    p = _learning_path()
    try:
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                st = _default_learning_state()
                st["samples"] = int(raw.get("samples", 0) or 0)
                st["sender_stats"] = dict(raw.get("sender_stats") or {})
                st["domain_stats"] = dict(raw.get("domain_stats") or {})
                st["weight_deltas"] = {
                    str(k): float(v)
                    for k, v in (raw.get("weight_deltas") or {}).items()
                }
                st["bias_delta"] = float(raw.get("bias_delta", 0.0) or 0.0)
                return st
    except Exception:
        pass
    return _default_learning_state()


def _save_learning_state(state: Dict[str, Any]) -> None:
    p = _learning_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except Exception:
        pass


def _learned_sender_prior(from_email: str) -> Tuple[int, float]:
    """
    Return (normal_delta_pts, deep_logit_delta) learned from past feedback on
    this exact sender or non-freemail effective domain.
    Negative values indicate trusted safe history; positive indicate flagged phishing.
    """
    st = _load_learning_state()
    if not st["sender_stats"] and not st["domain_stats"]:
        return 0, 0.0
    addr = safe_str(from_email).strip().lower()
    dom = safe_split(addr, "@")[-1].strip() if "@" in addr else ""
    eff = extract_effective_domain(dom) if dom else ""

    safe_hits = 0
    phish_hits = 0
    s_rec = st["sender_stats"].get(addr) if addr else None
    if isinstance(s_rec, dict):
        safe_hits += int(s_rec.get("safe", 0))
        phish_hits += int(s_rec.get("phish", 0))
    if eff and dom not in FREE_EMAIL_DOMAINS:
        d_rec = st["domain_stats"].get(eff)
        if isinstance(d_rec, dict):
            safe_hits += int(d_rec.get("safe", 0))
            phish_hits += int(d_rec.get("phish", 0))

    if phish_hits > safe_hits and phish_hits >= 1:
        strength = min(phish_hits - safe_hits, 3)
        return min(18 + (strength - 1) * 4, 26), min(0.75 + (strength - 1) * 0.20, 1.15)
    if safe_hits > phish_hits and safe_hits >= 1 and phish_hits == 0:
        strength = min(safe_hits, 3)
        return -min(12 + (strength - 1) * 3, 18), -min(0.55 + (strength - 1) * 0.15, 0.85)
    return 0, 0.0


def _get_sensitivity() -> str:
    try:
        from theme import SETTINGS

        val = str(SETTINGS.value("phish_sensitivity", "Medium"))
        return val if val in ("Low", "Medium", "High") else "Medium"
    except Exception:
        return "Medium"


def _thresholds_for_sensitivity() -> Tuple[float, float]:
    s = _get_sensitivity()
    if s == "High":
        return 0.28, 0.62
    if s == "Low":
        return 0.42, 0.78
    return 0.35, 0.70


# ══════════════════════════════════════════════════════════════════════
#  TEXT & DOMAIN NORMALIZATION HELPERS
# ══════════════════════════════════════════════════════════════════════

def _extract_visible_text(subject: str, body_text: str, body_html: str) -> str:
    parts = [safe_str(subject), safe_str(body_text)]
    if body_html:
        if _BS4:
            try:
                soup = BeautifulSoup(body_html, "html.parser")
                for tag in soup(["script", "style"]):
                    tag.decompose()
                parts.append(soup.get_text(" ", strip=True))
            except Exception:
                parts.append(re.sub(r"<[^>]+>", " ", body_html))
        else:
            cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body_html, flags=re.DOTALL | re.I)
            parts.append(re.sub(r"<[^>]+>", " ", cleaned))
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()


def _deleet(s: str) -> str:
    out = s.lower()
    out = out.replace("rn", "m").replace("vv", "w")
    trans = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
    return out.translate(trans)


def _edit_distance_1_or_2(a: str, b: str) -> int:
    if a == b:
        return 0
    if abs(len(a) - len(b)) > 2:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


# ══════════════════════════════════════════════════════════════════════
#  LAYER 1+2+3 – URL STRUCTURE, PUNYCODE & BRAND LOOKALIKE DETECTION
# ══════════════════════════════════════════════════════════════════════

def extract_effective_domain(domain: str) -> str:
    parts = safe_split(domain, ".")
    if len(parts) <= 2:
        return domain
    _multi = {"co", "com", "net", "org", "gov", "edu", "ac", "me", "or"}
    if parts[-2] in _multi and len(parts) >= 3:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def normalize_url(url: str) -> str:
    try:
        return unquote(url).lower()
    except Exception:
        return url.lower()


def _is_official_domain(domain: str, brand: str) -> bool:
    if not domain:
        return False
    dom = domain.lower().strip()
    eff = extract_effective_domain(dom)
    officials = _OFFICIAL_BRAND_DOMAINS.get(brand, ())
    return eff in officials or any(dom == o or dom.endswith("." + o) for o in officials)


def _domain_brand_family(domain: str) -> str:
    """Return canonical brand key if domain belongs to any official brand table."""
    if not domain:
        return ""
    for brand in _OFFICIAL_BRAND_DOMAINS:
        if _is_official_domain(domain, brand):
            return brand
    return ""


def _same_org_domain(domain_a: str, domain_b: str) -> bool:
    if not domain_a or not domain_b:
        return False
    a, b = domain_a.lower().strip(), domain_b.lower().strip()
    if a == b or extract_effective_domain(a) == extract_effective_domain(b):
        return True
    ba = _domain_brand_family(a)
    bb = _domain_brand_family(b)
    return bool(ba and ba == bb)


def detect_brand_lookalike(domain: str) -> Tuple[float, str]:
    """Detect typosquatting, leetspeak spoofing, and hyphenated brand-lure domains."""
    if not domain:
        return 0.0, ""
    dom = domain.lower().strip()
    eff = extract_effective_domain(dom)
    stem = safe_split(eff, ".")[0]
    norm_stem = _deleet(stem)
    norm_stem_i = norm_stem.replace("l", "i")
    stem_tokens = [t for t in re.split(r"[-_0-9]+", norm_stem) if t]
    has_lure = any(lw in dom for lw in _BRAND_LURE_WORDS)
    has_susp_tld = any(dom.endswith(tld) for tld in SUSPICIOUS_TLDS)

    for brand, officials in _OFFICIAL_BRAND_DOMAINS.items():
        if _is_official_domain(dom, brand):
            return 0.0, ""
        # 1. Brand token/leetspeak embedded inside an unofficial domain
        token_hit = brand in stem_tokens
        strong_substr = (len(brand) >= 6) and (
            brand in norm_stem or brand in norm_stem_i or brand in dom
        )
        lure_substr = (len(brand) >= 4) and (
            brand in norm_stem or brand in norm_stem_i
        ) and (has_lure or "-" in stem or has_susp_tld)

        if token_hit or strong_substr or lure_substr:
            if has_lure or "-" in stem or has_susp_tld:
                return 0.90, f"Lookalike domain impersonates '{brand}': '{dom}'"
            if token_hit or len(brand) >= 6:
                return 0.85, f"Unofficial domain embeds '{brand}': '{dom}'"

        # 2. Leetspeak / close edit distance against canonical brand name
        if len(brand) >= 5:
            brand_i = brand.replace("l", "i")
            dist = min(
                _edit_distance_1_or_2(norm_stem, brand),
                _edit_distance_1_or_2(norm_stem_i, brand_i),
            )
            if dist == 1 or (len(brand) >= 7 and dist <= 2):
                return 0.92, f"Typosquatted domain '{dom}' mimics '{brand}'"
    return 0.0, ""


def detect_subdomain_deception(domain: str) -> Tuple[bool, str]:
    eff = extract_effective_domain(domain)
    if eff == domain:
        return False, ""
    subdomain_part = domain[: len(domain) - len(eff) - 1].lower()
    for brand in BRAND_IMPERSONATION:
        bc = brand.replace(" ", "")
        if bc in subdomain_part.replace(".", "") and not _is_official_domain(domain, bc):
            return True, f"Subdomain spoofs '{brand}' but real domain is '{eff}'"
    return False, ""


def detect_homograph(domain: str) -> Tuple[bool, str]:
    if not domain:
        return False, ""
    try:
        domain.encode("ascii")
    except UnicodeEncodeError:
        normalized = "".join(_CONFUSABLES.get(c, c) for c in domain.lower())
        for brand in BRAND_IMPERSONATION:
            if brand.replace(" ", "") in normalized.replace(".", ""):
                return True, f"Homograph attack: '{domain}' mimics '{brand}'"
        return True, f"Non-ASCII/homograph domain: '{domain}'"
    if "xn--" in domain.lower():
        try:
            decoded = domain.encode("ascii").decode("idna")
            for brand in BRAND_IMPERSONATION:
                if brand.replace(" ", "") in decoded.lower().replace(".", ""):
                    return True, f"Punycode '{domain}' decodes to lookalike of '{brand}'"
            return True, f"Punycode IDN domain detected: '{domain}'"
        except Exception:
            return True, f"Malformed punycode domain: '{domain}'"
    return False, ""


# ══════════════════════════════════════════════════════════════════════
#  LAYER 3 – DOMAIN REPUTATION
# ══════════════════════════════════════════════════════════════════════

def domain_reputation(domain: str) -> Tuple[float, List[str]]:
    if not domain:
        return 0.0, []
    # Official verified infrastructure subdomains should not suffer dot/length heuristics
    if _domain_brand_family(domain):
        return 0.0, []
    flags: List[str] = []
    score = 0.0

    if domain in CRITICAL_TUNNEL_DOMAINS:
        return 0.97, ["Tunnel/expose service — common phishing C2"]
    for td in CRITICAL_TUNNEL_DOMAINS:
        if domain.endswith("." + td):
            return 0.97, [f"Subdomain of tunnel service: {td}"]
    if any(kw in domain for kw in _TUNNEL_KEYWORDS):
        return 0.95, ["Tunnel keyword in domain"]

    if domain in FREE_HOSTING_DOMAINS or any(domain.endswith("." + fh) for fh in FREE_HOSTING_DOMAINS):
        score = max(score, 0.70)
        flags.append("Free hosting platform")

    if domain in SHORTENER_DOMAINS:
        score = max(score, 0.65)
        flags.append("URL shortener — hides real destination")

    for tld in SUSPICIOUS_TLDS:
        if domain.endswith(tld):
            score = max(score, 0.62)
            flags.append(f"Suspicious TLD: {tld}")
            break

    if re.search(r"^\d+\.\d+\.\d+\.\d+$", domain):
        score = max(score, 0.82)
        flags.append("IP address used as domain")

    dot_count = domain.count(".")
    if dot_count >= 4:
        score = min(score + 0.25, 1.0)
        flags.append(f"Excessive subdomains ({dot_count} dots)")
    elif dot_count == 3:
        score = min(score + 0.08, 1.0)

    name_part = safe_split(domain, ".")[0] if "." in domain else domain
    if len(name_part) > 22:
        score = min(score + 0.15, 1.0)
        flags.append("Unusually long domain name")
    if re.search(r"\d{6,}", domain):
        score = min(score + 0.18, 1.0)
        flags.append("Large numeric sequence in domain")

    hg, hg_msg = detect_homograph(domain)
    if hg:
        score = max(score, 0.92)
        flags.append(hg_msg)

    sd, sd_msg = detect_subdomain_deception(domain)
    if sd:
        score = max(score, 0.88)
        flags.append(sd_msg)

    la_score, la_msg = detect_brand_lookalike(domain)
    if la_score > 0:
        score = max(score, la_score)
        flags.append(la_msg)

    return min(score, 1.0), flags


# ══════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════

def extract_urls(text: str) -> List[str]:
    if not text:
        return []
    return re.findall(r'https?://[^\s"\'<>()]+', text)


def get_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().split(":")[0]
    except Exception:
        return ""


def _collect_html_urls(body_text: str, body_html: str) -> Tuple[List[Dict[str, Any]], set]:
    """Separate clickable href/text URLs from passive <img>/<link> asset URLs."""
    entries: List[Dict[str, Any]] = []
    seen_clickable: set = set()
    seen_assets: set = set()
    display_map: Dict[str, str] = {}
    img_urls: set = set()

    if body_html and _BS4:
        try:
            soup = BeautifulSoup(body_html, "html.parser")
            for a in soup.find_all("a", href=True):
                href = (a.get("href") or "").strip()
                text = a.get_text(" ", strip=True)[:140]
                if href.startswith(("http://", "https://")):
                    display_map[href] = text
                    if href not in seen_clickable:
                        seen_clickable.add(href)
                        entries.append({"url": href, "is_asset": False, "display_text": text})
            for img in soup.find_all(["img", "link", "source"], src=True):
                src = (img.get("src") or "").strip()
                if src.startswith(("http://", "https://")):
                    img_urls.add(src)
                    if src not in seen_clickable and src not in seen_assets:
                        seen_assets.add(src)
                        entries.append({"url": src, "is_asset": True, "display_text": ""})
        except Exception:
            pass

    # Add any remaining raw URLs from body_text (always treat visible text URLs as clickable)
    for raw_url in extract_urls(body_text or ""):
        if raw_url not in seen_clickable:
            seen_clickable.add(raw_url)
            entries.append(
                {"url": raw_url, "is_asset": False, "display_text": display_map.get(raw_url, "")}
            )

    # Fallback if BeautifulSoup wasn't available or HTML had plain URLs outside <a>/<img>
    if body_html and not _BS4:
        for raw_url in extract_urls(body_html):
            if raw_url not in seen_clickable:
                seen_clickable.add(raw_url)
                entries.append({"url": raw_url, "is_asset": False, "display_text": ""})

    return entries, img_urls


def extract_links_with_details(body_text: str, body_html: str) -> List[Dict[str, Any]]:
    entries, _ = _collect_html_urls(body_text, body_html)
    if not entries:
        return []

    link_details: List[Dict] = []
    seen: set = set()

    for entry in entries:
        raw_url = entry["url"]
        if raw_url in seen:
            continue
        seen.add(raw_url)
        is_asset = bool(entry.get("is_asset", False))

        domain = get_domain(raw_url)
        rep_score, rep_flags = domain_reputation(domain)
        all_flags: List[str] = list(rep_flags)

        if not is_asset:
            # Deceptive encoded redirect or spoofed brand login inside URL path/query
            decoded = normalize_url(raw_url)
            try:
                p_decoded = urlparse(decoded)
                tail_dec = f"{p_decoded.path}?{p_decoded.query}#{p_decoded.fragment}".lower()
                p_raw = urlparse(raw_url)
                tail_raw = f"{p_raw.path}?{p_raw.query}#{p_raw.fragment}".lower()
            except Exception:
                tail_dec = decoded
                tail_raw = raw_url.lower()

            for brand in BRAND_IMPERSONATION:
                bc = brand.replace(" ", "")
                if bc in domain or _is_official_domain(domain, bc):
                    continue
                if _is_official_domain(domain, "google") or _is_official_domain(domain, "microsoft"):
                    continue
                domain_in_tail = bool(
                    re.search(rf"(?:https?://|[/?=&@])(?:[\w-]+\.)*{re.escape(bc)}\.(?:com|net|org|io|co)\b", tail_dec)
                )
                lure_path = bool(
                    re.search(rf"(?<![a-z0-9])(?:login|signin|verify|auth|account)[._-]?{re.escape(bc)}(?![a-z0-9])", tail_dec)
                    or re.search(rf"(?<![a-z0-9]){re.escape(bc)}[._-]?(?:login|signin|verify|auth)(?![a-z0-9])", tail_dec)
                )
                encoded_evasion = (
                    "%" in raw_url
                    and _has_brand_word(brand, unquote(tail_raw).lower())
                    and not _has_brand_word(brand, tail_raw)
                )
                if domain_in_tail or lure_path or encoded_evasion:
                    all_flags.append(
                        f"Encoded URL references '{brand}' but domain is '{domain}'"
                    )
                    rep_score = max(rep_score, 0.80)
                    break

            # Display-text mismatch
            display_text = entry.get("display_text", "")
            if display_text:
                dt = display_text.lower()
                dt_dom = get_domain(dt) if dt.startswith("http") else ""
                if (
                    dt_dom
                    and extract_effective_domain(dt_dom) != extract_effective_domain(domain)
                    and not _same_org_domain(dt_dom, domain)
                ):
                    all_flags.append(
                        f"Link text shows '{dt_dom}' but href goes to '{domain}'"
                    )
                    rep_score = max(rep_score, 0.88)
                elif not dt.startswith("http"):
                    has_lure_text = any(
                        lw in dt
                        for lw in (
                            "login", "log in", "sign in", "signin", "verify",
                            "account", "security", "password", "billing",
                            "update", "confirm", "unlock", "support",
                        )
                    )
                    if has_lure_text or rep_score >= 0.45:
                        for brand in BRAND_IMPERSONATION:
                            bc = brand.replace(" ", "")
                            if (
                                _has_brand_word(brand, dt)
                                and bc not in domain
                                and not _is_official_domain(domain, bc)
                            ):
                                all_flags.append(
                                    f"Link text impersonates '{brand}' (misleading)"
                                )
                                rep_score = max(rep_score, 0.78)
                                break
        else:
            display_text = ""

        risk_level = (
            "safe"
            if rep_score < 0.30
            else "suspicious" if rep_score < 0.60 else "dangerous"
        )
        link_details.append(
            {
                "url": raw_url,
                "domain": domain,
                "eff_domain": extract_effective_domain(domain),
                "display_text": display_text,
                "is_asset": is_asset,
                "risk_score": round(rep_score, 2),
                "risk_level": risk_level,
                "flags": all_flags,
            }
        )

    return sorted(link_details, key=lambda x: x["risk_score"], reverse=True)


def detect_invisible_text(html: str) -> Tuple[bool, str]:
    if not html:
        return False, ""
    lower = html.lower()
    # Flag intra-word zero-width obfuscation (e.g. "p\u200ba\u200bypal"), not "&zwnj;&nbsp;" preview-text spacers
    intra_zw = re.findall(r"[A-Za-z0-9][\u200b\u200c\u200d\u2060\ufeff\u00ad]+[A-Za-z0-9]", html)
    if len(intra_zw) >= 1:
        return True, "Zero-width characters found inside words (text obfuscation)"

    if _BS4:
        try:
            soup = BeautifulSoup(html, "html.parser")
            preheader_consumed = False
            for el in soup.find_all(style=True):
                st = (el.get("style") or "").lower()
                text = el.get_text(" ", strip=True)
                if el.name == "a" and re.search(r"display\s*:\s*none", st) and (el.get("href") or text):
                    return True, "Hidden anchor link element detected"
                if not text or len(text) < 12:
                    continue
                has_white_fg = bool(re.search(r"(?:^|;)\s*color\s*:\s*(?:#fff(?:fff)?\b|white\b|rgb\(\s*255\s*,\s*255\s*,\s*255\s*\))", st))
                has_white_bg = bool(re.search(r"background(?:-color)?\s*:\s*(?:#fff(?:fff)?\b|white\b)", st))
                if has_white_fg and has_white_bg:
                    return True, "White-on-white invisible text detected (filter evasion)"

                is_hidden_css = bool(
                    re.search(r"opacity\s*:\s*0(?:\.0+)?(?:\s*;|\s*$)", st)
                    or re.search(r"font-size\s*:\s*0(?:\.0+)?(?:px|pt|em|rem)?(?:\s*;|\s*$)", st)
                    or re.search(r"display\s*:\s*none", st)
                )
                if is_hidden_css:
                    has_lure = bool(
                        re.search(r"\b(password|credential|suspended|verify your|seed phrase|wire transfer)\b", text.lower())
                    )
                    # Standard email templates put a single preview preheader at the top
                    if not preheader_consumed and len(text) <= 200 and not has_lure:
                        preheader_consumed = True
                        continue
                    if has_lure or len(text) > 200:
                        return True, "Hidden/invisible content detected (filter evasion)"
            return False, ""
        except Exception:
            pass

    for m in re.finditer(r'style\s*=\s*["\']([^"\']+)["\']', lower):
        st = m.group(1)
        has_white_fg = bool(re.search(r"(?:^|;)\s*color\s*:\s*(?:#fff(?:fff)?\b|white\b|rgb\(\s*255\s*,\s*255\s*,\s*255\s*\))", st))
        has_white_bg = bool(re.search(r"background(?:-color)?\s*:\s*(?:#fff(?:fff)?\b|white\b)", st))
        if has_white_fg and has_white_bg:
            return True, "White-on-white invisible text detected (filter evasion)"
    if re.search(r"<a[^>]*style\s*=[^>]*display\s*:\s*none", lower):
        return True, "Hidden link element detected"
    return False, ""


def parse_auth_headers(raw_headers: str) -> Dict[str, str]:
    result = {"spf": "none", "dkim": "none", "dmarc": "none"}
    if not raw_headers:
        return result
    lower = raw_headers.lower()
    for proto in ("spf", "dkim", "dmarc"):
        m = re.search(rf"{proto}\s*=\s*(pass|fail|softfail|neutral|none)", lower)
        if m:
            v = m.group(1)
            result[proto] = "fail" if v in ("fail", "softfail") else v
    return result


def detect_return_path_mismatch(raw_headers, from_email) -> Tuple[bool, str]:
    if not isinstance(raw_headers, str) or not isinstance(from_email, str):
        return False, ""
    m = re.search(r"return-path:\s*<([^>]+)>", raw_headers, re.IGNORECASE)
    if not m:
        return False, ""
    rp = m.group(1).strip().lower()
    rp_dom = safe_split(rp, "@")[-1] if "@" in rp else ""
    from_dom = safe_split(from_email, "@")[-1].lower() if "@" in from_email else ""
    if rp_dom and from_dom and extract_effective_domain(rp_dom) != extract_effective_domain(from_dom):
        return (
            True,
            f"Return-Path domain '{rp_dom}' differs from From domain '{from_dom}'",
        )
    return False, ""


def sender_mismatch(from_email: str, from_name: str) -> Tuple[float, str]:
    if not isinstance(from_email, str) or not isinstance(from_name, str):
        return 0.0, ""
    domain = safe_split(from_email, "@")[-1].lower().strip() if "@" in from_email else ""
    name_lower = from_name.lower()

    hg, hg_msg = detect_homograph(domain)
    if hg:
        return 0.90, hg_msg

    la_score, la_msg = detect_brand_lookalike(domain)
    if la_score > 0:
        return la_score, la_msg

    if domain in FREE_EMAIL_DOMAINS:
        for brand in BRAND_IMPERSONATION:
            if _has_brand_word(brand, name_lower) and brand not in ("gmail", "outlook", "icloud", "yahoo"):
                return 0.78, f"Free-mail ({domain}) impersonating '{brand}'"
    for brand in BRAND_IMPERSONATION:
        bc = brand.replace(" ", "")
        if _has_brand_word(brand, name_lower) and bc not in domain and not _is_official_domain(domain, bc):
            return 0.70, f"Sender name claims '{brand}' but email is from '{domain}'"
    for tld in SUSPICIOUS_TLDS:
        if domain.endswith(tld):
            return 0.60, f"Suspicious sender domain TLD: {tld}"
    return 0.0, ""


def analyze_keywords(text: str) -> Tuple[float, List[str], List[Dict]]:
    score = 0.0
    reasons: List[str] = []
    ctxs: List[Dict] = []
    lower = text.lower()
    seen: set = set()

    for phrase in URGENCY_PHRASES + REWARD_PATTERNS:
        if phrase in seen:
            continue
        idx = lower.find(phrase)
        if idx < 0:
            continue
        seen.add(phrase)
        cat = "urgency" if phrase in URGENCY_PHRASES else "reward_scam"
        score += 0.22 if cat == "urgency" else 0.26
        reasons.append(
            f"{'Urgency' if cat=='urgency' else 'Reward/scam'} language: '{phrase}'"
        )
        s = max(0, idx - 40)
        e = min(len(text), idx + len(phrase) + 40)
        ctxs.append(
            {
                "keyword": phrase,
                "context": f"…{text[s:e].replace(chr(10),' ').strip()}…",
                "category": cat,
            }
        )
        if len(ctxs) >= 8:
            break

    for pat in CREDENTIAL_PATTERNS:
        if re.search(pat, lower):
            score += 0.38
            reasons.append("Credential-harvesting language detected")
            break

    if re.search(r"\b(wire transfers?|gift cards?|western union|crypto wallets?|seed phrases?)\b", lower):
        score += 0.28
        reasons.append("High-risk financial transfer request detected")
    elif re.search(r"\b(payment|invoice|billing)\b", lower) and score > 0.15:
        score += 0.12
        reasons.append("Financial request paired with urgency")

    return min(score, 1.0), reasons, ctxs


def has_hidden_links(html: str) -> Tuple[bool, str]:
    if not html:
        return False, ""
    for p, label in [
        (r'<button[^>]*onclick=["\']location\.href', "Button-based redirect"),
        (r'<a[^>]*style=["\'][^"\']*display:\s*none', "Hidden anchor link"),
        (r'<div[^>]*onclick=["\'].*location\.href', "Div-based redirect"),
        (r"<meta[^>]*http-equiv\s*=\s*[\"']refresh", "Meta refresh redirect"),
        (r"window\.location\s*=", "JS window.location redirect"),
        (r"document\.location\s*=", "JS document.location"),
    ]:
        if re.search(p, html, re.IGNORECASE):
            return True, label
    return False, ""


def is_base64_encoded(text: str) -> Tuple[bool, str]:
    if not text:
        return False, ""
    # Flag executable/HTML data URIs or JS atob(), NOT legitimate inline PNG/JPEG logos or URL query tokens
    if re.search(r"data:(?:text/html|application/(?:javascript|x-msdownload|octet-stream));base64,[A-Za-z0-9+/=]{20,}", text, re.I):
        return True, "Suspicious base64 HTML/executable payload detected"
    if re.search(r"atob\s*\(\s*['\"][A-Za-z0-9+/=]{24,}['\"]\s*\)", text, re.I):
        return True, "Obfuscated base64 JavaScript decode detected"
    return False, ""


def detect_javascript(html: str) -> List[Dict[str, Any]]:
    if not html:
        return []
    findings = []
    for match in re.finditer(
        r"<script[^>]*>(.*?)</script>", html, re.DOTALL | re.IGNORECASE
    ):
        content = match.group(1).strip()
        if not content:
            continue
        risk_found = [
            p for p in JS_RISK_PATTERNS if re.search(p, content, re.IGNORECASE)
        ]
        findings.append(
            {
                "type": "script_block",
                "preview": content[:80].replace("\n", " "),
                "risk_patterns": risk_found,
                "risk": "high" if risk_found else "medium",
            }
        )
    for m in re.finditer(
        r'on(click|load|mouseover|submit|change|focus|blur)=["\']([^"\']+)["\']',
        html,
        re.IGNORECASE,
    ):
        findings.append(
            {
                "type": "event_handler",
                "preview": f"on{m.group(1)}: {m.group(2)[:60]}",
                "risk": "medium",
            }
        )
    for m in re.finditer(r'href=["\']javascript:[^"\']+["\']', html, re.IGNORECASE):
        findings.append(
            {"type": "javascript_uri", "preview": m.group(0)[:80], "risk": "high"}
        )
    return findings


def detect_buttons(html: str) -> List[Dict[str, Any]]:
    if not html:
        return []
    findings = []
    if _BS4:
        try:
            soup = BeautifulSoup(html, "html.parser")
            for btn in soup.find_all(["button", "input"]):
                t = btn.get("type", "button").lower()
                if t in ("submit", "button", "image", ""):
                    text = btn.get_text(strip=True)[:60] or btn.get("value", "")[:60]
                    has_action = bool(btn.get("onclick") or btn.get("formaction"))
                    findings.append(
                        {
                            "text": text or f"<{btn.name}>",
                            "type": btn.name,
                            "has_inline_action": has_action,
                            "risk": "medium" if has_action else "low",
                        }
                    )
        except Exception:
            pass
    return findings


def detect_forms(html: str) -> List[Dict[str, Any]]:
    if not html:
        return []
    findings = []
    if _BS4:
        try:
            soup = BeautifulSoup(html, "html.parser")
            for form in soup.find_all("form"):
                action = form.get("action", "(none)")[:120]
                method = form.get("method", "get").upper()
                inputs = form.find_all("input")
                types = [i.get("type", "text").lower() for i in inputs]
                has_pwd = "password" in types
                has_txt = any(t in ("text", "email") for t in types)
                findings.append(
                    {
                        "action": action,
                        "method": method,
                        "input_count": len(inputs),
                        "has_password": has_pwd,
                        "credential_harvest": has_pwd or (has_txt and len(inputs) >= 2),
                        "risk": "high" if has_pwd else "medium",
                    }
                )
        except Exception:
            pass
    else:
        for m in re.finditer(
            r'<form[^>]*action=["\']([^"\']*)["\']', html, re.IGNORECASE
        ):
            findings.append({"action": m.group(1)[:120], "method": "GET", "credential_harvest": False, "risk": "low"})
    return findings


def classify_attachment_risk(filename: str) -> Tuple[str, str]:
    if not filename:
        return "unknown", ""
    name_lower = filename.lower()
    parts = safe_split(name_lower, ".")
    if len(parts) > 2:
        last = f".{parts[-1]}"
        prev = f".{parts[-2]}"
        safe = {".pdf", ".doc", ".xls", ".jpg", ".jpeg", ".png", ".txt"}
        if last in DANGEROUS_ATTACHMENT_EXTS and prev in safe:
            return "critical", f"Double-extension disguise: {filename}"
    ext = f".{parts[-1]}" if len(parts) > 1 else ""
    if ext in DANGEROUS_ATTACHMENT_EXTS:
        return "high", f"Executable/macro attachment: {filename}"
    if ext in SUSPICIOUS_ATTACHMENT_EXTS:
        return "medium", f"Archive/document: {filename}"
    return "low", ""


def _resolve_attachment_names(email) -> List[str]:
    names = list(getattr(email, "attachment_names", []) or [])
    if names or not getattr(email, "has_attachments", False):
        return names
    eid = getattr(email, "id", "")
    if eid:
        try:
            from engine import db

            rows = db.q("SELECT filename FROM attachments WHERE email_id=?", (eid,))
            return [r["filename"] for r in rows if r["filename"]]
        except Exception:
            pass
    return []


def behavioral_correlation(
    has_urgency: bool,
    has_external_links: bool,
    has_credential_lang: bool,
    has_form: bool,
    has_tunnel_domain: bool,
    sender_brand_mismatch: bool,
    has_risky_url: bool = False,
    has_fin_transfer: bool = False,
    is_freemail_sender: bool = False,
) -> Tuple[float, List[str]]:
    score = 0.0
    reasons: List[str] = []
    if has_urgency and (has_risky_url or sender_brand_mismatch):
        score += 0.35
        reasons.append("Urgency language paired with risky URL or spoofed sender")
    elif has_urgency and has_external_links:
        score += 0.18
        reasons.append("Urgency language + external links")
    if has_credential_lang and has_form:
        score += 0.45
        reasons.append("Credential language + HTML form = high credential theft risk")
    elif has_credential_lang and (has_risky_url or sender_brand_mismatch):
        score += 0.38
        reasons.append("Credential harvesting paired with suspicious sender/URL")
    if has_tunnel_domain and (has_credential_lang or has_urgency):
        score += 0.55
        reasons.append("Tunnel domain + social engineering = active phishing infrastructure")
    if sender_brand_mismatch and has_external_links:
        score += 0.35
        reasons.append("Brand impersonation + external links (spear-phishing pattern)")
    if has_tunnel_domain and has_form:
        score += 0.50
        reasons.append("HTML form submitting to tunnel/free-host domain")
    if has_fin_transfer and (has_urgency or is_freemail_sender):
        score += 0.55
        reasons.append("Urgent financial / gift-card transfer request (BEC pattern)")
    return min(score, 1.0), reasons


def _analyze_urls_raw(body_text: str, body_html: str) -> Tuple[float, List[Dict], List[str]]:
    links = extract_links_with_details(body_text, body_html)
    if not links:
        return 0.0, [], []
    max_risk = max(l["risk_score"] for l in links)
    risky = [l for l in links if l["risk_score"] >= 0.50]
    boost = 0.06 * max(0, len(risky) - 1)
    agg = min(max_risk + boost, 1.0)
    reasons: List[str] = []
    seen_r: set = set()
    for l in risky[:4]:
        for fl in l["flags"]:
            msg = f"{fl} ({l['domain']})" if l["domain"] not in fl else fl
            if msg not in seen_r:
                seen_r.add(msg)
                reasons.append(msg)
    return agg, links, reasons


# ══════════════════════════════════════════════════════════════════════
#  NORMAL ANALYSIS  (fast, ~instant)
# ══════════════════════════════════════════════════════════════════════

def normal_analysis(email) -> Dict:
    subject = safe_str(getattr(email, "subject", ""))
    body_text = safe_str(getattr(email, "body_text", ""))
    body_html = safe_str(getattr(email, "body_html", ""))
    body = f"{subject} {body_text} {body_html}".strip()
    visible_text = _extract_visible_text(subject, body_text, body_html)
    raw_headers = safe_str(getattr(email, "raw_headers", ""))

    scores: Dict[str, int] = {
        "url_risk": 0,
        "keyword_risk": 0,
        "sender_risk": 0,
        "hidden_links": 0,
        "base64_risk": 0,
        "js_risk": 0,
        "form_risk": 0,
        "attachment_risk": 0,
        "header_auth": 0,
        "behavioral": 0,
        "obfuscation": 0,
    }
    reasons: List[str] = []

    # Check user feedback override first
    eid = safe_str(getattr(email, "id", ""))
    fb = _load_feedback().get(eid) if eid else None

    # URLs & links (no average dilution)
    url_score, detected_links, url_reasons = _analyze_urls_raw(body_text, body_html)
    scores["url_risk"] = int(round(url_score * 100))
    reasons.extend(url_reasons)

    urls = [l["url"] for l in detected_links]
    has_tunnel = any(
        any(kw in l["domain"] for kw in _TUNNEL_KEYWORDS)
        or l["domain"] in CRITICAL_TUNNEL_DOMAINS
        for l in detected_links
    )
    has_risky_url = any(l["risk_score"] >= 0.55 for l in detected_links)

    # Keywords on Subject + visible body text
    kw_score, kw_reasons, kw_ctxs = analyze_keywords(visible_text)
    scores["keyword_risk"] = int(round(kw_score * 100))
    reasons.extend(kw_reasons)
    has_urgency = any("urgency" in c.get("category", "") for c in kw_ctxs)
    has_cred = any("credential" in r.lower() for r in kw_reasons)

    # Sender forensics
    from_email = safe_str(getattr(email, "from_email", ""))
    from_name = safe_str(getattr(email, "from_name", ""))
    ms, mr = sender_mismatch(from_email, from_name)
    scores["sender_risk"] = int(round(ms * 100))
    if mr:
        reasons.append(mr)
    sender_brand_mis = ms >= 0.55

    rp_mis, rp_msg = detect_return_path_mismatch(raw_headers, from_email)
    if rp_mis:
        scores["sender_risk"] = min(scores["sender_risk"] + 30, 100)
        reasons.append(rp_msg)

    # Header auth
    auth = parse_auth_headers(raw_headers)
    ap = 0
    if auth["spf"] == "fail":
        ap += 30
        reasons.append("SPF authentication FAILED")
    if auth["dkim"] == "fail":
        ap += 25
        reasons.append("DKIM signature FAILED")
    if auth["dmarc"] == "fail":
        ap += 35
        reasons.append("DMARC policy FAILED")
    scores["header_auth"] = min(ap, 100)

    # Hidden links & invisible obfuscation
    hl, hl_msg = has_hidden_links(body_html)
    if hl:
        scores["hidden_links"] = 25
        reasons.append(f"Hidden/obfuscated links: {hl_msg}")

    iv, iv_msg = detect_invisible_text(body_html)
    if iv:
        scores["obfuscation"] = 22
        reasons.append(iv_msg)

    # Base64 payload check
    b64, b64_msg = is_base64_encoded(body_html or body_text)
    if b64:
        scores["base64_risk"] = 24
        reasons.append(b64_msg)

    # JavaScript
    js_findings = detect_javascript(body_html)
    high_js = [f for f in js_findings if f.get("risk") == "high"]
    if high_js:
        scores["js_risk"] = 34
        reasons.append(f"High-risk JavaScript ({len(high_js)} pattern(s))")
    elif js_findings:
        scores["js_risk"] = 14
        reasons.append(f"JavaScript in email ({len(js_findings)} occurrence(s))")

    # Forms
    form_findings = detect_forms(body_html)
    cred_forms = [f for f in form_findings if f.get("credential_harvest")]
    has_form = bool(form_findings)
    if cred_forms:
        scores["form_risk"] = 48
        reasons.append(f"Credential-harvesting form ({len(cred_forms)} form(s))")
    elif form_findings:
        scores["form_risk"] = 18
        reasons.append(f"HTML form(s) detected ({len(form_findings)})")

    # Attachments
    att_risk = 0
    if getattr(email, "has_attachments", False):
        att_names = _resolve_attachment_names(email)
        if att_names:
            for fname in att_names:
                level, att_r = classify_attachment_risk(str(fname))
                if level == "critical":
                    att_risk = max(att_risk, 68)
                    reasons.append(f"CRITICAL attachment: {att_r}")
                elif level == "high":
                    att_risk = max(att_risk, 45)
                    reasons.append(f"Dangerous attachment: {att_r}")
                elif level == "medium":
                    att_risk = max(att_risk, 15)
        else:
            att_risk = 8
    scores["attachment_risk"] = att_risk

    # Behavioral correlation (only treat off-domain links as external redirect risk)
    from_dom = safe_split(from_email, "@")[-1].lower().strip() if "@" in from_email else ""
    clickable_links = [l for l in detected_links if not l.get("is_asset")]
    has_off_domain = any(not _same_org_domain(from_dom, l["domain"]) for l in clickable_links)
    has_fin_transfer = bool(
        re.search(r"\b(wire transfers?|gift cards?|western union|crypto wallets?|seed phrases?)\b", visible_text.lower())
    )
    is_freemail = from_dom in FREE_EMAIL_DOMAINS

    beh_score, beh_reasons = behavioral_correlation(
        has_urgency=has_urgency,
        has_external_links=has_off_domain,
        has_credential_lang=has_cred,
        has_form=has_form,
        has_tunnel_domain=has_tunnel,
        sender_brand_mismatch=sender_brand_mis,
        has_risky_url=has_risky_url,
        has_fin_transfer=has_fin_transfer,
        is_freemail_sender=is_freemail,
    )
    scores["behavioral"] = int(round(beh_score * 100))
    reasons.extend(beh_reasons)

    btn_findings = detect_buttons(body_html)

    # Calibrated multi-layer score (0..100)
    weighted = (
        scores["url_risk"] * 0.36
        + scores["keyword_risk"] * 0.22
        + scores["sender_risk"] * 0.28
        + scores["header_auth"] * 0.22
        + scores["hidden_links"] * 0.90
        + scores["base64_risk"] * 0.85
        + scores["js_risk"] * 0.90
        + scores["form_risk"] * 1.00
        + scores["attachment_risk"] * 0.95
        + scores["behavioral"] * 0.45
        + scores["obfuscation"] * 0.75
    )

    # Strong individual signals cannot be masked by low secondary weights
    floor_score = 0.0
    if has_tunnel or any(l["risk_score"] >= 0.88 for l in detected_links):
        floor_score = max(floor_score, 76.0)
    if ms >= 0.85 and (has_urgency or has_cred or has_risky_url):
        floor_score = max(floor_score, 78.0)
    if scores["sender_risk"] >= 60 and scores["url_risk"] >= 60:
        floor_score = max(floor_score, 74.0)
    if scores["attachment_risk"] >= 65:
        floor_score = max(floor_score, 72.0)
    if has_fin_transfer and (has_urgency or is_freemail):
        floor_score = max(floor_score, 62.0)

    final_score = min(max(weighted, floor_score), 100.0)

    # Same-organization transactional clean-link calibration:
    # Legit security alerts (e.g. Google/GitHub/Register.lk) stay on their own domain with 0 spoofing/forms/JS.
    same_org_clean = (
        bool(from_dom)
        and not is_freemail
        and bool(clickable_links)
        and not has_off_domain
        and url_score < 0.20
        and ms == 0.0
        and ap == 0
        and not rp_mis
        and not has_form
        and not hl
        and not iv
        and not b64
        and not js_findings
        and att_risk < 20
        and not has_fin_transfer
    )
    if same_org_clean:
        final_score = min(final_score, 22.0)

    # Trust bonus when SPF+DKIM+DMARC all pass and no risky links/spoofing/forms
    if (
        auth["spf"] == "pass"
        and auth["dkim"] == "pass"
        and auth["dmarc"] == "pass"
        and not has_risky_url
        and not sender_brand_mis
        and not cred_forms
    ):
        final_score = max(0.0, final_score - 12.0)

    # Adaptive learned sender/domain prior (bounded; never overrides hard phishing traps)
    has_hard_trap = bool(
        has_tunnel
        or url_score >= 0.60
        or cred_forms
        or att_risk >= 45
        or ms >= 0.55
        or high_js
        or has_fin_transfer
    )
    prior_pts, _ = _learned_sender_prior(from_email)
    if prior_pts > 0:
        final_score = min(100.0, final_score + prior_pts)
    elif prior_pts < 0 and not has_hard_trap:
        final_score = max(0.0, final_score + prior_pts)

    if fb == 0:
        final_score = min(final_score, 12.0)
        reasons = ["Marked safe by user"]
    elif fb == 1:
        final_score = max(final_score, 92.0)
        if "Marked as phishing by user" not in reasons:
            reasons.insert(0, "Marked as phishing by user")

    susp_th, dang_th = _thresholds_for_sensitivity()
    norm = round(final_score / 100.0, 3)

    if norm > dang_th:
        risk = "dangerous"
    elif norm > susp_th:
        risk = "suspicious"
    else:
        risk = "safe"

    return {
        "score": norm,
        "risk": risk,
        "reasons": reasons,
        "scores": scores,
        "urls": detected_links,
        "need_deep": 0.30 <= norm <= 0.85 or has_risky_url or sender_brand_mis,
        "detected_links": detected_links,
        "detected_js": js_findings,
        "detected_buttons": btn_findings,
        "detected_forms": form_findings,
        "keyword_contexts": kw_ctxs,
        "auth_headers": auth,
    }


# ══════════════════════════════════════════════════════════════════════
#  DEEP ML ANALYSIS  (14-feature calibrated logistic classifier)
# ══════════════════════════════════════════════════════════════════════

_DEEP_W = {
    "url_entropy": 0.25,
    "domain_rep_score": 2.35,
    "keyword_vector": 1.85,
    "html_complexity": 0.10,
    "link_mismatch_score": 2.40,
    "js_score": 1.25,
    "tunnel_domain_flag": 3.00,
    "homograph_flag": 2.80,
    "lookalike_flag": 2.65,
    "sender_mismatch_score": 2.10,
    "form_cred_score": 2.50,
    "behavioral_score": 2.15,
    "attachment_risk_score": 2.10,
    "auth_fail_score": 1.80,
    "auth_pass_bonus": -0.95,
    "same_org_clean": -1.45,
}
_DEEP_BIAS = -2.35


def deep_analysis(email) -> Dict:
    subject = safe_str(getattr(email, "subject", ""))
    body_text = safe_str(getattr(email, "body_text", ""))
    body_html = safe_str(getattr(email, "body_html", ""))
    visible_text = _extract_visible_text(subject, body_text, body_html)
    raw_headers = safe_str(getattr(email, "raw_headers", ""))
    from_email = safe_str(getattr(email, "from_email", ""))
    from_name = safe_str(getattr(email, "from_name", ""))

    detected_links = extract_links_with_details(body_text, body_html)
    urls = [l["url"] for l in detected_links]

    # URL entropy
    s = "".join(urls)
    url_ent = 0.0
    if s:
        freq = Counter(s)
        probs = [f / len(s) for f in freq.values()]
        url_ent = min(-sum(p * math.log2(p) for p in probs) / 6.0, 1.0)

    # Max domain reputation across links + sender domain
    from_dom = safe_split(from_email, "@")[-1].lower().strip() if "@" in from_email else ""
    from_rep, _ = domain_reputation(from_dom)
    dom_rep = max([l["risk_score"] for l in detected_links] + [from_rep * 0.9, 0.0])

    # Keyword + credential vector over subject + visible text
    kw_sc, _, kw_ctxs_deep = analyze_keywords(visible_text)
    kv = min(kw_sc, 1.0)

    html_cplx = min(len(re.findall(r"<[^>]+>", body_html)) / 600.0, 1.0)

    # Display-text mismatch score from BeautifulSoup link inspection
    lm_score = 0.0
    for l in detected_links:
        if any("Link text" in fl or "Encoded URL" in fl for fl in l["flags"]):
            lm_score = max(lm_score, l["risk_score"])

    js_f = detect_javascript(body_html)
    js_sc = min(
        len([f for f in js_f if f["risk"] == "high"]) * 0.40 + len(js_f) * 0.10, 1.0
    )

    tun = float(
        any(
            any(kw in l["domain"] for kw in _TUNNEL_KEYWORDS)
            or l["domain"] in CRITICAL_TUNNEL_DOMAINS
            for l in detected_links
        )
    )
    hg_f = float(
        detect_homograph(from_dom)[0]
        or any(detect_homograph(l["domain"])[0] for l in detected_links)
    )
    la_f = float(
        detect_brand_lookalike(from_dom)[0] > 0
        or any(detect_brand_lookalike(l["domain"])[0] > 0 for l in detected_links)
    )

    sm_score, _ = sender_mismatch(from_email, from_name)

    forms = detect_forms(body_html)
    fc_sc = min(sum(0.75 if f.get("credential_harvest") else 0.25 for f in forms), 1.0)

    has_urg = any("urgency" in c["category"] for c in kw_ctxs_deep)
    has_cred = bool(re.search(r"(password|credential|verify|unlock|suspend)", visible_text.lower()))
    has_risky_url = any(l["risk_score"] >= 0.55 for l in detected_links)
    clickable_links = [l for l in detected_links if not l.get("is_asset")]
    has_off_domain = any(not _same_org_domain(from_dom, l["domain"]) for l in clickable_links)
    has_fin_transfer = bool(
        re.search(r"\b(wire transfers?|gift cards?|western union|crypto wallets?|seed phrases?)\b", visible_text.lower())
    )
    is_freemail = from_dom in FREE_EMAIL_DOMAINS
    beh_sc, _ = behavioral_correlation(
        has_urgency=has_urg,
        has_external_links=has_off_domain,
        has_credential_lang=has_cred,
        has_form=bool(forms),
        has_tunnel_domain=bool(tun),
        sender_brand_mismatch=sm_score >= 0.55,
        has_risky_url=has_risky_url,
        has_fin_transfer=has_fin_transfer,
        is_freemail_sender=is_freemail,
    )

    att_score = 0.0
    if getattr(email, "has_attachments", False):
        for fname in _resolve_attachment_names(email):
            lvl, _ = classify_attachment_risk(str(fname))
            if lvl == "critical":
                att_score = max(att_score, 1.0)
            elif lvl == "high":
                att_score = max(att_score, 0.70)
            elif lvl == "medium":
                att_score = max(att_score, 0.25)

    auth = parse_auth_headers(raw_headers)
    auth_fail = min(
        sum(
            [
                0.35 if auth["spf"] == "fail" else 0.0,
                0.30 if auth["dkim"] == "fail" else 0.0,
                0.35 if auth["dmarc"] == "fail" else 0.0,
            ]
        ),
        1.0,
    )
    auth_pass_bonus = (
        1.0
        if (
            auth["spf"] == "pass"
            and auth["dkim"] == "pass"
            and auth["dmarc"] == "pass"
            and not has_risky_url
            and sm_score < 0.3
        )
        else 0.0
    )

    same_org_clean = (
        1.0
        if (
            bool(from_dom)
            and not is_freemail
            and bool(clickable_links)
            and not has_off_domain
            and dom_rep < 0.20
            and sm_score < 0.20
            and auth_fail == 0.0
            and fc_sc == 0.0
            and js_sc == 0.0
            and att_score < 0.25
            and not has_fin_transfer
        )
        else 0.0
    )

    features = {
        "url_entropy": round(url_ent, 3),
        "domain_rep_score": round(dom_rep, 3),
        "keyword_vector": round(kv, 3),
        "html_complexity": round(html_cplx, 3),
        "link_mismatch_score": round(lm_score, 3),
        "js_score": round(js_sc, 3),
        "tunnel_domain_flag": tun,
        "homograph_flag": hg_f,
        "lookalike_flag": la_f,
        "sender_mismatch_score": round(sm_score, 3),
        "form_cred_score": round(fc_sc, 3),
        "behavioral_score": round(beh_sc, 3),
        "attachment_risk_score": round(att_score, 3),
        "auth_fail_score": round(auth_fail, 3),
        "auth_pass_bonus": auth_pass_bonus,
        "same_org_clean": same_org_clean,
    }

    learn_st = _load_learning_state()
    w_deltas = learn_st.get("weight_deltas") or {}
    bias_delta = float(learn_st.get("bias_delta", 0.0) or 0.0)
    _, prior_logit = _learned_sender_prior(from_email)
    has_hard_trap = bool(
        tun or dom_rep >= 0.60 or fc_sc >= 0.60 or att_score >= 0.65
        or sm_score >= 0.55 or hg_f or la_f or has_fin_transfer
    )
    if prior_logit < 0 and has_hard_trap:
        prior_logit = 0.0

    z = (
        _DEEP_BIAS
        + bias_delta
        + prior_logit
        + sum((_DEEP_W.get(k, 0.0) + float(w_deltas.get(k, 0.0))) * v for k, v in features.items())
    )
    ml_score = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z))))

    # User feedback override
    eid = safe_str(getattr(email, "id", ""))
    fb = _load_feedback().get(eid) if eid else None
    if fb == 0:
        ml_score = min(ml_score, 0.08)
    elif fb == 1:
        ml_score = max(ml_score, 0.95)

    # Confidence reflects distance from the 0.50 decision boundary
    conf = min(0.99, 0.56 + abs(ml_score - 0.5) * 0.86)
    samples = int(learn_st.get("samples", 0) or 0)
    model_name = (
        f"MailShield-DeepNet-v11 ({samples} learned)" if samples > 0 else "MailShield-DeepNet-v11"
    )

    return {
        "score": round(ml_score, 3),
        "confidence": round(conf, 3),
        "model_used": model_name,
        "features": features,
        "reasons": [],
        "detected_forms": forms,
        "detected_buttons": detect_buttons(body_html),
        "detected_js": js_f,
    }


# ══════════════════════════════════════════════════════════════════════
#  DEEP ANALYSIS WORKER
# ══════════════════════════════════════════════════════════════════════

class DeepAnalysisWorker(QThread):
    progress = pyqtSignal(str, int)
    finished = pyqtSignal(dict)

    STAGES = [
        ("Parsing email structure", 8),
        ("Extracting & normalising URLs", 20),
        ("Checking domain & lookalike reputation", 34),
        ("Homograph & punycode detection", 46),
        ("Analysing HTML & JavaScript", 58),
        ("Form & credential detection", 70),
        ("Behavioral correlation", 82),
        ("Running DeepNet-v11 adaptive ML", 92),
        ("Finalising threat score", 100),
    ]

    def __init__(self, email):
        super().__init__()
        self.email = email

    def run(self):
        try:
            for stage, pct in self.STAGES:
                self.progress.emit(stage, pct)
                self.msleep(90)
            self.finished.emit(deep_analysis(self.email))
        except Exception as e:
            self.finished.emit({"error": str(e)})


def enhanced_analysis(email) -> Dict:
    return normal_analysis(email)


def update_model_from_feedback(email_id: str, label: int, email=None):
    """Persist user feedback and update online adaptive weights + sender/domain priors."""
    if not email_id or label not in (0, 1):
        return
    data = _load_feedback()
    data[str(email_id)] = int(label)
    _save_feedback(data)

    if email is None:
        return

    try:
        from types import SimpleNamespace

        st = _load_learning_state()
        from_email = safe_str(getattr(email, "from_email", "")).strip().lower()
        dom = safe_split(from_email, "@")[-1].strip() if "@" in from_email else ""
        eff = extract_effective_domain(dom) if dom else ""
        bucket = "phish" if int(label) == 1 else "safe"

        if from_email:
            rec = st["sender_stats"].setdefault(from_email, {"safe": 0, "phish": 0})
            rec[bucket] = int(rec.get(bucket, 0)) + 1
        if eff and dom not in FREE_EMAIL_DOMAINS:
            drec = st["domain_stats"].setdefault(eff, {"safe": 0, "phish": 0})
            drec[bucket] = int(drec.get(bucket, 0)) + 1

        # Compute un-overridden feature vector & prediction for bounded online SGD step
        probe = SimpleNamespace(
            id="",
            from_email=getattr(email, "from_email", ""),
            from_name=getattr(email, "from_name", ""),
            subject=getattr(email, "subject", ""),
            body_text=getattr(email, "body_text", ""),
            body_html=getattr(email, "body_html", ""),
            raw_headers=getattr(email, "raw_headers", ""),
            has_attachments=getattr(email, "has_attachments", False),
            attachment_names=_resolve_attachment_names(email),
        )
        res = deep_analysis(probe)
        feats = res.get("features") or {}
        pred = float(res.get("score", 0.5))
        err = float(label) - pred
        lr = 0.25

        w_deltas = st.setdefault("weight_deltas", {})
        for k, val in feats.items():
            if k in ("auth_pass_bonus", "same_org_clean"):
                continue
            if abs(float(val)) > 0.0:
                updated = float(w_deltas.get(k, 0.0)) + lr * err * float(val)
                w_deltas[k] = round(max(-0.85, min(0.85, updated)), 4)

        b_updated = float(st.get("bias_delta", 0.0)) + lr * 0.4 * err
        st["bias_delta"] = round(max(-0.60, min(0.60, b_updated)), 4)
        st["samples"] = int(st.get("samples", 0)) + 1
        _save_learning_state(st)
    except Exception:
        pass
