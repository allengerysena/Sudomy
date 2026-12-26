#!/usr/bin/env python3
"""Save what is worth a look first: summary.py <folder> <domain> <name=file ...>

It only reads the results of the scan, the target does not get any request.
"""
import ipaddress
import os
import re
import sys

folder, domain = sys.argv[1:3]
files = dict(i.split("=", 1) for i in sys.argv[3:])

NOT_PRODUCTION = re.compile(r"(?:^|[._-])(?:dev(?:el(?:opment)?)?|uat|stg|stag(?:e|ing)|tes(?:t|ting)?|qa|sandbox|demo|beta"
                            r"|pre-?prod|old|backup|bak)\d*(?=$|[._-])")
LOGIN = re.compile(r"\b(?:log[ -]?in|log[ -]?on|sign[ -]?in|masuk|webmail|phpmyadmin|adminer|grafana|kibana|jenkins|gitlab|jira|confluence"
                   r"|zabbix|nagios|cacti|sonarqube|portainer|proxmox|webmin|roundcube|zimbra|outlook web app|keycloak|fortinet|globalprotect"
                   r"|(?:admin|control)[ -]?panel|swagger ui)\b", re.I)
# Ports that nearly every web, mail, DNS or VPN server has
COMMON = {"80/tcp", "443/tcp", "443/udp", "53/tcp", "53/udp", "25/tcp", "110/tcp", "143/tcp", "465/tcp", "587/tcp", "993/tcp", "995/tcp",
          "123/udp", "500/udp", "4500/udp", "1701/udp"}
# Services that should not be open to everybody
SENSITIVE = {21: "FTP", 23: "Telnet", 111: "RPC", 135: "RPC", 139: "SMB", 161: "SNMP", 389: "LDAP", 445: "SMB", 512: "rexec", 513: "rlogin",
             514: "rsh", 623: "IPMI", 873: "rsync", 1099: "Java RMI", 1433: "MSSQL", 1521: "Oracle", 2049: "NFS", 2375: "Docker",
             2376: "Docker", 2379: "etcd", 3306: "MySQL", 3389: "RDP", 4899: "Radmin", 5432: "PostgreSQL", 5601: "Kibana", 5900: "VNC",
             5984: "CouchDB", 5985: "WinRM", 5986: "WinRM", 6379: "Redis", 6443: "Kubernetes", 7001: "WebLogic", 8006: "Proxmox",
             8009: "AJP", 8086: "InfluxDB", 8291: "MikroTik Winbox", 8728: "MikroTik API", 9200: "Elasticsearch", 9300: "Elasticsearch",
             10000: "Webmin", 10250: "Kubelet", 11211: "Memcached", 15672: "RabbitMQ", 27017: "MongoDB", 33060: "MySQL"}
KNOWN = {22: "SSH", 1723: "PPTP", 2077: "cPanel WebDisk", 2078: "cPanel WebDisk", 2079: "cPanel calendar", 2080: "cPanel calendar",
         2082: "cPanel", 2083: "cPanel", 2086: "WHM", 2087: "WHM", 2095: "webmail", 2096: "webmail"}


def lines(name):
    """The lines of a result without colours, nothing when the step did not run"""
    try:
        with open(os.path.join(folder, files[name]), errors="replace") as f:
            return [i for i in (re.sub(r"\033\[[0-9;]*m", "", line).strip() for line in f) if i]
    except (OSError, KeyError):
        return []


def host(url):
    return re.sub(r"^https?://", "", url)


def unique(items):
    return list(dict.fromkeys(items))


subdomains = lines("subdomain")
addresses = {}  # subdomain: [ip, ...]
for line in lines("dnsx") + lines("resolver"):
    name, _, ip = line.partition(" ")
    if ip.strip():
        addresses.setdefault(name, []).append(ip.strip())
names = {}  # ip: [subdomain, ...]
for name, ips in addresses.items():
    for ip in unique(ips):
        names.setdefault(ip, []).append(name)

# httpx: "url [status] [length] [title] [technology]", an empty title or technology is left out
pages = {}  # host: (url, status, title and technology)
for line in lines("httpx"):
    match = re.match(r"(https?://\S+) \[([\d,]*)\] \[\d*\] ?(.*)", line)
    if match:
        pages[host(match[1])] = match.groups()
