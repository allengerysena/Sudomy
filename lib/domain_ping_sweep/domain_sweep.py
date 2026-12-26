#!/usr/bin/env python3
import signal
import subprocess
import sys

# Ctrl+C skips this step in sudomy: stop at once, every result is already saved
signal.signal(signal.SIGINT, signal.SIG_DFL)

from concurrent.futures import ThreadPoolExecutor, as_completed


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

def print_live(text):
    print(f"{PADDING}{YELLOW}{PADDING}⍥{PADDING}{RESET}[{GREEN}LIVE{RESET}]\t{text}", flush=True)

def cyan(text):
    print('\033[36m {} \033[0m'.format(text))

def pinger(line):
    domain, _, address = line.partition(' ')
    subprocess.check_call(['ping', '-n', '-c1', '-i 0.2', '-W1', address or domain], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return domain

if __name__ == '__main__':
    domains = get_lines(str(sys.argv[1]))
    with ThreadPoolExecutor(max_workers=max(1, min(255, len(domains)))) as pool:
        # Print every live host as soon as it answers, a host that is down raises an exception
        for job in as_completed([pool.submit(pinger, i) for i in domains]):
            if job.exception() is None:
                print_live(job.result())
