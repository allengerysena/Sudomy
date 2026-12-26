#!/usr/bin/env python3
"""Look for endpoints, keys and subdomains in the JavaScript of the live hosts

js_analysis.py <folder of the scan> <domain> <name=value ...>

Reads the start page of every live host, then the scripts these pages use, then the
scripts that the archives know. Only hosts of the domain get a request. A key that is
found is only written down, it is never tried out.
"""
import signal

# Ctrl+C before there is anything to save just ends it
signal.signal(signal.SIGINT, signal.SIG_DFL)

import hashlib
import ipaddress
import math
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from functools import lru_cache
from urllib.parse import urljoin, urlsplit

folder, domain = sys.argv[1], sys.argv[2].lower()
option = dict(i.split("=", 1) for i in sys.argv[3:])
THREADS = int(option.get("threads") or 10)
MAX_FILES = int(option.get("max") or 1000)
MAX_SIZE = 5_000_000  # bytes of one file
TIMEOUT = 10  # seconds without an answer
MAX_TIME = 30  # seconds for one file
MAX_FAILS = 3  # then a host is left alone

RESET, GREEN, YELLOW = "\033[0m", "\033[0;32m", "\033[1;33m"

# The same in every website, only costs time
LIBRARY = re.compile(r"/wp-(?:includes|admin)/|/node_modules/|/cdn-cgi/|(?:^|[/._-])(?:jquery|bootstrap|popper|swiper|slick|owl|moment|lodash"
                     r"|underscore|modernizr|font-?awesome|select2|datatables|tinymce|ckeditor|mathjax|highlight|prism|polyfills?|recaptcha"
                     r"|gtm|gtag|analytics|pdf\.worker|lightbox|fancybox|isotope|masonry|parallax|wow|aos|gsap|chart|leaflet)(?=[/._-]|$)", re.I)
ASSET = re.compile(r"\.(?:png|jpe?g|gif|svg|webp|avif|ico|css|scss|less|woff2?|ttf|otf|eot|mp[34]|webm|ogg|map|md|ts|tsx|jsx|vue|js|mjs)(?:[?#]|$)", re.I)
ENDPOINT = re.compile(r"""(["'`])((?:https?:)?//[\w.-]+(?::\d+)?(?:/[^"'`\s<>\\^|]*)?"""
                      r"""|/[A-Za-z0-9_$~.-][^"'`\s<>\\^|()*;,]*"""
                      r"""|(?:api|v\d|rest|graphql|admin|auth|ajax|oauth2?|internal)/[^"'`\s<>\\^|()*;,]+)\1""")
