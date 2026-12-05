"""Every constant: user agent, class codes, registry endpoints, and the word lists.

A page, a search hit or a WHOIS reply is decided by these lists, so they live in one place
and no rule is edited here without meaning to change a verdict.
"""
import re
from datetime import timedelta

UA_TOOL = "namecheck/1.0.0"
# Words of letters, digits and hyphens, one space between them. Domains and handles use the
# words joined (util.label), which must be 2 to 31 characters.
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9-]*(?: [A-Za-z0-9-]+)*$")
NAME_MAX = 40
MAX_BODY = 512 * 1024
CACHE_TTL = timedelta(days=7)
KEEP_CLASSES = {"009", "035", "036", "042"}
CLASS9_42 = {"009", "042"}
CLASS35_36 = {"035", "036"}
RDAP_BASES = {
    "com": "https://rdap.verisign.com/com/v1/",
    "app": "https://pubapi.registry.google/rdap/",
    "dev": "https://pubapi.registry.google/rdap/",
    "ai": "https://rdap.identitydigital.services/rdap/",
}
WHOIS_REGISTRY = {"io": "whois.nic.io", "co": "whois.registry.co"}
COM_PREFIXES = ["{n}.com", "get{n}.com", "use{n}.com", "try{n}.com", "{n}hq.com",
                "{n}app.com"]
SOFTWARE_WORDS = [
    "software", "saas", "platform", "app", "erp", "crm", "pos", "api", "cloud", "ai",
    "fintech", "payments", "payment", "accounting", "invoicing", "inventory", "automation",
    "analytics", "dashboard", "workflow", "billing", "payroll", "logistics", "ecommerce",
    "plataforma", "facturación", "facturacion", "contabilidad", "gestión", "gestion",
    "sistema", "sistemas", "aplicación", "aplicacion", "nube", "inteligencia artificial",
    "pagamentos", "contabilidade", "plataforma digital", "software de gestión",
    "system", "systems", "commerce", "e-commerce", "logiciel", "facturation",
    "automatización", "automação", "bedrijfssoftware",
]
PARKED_MARKERS = [
    "hugedomains", "afternic", "sedo", "dan.com", "atom.com", "spaceship.com",
    "godaddy", "domain is for sale", "buy this domain", "this domain is for sale",
    "domain for sale", "make an offer", "domain parking", "parked domain",
    "página de estacionamiento", "dominio en venta", "domain name for sale",
    "related searches", "this domain may be for sale",
]
BLOCKED_MARKERS = [
    "just a moment", "not acceptable", "attention required", "checking your browser",
    "enable javascript and cookies to continue", "access denied", "captcha",
    "ddos protection", "cf-error", "cloudflare",
]
HITS_SEARCH = 8
SEARCH_MAX_RPS = 2