status = {}  # host: (url, status), https wins when it answers
for line in sorted(lines("httpstatus")):
    url, code = (line.split() + [""])[:2]
    if host(url) not in status or code != "000":
        status[host(url)] = (url, code)
live = unique(sorted(host(i) for i in lines("httprobe")) + sorted(pages))


def show(name):
    """url, status and title of a host"""
    url, code, rest = pages.get(name, ("", "", ""))
    # httpx sometimes only has the redirect from http
    if name in status and (not code or not url.startswith("https")):
        url, code = status[name]
    return ("%s [%s] %s" % (url or name, code, rest)).replace(" []", "").strip()


def closed(name):
    """Nothing to see there: not found or no answer"""
    return bool(re.search(r"\[(?:404|000)\]", show(name)))


# ---- the lists
takeover = [re.sub(r"\s+", " ", i.lstrip("- ")) for i in lines("takeover") if "not vulnerable" not in i.lower()]
takeover += ["%s (CNAME to a name that does not exist)" % i for i in unique(j.split()[0] for j in lines("nxdomain"))]

login = [i for i in sorted(pages) if LOGIN.search(pages[i][2])]
login += [i for i in live if i not in login and "401" in (pages.get(i, ("", ""))[1], status.get(i, ("", ""))[1])]

found, ip = [], None
for line in lines("ports"):
    if not line.startswith("- "):
        ip = line
        continue
    ports = [i for i in line[2:].split() if i not in COMMON and "/" in i]
    sensitive = [i for i in ports if int(i.split("/")[0]) in SENSITIVE]
    if ports:
        label = lambda i: " ".join(filter(None, [i.replace("/tcp", ""), {**SENSITIVE, **KNOWN}.get(int(i.split("/")[0]))]))
        who = names.get(ip, [])
        found.append((-len(sensitive), "%s: %s%s" % (ip, ", ".join(map(label, sensitive + [i for i in ports if i not in sensitive])),
                      " (%s%s)" % (", ".join(who[:2]), ", +%d" % (len(who) - 2) if len(who) > 2 else "") if who else "")))
ports = [i for _, i in sorted(found, key=lambda i: i[0])]

inside = {}
for line in sorted(lines("internal")):
    name, ip = line.split()
    inside.setdefault(name, []).append(ip + (" (the computer that runs the scan)" if ipaddress.ip_address(ip).is_loopback else ""))
inside = ["%s %s" % (name, ", ".join(ips)) for name, ips in inside.items()]

# Without a probe there is no list of live hosts, then every name counts
test_hosts = [i for i in (live or sorted(subdomains)) if NOT_PRODUCTION.search(i.split("." + domain)[0] if "." + domain in i else "")]
test_hosts.sort(key=closed)

# ---- output
with open(os.path.join(folder, files["summary"]), "w") as out:
    # A number is left out when nothing looked for it, like the addresses in a scan without dnsx
    totals = [("Subdomains", len(subdomains))] + [i for i in (("With an IP address", len(addresses)), ("Live hosts", len(live))) if i[1]]
    out.write("Summary of %s\n\n%s" % (domain, "".join("%s: %d\n" % i for i in totals)))
    if files.get("skipped"):
        out.write("\nSkipped with Ctrl+C, the lists can be incomplete: %s\n" % files["skipped"])
    lists = (("Possible subdomain takeover", takeover), ("Keys in JavaScript, not tested", lines("jskeys")), ("Login page or password needed", [show(i) for i in login]),
             ("Unusual open ports (Shodan)", ports), ("Development or test hosts", [show(i) for i in test_hosts]),
             ("Subdomains only found in JavaScript", lines("jsnames")), ("Source maps with the original code", lines("jsmaps")),
             ("Internal IP address in the public DNS", inside))
    for title, items in lists:
        if items:
            out.write("\n%s [%d]\n" % (title, len(items)))
            out.writelines("  - %s\n" % i for i in items)
    if not any(items for _, items in lists):
        out.write("\nNothing stands out\n")