# The framework itself, in every Next.js website
FRAMEWORK = re.compile(r"/(?:_(?:next|head|index|tree|full|log|app|document|error|global-error|not-found)(?:/|$)|ROOT/|\$\{[^}]*\}/?$)")
# name, texts of which one has to be there (a lot faster than the pattern), pattern
KEYS = [(name, hints.split(), re.compile(pattern)) for name, hints, pattern in (
    ("AWS access key", "AKIA ASIA", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("Google API key", "AIza", r"\bAIza[\w-]{35}(?![\w-])"),
    ("Google OAuth secret", "GOCSPX-", r"\bGOCSPX-[\w-]{28}(?![\w-])"),
    ("GitHub token", "ghp_ gho_ ghu_ ghs_ ghr_ github_pat_", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{50,})"),
    ("GitLab token", "glpat-", r"\bglpat-[\w-]{20,}"),
    ("Slack token", "xox", r"\bxox[abeprs]-[\w-]{10,}"),
    ("Slack webhook", "hooks.slack.com", r"https://hooks\.slack\.com/services/T\w+/B\w+/\w+"),
    ("Discord webhook", "/api/webhooks/", r"https://(?:\w+\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+"),
    ("Telegram bot token", ":AA", r"\b\d{8,10}:AA[\w-]{33}(?![\w-])"),
    ("Stripe secret key", "k_live_", r"\b[sr]k_live_[0-9A-Za-z]{20,}"),
    ("Midtrans server key", "Mid-server-", r"\b(?:SB-)?Mid-server-[\w-]{16,}"),
    ("Xendit key", "xnd_", r"\bxnd_(?:production|development)_\w{20,}"),
    ("SendGrid key", "SG.", r"\bSG\.[\w-]{22}\.[\w-]{43}"),
    ("Mailgun key", "key-", r"\bkey-[0-9a-f]{32}\b"),
    ("Twilio key", "SK", r"\bSK[0-9a-f]{32}\b"),
    ("OpenAI or Anthropic key", "sk-", r"\bsk-(?:proj-|ant-)[\w-]{20,}"),
    ("npm token", "npm_", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("Private key", "PRIVATE", r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"),
    ("JWT", ".eyJ", r"\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}"),
    ("Password in a URL", "@", r"\bhttps?://[^\s\"'`/:@<>{}$]+:[^\s\"'`/:@<>{}$]{3,}@[\w.-]+"),
    ("Cloud storage", "amazonaws.com firebaseio.com firebasedatabase.app blob.core.windows.net digitaloceanspaces.com storage.googleapis.com", r"\b[\w.-]+\.(?:s3[\w.-]*\.amazonaws\.com|firebaseio\.com|firebasedatabase\.app|blob\.core\.windows\.net|digitaloceanspaces\.com)"
                      r"|\bs3[\w.-]*\.amazonaws\.com/[\w.-]+|\bstorage\.googleapis\.com/[\w.-]+"),
)]
ASSIGNED = re.compile(r"""(?:secret(?:[_-]?key)?|passw(?:or)?d|api[_-]?key|access[_-]?key(?:[_-]?id)?|access[_-]?token|auth[_-]?token|private[_-]?key)"""
                      r"""["']?\s*[:=]\s*(["'`])([^"'`\s]{8,120})\1""", re.I)
PLACEHOLDER = re.compile(r"example|your[_-]?|placeholder|xxxx|\*\*\*|123456789|changeme|undefined|[${}<>()]|^https?:|^/|^[a-z]+(?:[-_.][a-z]+)*$", re.I)


def lines(name):
    try:
        with open(os.path.join(folder, option[name]), errors="replace") as f:
            return [i.strip() for i in f if i.strip()]
    except (OSError, KeyError):
        return []


def in_scope(host):
    return host == domain or (host or "").endswith("." + domain)


# ---- network: use the addresses that dnsx found, every other name is only asked once
addresses = {}
for line in lines("dnsx"):
    addresses.setdefault(line.split()[0].lower(), []).append(line.split()[-1])
system_lookup = socket.getaddrinfo


@lru_cache(maxsize=None)
def resolve(host):
    ips = addresses.get(host) or list(dict.fromkeys(i[4][0] for i in system_lookup(host, None, socket.AF_INET, socket.SOCK_STREAM)))
    if option.get("internal") != "true":
        ips = [i for i in ips if ipaddress.ip_address(i).is_global]
    return ips


def lookup(host, port, *args, **kwargs):
    if not in_scope(host):  # a proxy from the environment
        return system_lookup(host, port, *args, **kwargs)
    ips = resolve(host)
    if not ips:
        raise OSError("internal address")
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in ips]


socket.getaddrinfo = lookup


class StayInScope(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, newurl) if in_scope(urlsplit(newurl).hostname) else None


# Only reads public files, a wrong certificate does not matter
no_check = ssl.create_default_context()
no_check.check_hostname = False
no_check.verify_mode = ssl.CERT_NONE
opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=no_check), StayInScope)
opener.addheaders = [("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36")]
fails = {}


