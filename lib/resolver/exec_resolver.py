#!/usr/bin/env python3
import os
import re
import signal
import sys

# Ctrl+C skips this step in sudomy: stop at once, every result is already saved
signal.signal(signal.SIGINT, signal.SIG_DFL)

from concurrent.futures import ThreadPoolExecutor, as_completed

import pydig


def get_lines(fname):
    with open(fname, "r") as f:
        lines = [l.strip() for l in f.readlines()]
        return lines

RESET="\033[0m"			# Normal Colour
RED="\033[0;31m" 		# Error / Issues
GREEN="\033[0;32m"		# Successful
BOLD="\033[01;01m"    		# Highlight
WHITE="\033[1;37m"		# BOLD
YELLOW="\033[1;33m"		# Warning
PADDING="  "
ip_regex = "^((25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])\.){3}(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])$"

def print_live(text):
    print(f"{PADDING}{YELLOW}{PADDING}⍥{PADDING}{RESET}[{GREEN}RESOLVER{RESET}]\t{text}", flush=True)

def cyan(text):
    print('\033[36m {} \033[0m'.format(text))

def validate_ips(ip_list):
    valid_ips = []
    for ip in ip_list:
        if(re.search(ip_regex, ip)):
            valid_ips.append(ip)
    return valid_ips

def write_domain_ip(domain):
    with open("resolver_ips.txt", "a+") as fh:
        domain_name = str(domain).split(" ")[0]
        ip_addr = str(domain).split(" ")[1]
        fh.writelines(f"{domain_name} {ip_addr}\n")

# "address:port" of the DNS relay, empty when it is not running
relay = os.environ.get("DNS_RELAY", "").split(":")
SERVERS, OPTIONS = ([relay[0]], ["-p", relay[1]]) if len(relay) == 2 else (["1.1.1.1", "1.0.0.1"], [])

def resolver(domain):
    resolve = pydig.Resolver(executable='/usr/bin/dig', nameservers=SERVERS, additional_args=['+time=10'] + OPTIONS)
    ips = validate_ips(resolve.query(domain, 'A'))
    return f"{domain} {ips[0] if ips else ''}"

if __name__ == '__main__':
    domains = get_lines(str(sys.argv[1]))
    with ThreadPoolExecutor(max_workers=max(1, min(255, len(domains)))) as pool:
        # Print and save every result as soon as it is known
        for job in as_completed([pool.submit(resolver, i) for i in domains]):
            if job.exception() is None:
                write_domain_ip(job.result())
                print_live(job.result())
