#-Metadata----------------------------------------------------#
#  Filename: Sudomy - Subdomain Enumeration & Analysis        #
#-Info--------------------------------------------------------#
#  This file is part of Sudomy project                        #
#  Run the sources and the steps, Ctrl+C skips what is running#
#-Licence-----------------------------------------------------#
#  MIT License ~ http://opensource.org/licenses/MIT           #
#-------------------------------------------------------------#

SKIP=false
LAST_INTERRUPT=-9000000
SKIPPED_STEPS="" # for the summary

# Called on Ctrl+C. The terminal also sends it to the running tools, so they
# stop by themselves and the step goes on with the results it already has.
# A loop in a plugin has to check it: [[ ${SKIP} == true ]] && break
ON_INTERRUPT() {
  # Twice means within one second, a later Ctrl+C is meant for the next step
  local now=${EPOCHREALTIME:-${SECONDS}.000000} # microseconds, older versions of bash only know the seconds
  now=${now/[.,]/}
  ((now - LAST_INTERRUPT <= 1000000)) && STOP_SCAN
  LAST_INTERRUPT=${now}
  SKIP=true
  # RUN_SOURCES shows the message below its list
  [[ ${SOURCES_RUNNING} != true ]] && SKIP_MESSAGE
}

SKIP_MESSAGE() {
  echo -e "\r\033[K\n${PADDING}${YELLOW}${PADDING}!${PADDING}${RESET}Skipped, the results so far are kept. Press Ctrl+C twice to stop the scan"
}

# Ctrl+C twice: stop everything and remove the temporary files, they would end up in the next scan
STOP_SCAN() {
  trap '' INT
  kill $(jobs -pr) 2>/dev/null
  wait 2>/dev/null
  rm -f "${OUT}"/*.log "${OUT_RAW_WEBARCHIVE}" "${OUT_RAW_COMMONCRAWL}" "${OUT_RAW_URLSCAN}" \
    "${OUT_JUICY_URL_RAW}" "${OUT_PARAM_URL_PARSING}" "${OUT}/${RESULT_EXTRACT_PARAM}" resolver_ips.txt resume.cfg
  [[ -n "${STATUS_DIR}" ]] && rm -r "${STATUS_DIR}"
  echo -e "\r\033[K\n${BOLD}[${YELLOW}!${RESET}${BOLD}]${RESET} Scan stopped"
  [[ -n "${DATE_LOG}" ]] && echo -e "${PADDING}${YELLOW}${PADDING}⍥${PADDING}${RESET}Results so far:${LGREEN} output/${DOMAIN}/${DATE_LOG}${RESET}"
  exit 130
}

# RUN_STEP <function> [arguments ...]
RUN_STEP() {
  SKIP=false
  "$@"
  # dnsx and httpx leave this file behind when they are interrupted
  [[ ${SKIP} == true ]] && rm -f resume.cfg && SKIPPED_STEPS+=", ${1#exec_}"
  SKIP=false
}

# START_DNS_RELAY
# Many routers drop DNS questions when every one of them opens a new connection, dnsx
# and httpx then miss live hosts. DNS_RELAY is the address of the relay, it stays empty
# when the relay does not work here and the tools ask the servers themselves.
START_DNS_RELAY() {
  local port_file i
  DNS_RELAY=""
  port_file=$(mktemp)
  DNS_SERVERS="${DNS_SERVERS}" DNS_RATE="${DNS_RATE}" python3 lib/dns_relay/dns_relay.py "${port_file}" >/dev/null 2>&1 &
  for i in {1..50}; do
    [[ -s "${port_file}" ]] && break
    sleep 0.1
  done
  if [[ -s "${port_file}" ]] && dig +tries=1 +time=8 @127.0.0.1 -p "$(<"${port_file}")" "${DOMAIN}" A >/dev/null 2>&1; then
    DNS_RELAY="127.0.0.1:$(<"${port_file}")"
  else
    kill $! 2>/dev/null
  fi
  rm "${port_file}"
}

# RUN_SOURCES <label:function ...>
# Run the engines at the same time. On a terminal every source has its own line
# that shows if it is still running, otherwise a line is printed when it is done.
RUN_SOURCES() {
  local item label state lines up="" rows cols frame=0 frames='|/-\' running=true start=${SECONDS} i
  local pids=()
  STATUS_DIR="" SOURCES_RUNNING=true
  read -r rows cols < <(stty size 2>/dev/null </dev/tty)
  # The list has to fit on the screen to be updated in place
  [[ -t 1 ]] && ((rows > $# + 2 && cols >= 60)) && STATUS_DIR=$(mktemp -d)

  for item in "$@"; do
    # With this trap Ctrl+C stops the request of the engine, not the engine itself
    {
      trap ':' INT
      "${item#*:}"
    } &
    pids+=($!)
  done

  if [[ -z "${STATUS_DIR}" ]]; then
    wait || wait # the first one ends on Ctrl+C
    running=false
  fi

  while [[ ${running} == true ]]; do
    running=false lines="" i=0
    ((frame = (frame + 1) % 4))
    for item in "$@"; do
      label=${item%%:*} state="stopped"
      kill -0 "${pids[i++]}" 2>/dev/null && running=true state="running"
      if [[ -f "${STATUS_DIR}/${label}" ]]; then
        state=$(<"${STATUS_DIR}/${label}")
        STATUS_LINE "${label}" "${state:0:cols-47}"
      elif [[ ${state} == running ]]; then
        printf -v ROW "    ${YELLOW}⍥${RESET}  %-33s[${YELLOW} %s ${RESET}] running %ds" "${label}" "${frames:frame:1}" $((SECONDS - start))
      else
        STATUS_LINE "${label}" "${state}"
      fi
      lines+=$'\r'"${ROW}"$'\033[K\n'
    done
    # Go back to the first line and draw the list in one write: the terminal drops
    # pending output on Ctrl+C, half of it would leave the list on the screen twice
    printf '%s\033[K' "${up}${lines}"
    up=$'\033['"$#A"
    [[ ${running} == true ]] && sleep 0.3
  done
  [[ -n "${STATUS_DIR}" ]] && rm -r "${STATUS_DIR}"
  STATUS_DIR="" SOURCES_RUNNING=false
  [[ ${SKIP} == true ]] && {
    SKIP_MESSAGE
    # Ctrl+C is ignored while the lists are merged after this, leave time for the second one
    sleep 1
  }
  SKIP=false
}