def fetch(url, size=MAX_SIZE):
    """(address after redirects, status, text), nothing when there is no answer"""
    host = urlsplit(url).hostname
    if fails.get(host, 0) >= MAX_FAILS:
        return None
    end = time.monotonic() + MAX_TIME
    try:
        try:
            answer = opener.open(url, timeout=TIMEOUT)
        except urllib.error.HTTPError as error:
            answer = error
        with answer:
            data = b""
            while len(data) < size and time.monotonic() < end:
                part = answer.read1(min(65536, size - len(data)))  # read() would wait for all of it
                if not part:
                    break
                data += part
            return answer.geturl() or url, answer.status, data.decode("utf-8", "replace")
    except Exception:  # whatever a strange server does, the other files still count
        fails[host] = fails.get(host, 0) + 1
        return None


# ---- what is found, name: where it was found
endpoints, keys, new_names, maps = {}, {}, {}, {}
known = {i.lower() for i in lines("subdomain")} | {domain}
AFTER_DOMAIN = re.compile(re.escape(domain) + r"(?![\w-]|\.\w)", re.I)


def before(pattern, text, position):
    """The part right before a position that matches, a lot faster than a pattern that starts with it"""
    match = re.search(pattern + "$", text[max(0, position - 200):position], re.I)
    return match and match[0]


def entropy(text):
    return -sum(n / len(text) * math.log2(n / len(text)) for n in map(text.count, set(text)))


def show(mark, text):
    print("\t %s %s" % (mark, text), flush=True)


def analyse(text, source, base):
    """Collect everything from one script. Returns the scripts it mentions"""
    text = re.sub(r"\\u002f|\\/", "/", text, flags=re.I)
    scripts, count = [], 0
    for match in ENDPOINT.finditer(text):
        found = match[2]
        if len(found) < 3 or re.search(r"[\[\]]|^/[/.]*$", found):
            continue
        try:
            url = urljoin(base, "/" + found if re.match(r"\w+/", found) and "//" not in found else found)
            if not in_scope((urlsplit(url).hostname or "").lower()):
                continue
        except ValueError:
            continue
        if re.search(r"\.m?js(?:[?#]|$)", url):
            scripts.append(url)
        elif not ASSET.search(url) and urlsplit(url).path.strip("/") and not FRAMEWORK.match(urlsplit(url).path):
            count += url not in endpoints
            endpoints.setdefault(url, source)
    if count:
        show("-", "%s [%s%d endpoint%s%s]" % (source, GREEN, count, "s" * (count > 1), RESET))

    hits = [(name, m[0]) for name, hints, pattern in KEYS if any(i in text for i in hints) for m in pattern.finditer(text)]
    values = [value for _, value in hits]
    for m in ASSIGNED.finditer(text):
        value = m[2]
        if re.search(r"\d", value) and re.search(r"[a-z]", value, re.I) and entropy(value) >= 2.5 and not PLACEHOLDER.search(value) \
                and not any(value in i or i in value for i in values):
            hits.append((before(r"[\w-]*", text, m.start()) + re.match(r"[\w-]+", m[0])[0], value))
    for hit in hits:
        if hit not in keys:
            keys[hit] = source
            show(YELLOW + "!" + RESET, "%s: %s (%s)" % (hit + (source,)))
    for m in AFTER_DOMAIN.finditer(text):
        labels = before(r"(?<![\w.-])(?:[a-z0-9_](?:[a-z0-9_-]*[a-z0-9])?\.)*", text, m.start())
        if labels is None:  # the end of another domain
            continue
        name = (labels + domain).lower()
        if name not in known:
            known.add(name)
            new_names[name] = source
            show("+", "New subdomain: %s (%s)" % (name, source))
    return scripts


# ---- the queue: start pages, their scripts, then the scripts of the archives
pages = {}
for url in sorted(lines("httprobe")):  # https comes after http and wins
    if in_scope(urlsplit(url).hostname):
        pages[urlsplit(url).hostname] = url
now, later = deque(("page", i, i) for i in pages.values()), deque()
queued, contents, analysed = set(), set(), []


