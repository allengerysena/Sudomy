#-Metadata----------------------------------------------------#
#  Filename: Sudomy - Subdomain Enumeration & Analysis        #
#-Info--------------------------------------------------------#
#  This file is part of Sudomy project                        #
#  Helper for the engines that read a JSON API                #
#-Licence-----------------------------------------------------#
#  MIT License ~ http://opensource.org/licenses/MIT           #
#-------------------------------------------------------------#

# STATUS_LINE <label> [error]
# Set ROW to the status line of a source: ✓, or ✕ and the reason.
STATUS_LINE() {
  if [[ -z "${2}" ]]; then
    printf -v ROW "    ${YELLOW}⍥${RESET}  %-33s[${GREEN} ✓ ${RESET}]" "${1}"
  else
    printf -v ROW "    ${YELLOW}⍥${RESET}  %-33s[${RED} ✕ ${RESET}] %s" "${1}" "${2}"
  fi
}

# SOURCE_STATUS <label> [error]
# Report the result of a source, to the live list of RUN_SOURCES or as a line.
SOURCE_STATUS() {
  if [[ -n "${STATUS_DIR}" ]]; then
    printf '%s' "${2}" >"${STATUS_DIR}/.${1}" && mv "${STATUS_DIR}/.${1}" "${STATUS_DIR}/${1}"
  else
    STATUS_LINE "${1}" "${2}"
    printf '%s\n' "${ROW}"
  fi
}

# FETCH_JSON <label> <file> <curl arguments ...>
# Save a JSON response to <file>. Third-party sources often answer with an HTML
# error page or a rate limit message; feeding that to jq is what caused
# "parse error: Invalid numeric literal". On any failure <file> is left empty,
# FETCH_ERROR holds the reason and the return code is 1.
# An empty <label> prints no status line. Set FETCH_ALLOW=<code> to accept one
# extra HTTP status as a valid answer, FETCH_RETRY=0 to never retry,
# FETCH_TYPE=text for a source that answers with plain text instead of JSON,
# FETCH_TYPE=html for a web page (the engine has to check the content),
# FETCH_TIMEOUT=<seconds> to change the time limit (0 is no limit).
FETCH_JSON() {
  local label="${1}" file="${2}" code
  shift 2
  FETCH_ERROR=""

  code=$(curl --silent --connect-timeout 15 --max-time "${FETCH_TIMEOUT:-120}" \
    --retry "${FETCH_RETRY:-2}" --retry-delay 3 --retry-max-time 60 \
    --output "${file}" --write-out '%{http_code}' "$@")

  if [[ $? == 130 ]]; then
    # Ctrl+C: keep the complete lines of a plain text list
    FETCH_ERROR="skipped"
    if [[ "${FETCH_TYPE}" == text ]]; then
      [[ -n "$(tail -c 1 "${file}")" ]] && sed -i '$d' "${file}"
      grep -aF "${DOMAIN}" "${file}" | grep -av '^[[:space:]]*<' >"${file}.part"
      mv "${file}.part" "${file}"
      [[ -n "${label}" ]] && SOURCE_STATUS "${label}" "${FETCH_ERROR}"
      return 1
    fi
  elif [[ "${code}" == 000 ]]; then
    FETCH_ERROR="unreachable"
  elif [[ "${code}" != 2?? && "${code}" != "${FETCH_ALLOW:-none}" ]]; then
    FETCH_ERROR="HTTP ${code}"
  elif [[ "${FETCH_TYPE}" == text ]]; then
    # An HTML page is never a valid answer
    grep -a -m1 '[^[:space:]]' "${file}" | grep -a -q '^[[:space:]]*<' && FETCH_ERROR="invalid response"
  elif [[ "${FETCH_TYPE}" == html ]]; then
    :
  elif ! jq empty "${file}" >/dev/null 2>&1; then
    FETCH_ERROR="invalid response"
  fi

  [[ -n "${FETCH_ERROR}" ]] && : >"${file}"
  [[ -n "${label}" ]] && SOURCE_STATUS "${label}" "${FETCH_ERROR}"
  [[ -z "${FETCH_ERROR}" ]]
}
