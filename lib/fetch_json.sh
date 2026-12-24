#-Metadata----------------------------------------------------#
#  Filename: Sudomy - Subdomain Enumeration & Analysis        #
#-Info--------------------------------------------------------#
#  This file is part of Sudomy project                        #
#  Helper for the engines that read a JSON API                #
#-Licence-----------------------------------------------------#
#  MIT License ~ http://opensource.org/licenses/MIT           #
#-------------------------------------------------------------#

# SOURCE_STATUS <label> [error]
# Print the status line of a source: ✓, or ✕ and the reason.
SOURCE_STATUS() {
  if [[ -z "${2}" ]]; then
    printf "    ${YELLOW}⍥${RESET}  %-33s[${GREEN} ✓ ${RESET}]\n" "${1}"
  else
    printf "    ${YELLOW}⍥${RESET}  %-33s[${RED} ✕ ${RESET}] %s\n" "${1}" "${2}"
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

  if [[ "${code}" == 000 ]]; then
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