def add(queue, url, base):
    try:
        parts = urlsplit(url)
        name = (parts.hostname, parts.path)
        parts.port  # a wrong one raises ValueError
    except ValueError:
        return
    if parts.scheme in ("http", "https") and in_scope(name[0]) and name not in queued and not LIBRARY.search(name[1]):
        queued.add(name)
        queue.append(("script", url, base))


for url in lines("archive"):
    url = re.sub(r"[?#].*", "", url)
    try:
        host = urlsplit(url).hostname
    except ValueError:
        continue
    if url.lower().endswith(".js") and host in pages:
        # The archives mix http, https and port 80, the host answers on this one
        add(later, urljoin(pages[host], urlsplit(url).path), pages[host])


def done(kind, url, base, answer):
    if not answer:
        return
    final, status, text = answer
    if kind == "page":
        for i in re.findall(r"""<(?:script|link)\b[^>]*?\b(?:src|href)=["']?([^"'\s>]+\.m?js\b[^"'\s>]*)""", text, re.I):
            add(now, urljoin(final, i.replace("&amp;", "&")), final)
        inline = "\n".join(re.findall(r"<script\b[^>]*>(.*?)</script>", text, re.I | re.S))
        if inline.strip():
            for i in analyse(inline, final, final):
                add(now, i, final)
    elif kind == "map":
        if status == 200 and text.lstrip().startswith("{"):
            maps[url] = base
            show("+", "Source map: %s" % url)
    elif status == 200 and not text.lstrip()[:1] == "<":  # a page instead of the script, it is gone
        digest = hashlib.sha1(text.encode()).digest()
        if digest in contents:
            return
        contents.add(digest)
        analysed.append(url)
        for i in analyse(text, url, base):
            add(now, i, base)
        source_map = re.search(r"//[#@] ?sourceMappingURL=(?!data:)(\S+)", text[-2000:])
        if source_map and in_scope(urlsplit(urljoin(final, source_map[1])).hostname):
            now.append(("map", urljoin(final, source_map[1]), url))


def save():
    def write(name, items):
        with open(os.path.join(folder, option["result"], name), "w") as f:
            f.writelines("%s\n" % i for i in sorted(items))
    write("endpoints.txt", endpoints)
    write("keys.txt", ("%s: %s (%s)" % (name, value, source) for (name, value), source in keys.items()))
    write("subdomains.txt", new_names)
    write("sourcemaps.txt", maps)
    write("files.txt", analysed)


os.makedirs(os.path.join(folder, option["result"]), exist_ok=True)
pool, running, scripts = ThreadPoolExecutor(THREADS), {}, 0
signal.signal(signal.SIGINT, signal.default_int_handler)
try:
    while now or later or running:
        while (now or later) and len(running) < THREADS:
            job = (now or later).popleft()
            if job[0] == "script":
                if scripts >= MAX_FILES:
                    continue
                scripts += 1
            running[pool.submit(fetch, job[1], 200 if job[0] == "map" else MAX_SIZE)] = job
        for future in wait(running, timeout=0.5, return_when=FIRST_COMPLETED)[0]:
            done(*running.pop(future), future.result())
except KeyboardInterrupt:
    pass
signal.signal(signal.SIGINT, signal.SIG_IGN)
save()
print()
for name, count in (("JavaScript files", len(analysed)), ("Endpoints\t", len(endpoints)), ("Keys, not tested", len(keys)),
                    ("New subdomains", len(new_names)), ("Source maps\t", len(maps))):
    print("    %s⍥%s  %s\t[%s%d%s]" % (YELLOW, RESET, name, GREEN, count, RESET))
if len(queued) > MAX_FILES and scripts >= MAX_FILES:
    print("    %s!%s  Only the first %d of %d files, see JS_MAX_FILES in sudomy.conf" % (YELLOW, RESET, MAX_FILES, len(queued)))
sys.stdout.flush()
os._exit(0)  # do not wait for the requests that are still running after Ctrl+C
