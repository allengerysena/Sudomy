# Change Log
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/)

## [1.1.0] - 2019-08-24
```Initial commit```
 -  Fixing
       - Webarchive : remove email contains on list domain.
       - Docker image : add chromium webdriver for webscreenshot.

       
## [1.1.0] - 2019-08-31
 -  Update
       - Filtering list subdomain result more specific - (subdomain.txt)

## [1.1.0] - 2019-10-21
 -  Update
       - DNSDumpster update regex for retrieving csrfMiddlewaretoken values
    
## [1.1.1] - 2020-02-12
 -  Update
       - CRTSH update regex for retrieving subdomain
   
## [1.1.2] - 2020-02-15
 -  Update
       - Added Identify technologies on websites from domain list
       - Fix Some Bug and Issues

## [1.1.3] - 2020-04-03
 - Update
	- Added Plugin IP DB_PORT
	- Explain :
		- Data Collecting/Scraping open port from 3rd party (Default::Shodan), For right now just using Shodan [Future::Censys,Zoomeye] 
		- So we do not perfom active scan, who collect the port ? Third-party sites (Shodan,Zoomeye,Censys) doing that and perfom active scan and then, we just collected the port from their result   
		- More efficient and effective to collecting port from list ip on target [[ Subdomain > IP Resolver > Crawling > ASN & Open Port ]]
		- Here we can further narrow the targeting port for checking in port scanning

		- List ASN From IP List [running auto on db_port::ip_dbasn.txt]


## [1.1.4] - 2020-04-19
 - Update
	- Added Plugin for Extract URL parameter from domain (--extract-params/-ep)
	- Explain :
		- Data Collecting & Scraping URL Parameter from Passive scan (Default::Web Archive) 
		- Regex using DFA Engine (awk,sed)
		- Support and Collecting URL with multi Parameter to Fuzzing
		- Removing Duplicate Parameter & URL
		- Passive_Collecting_URLParamter.txt : This File is original Collecting URL Parameter without Parsing 
	- Fixing Bug in statement Plugin --db-port

## [1.1.5] - 2020-05-09
 - Update
	- Added New Engine selecting the good third-party sites 
		- RapidDNS 
		- AlienVault 
		- CommonCrawl
		- UrlScanIo 
	- Added Data Collecting Juicy URL & Scraping URL Parameter from Passive scan (Default::Web Archive,CommonCrawl,UrlScanIO)
		- CommonCrawl
		- WebArchive
		- UrlScanIo
	- Added Define path for outputfile (specify an output file when completed)
	- Handling Ouptut Error Entrust [403] 
	- Change the -o Argument to outputfile
	- Fix & Clean Code
	- Remove The engine (Third-party sites) to new folder for easy fixing & patch
	- Update Docker Images - Sudomy 1.1.5#dev

## [1.1.6] - 2020-06-06
 - Update
	- Added binary 3rd pkg to lib/bin for easy management/handling
        - Added New Plugin httpx  
		- Detection urls, ports, title, content-length, status-code, response-body probbing.
		- Smart auto fallback from https to http as default.

        - Added New Plugin dnsprobe                
                - Perform multiple dns queries of your choice with a list of user supplied resolvers

	- Remove the Plugin to new folder for easy fixing, update & path

## [1.1.7] - 2020-06-06
 - Update
        - Added New Plugin webanalyze
	- For using plugin apps-identifider/-ai , you can choice useing wappalyzer or webanalyze (default::wappalyzer)
		- example : ./sudomy -d bugcrowd.com -aI webanalyze 
	- Added Clouder IP Checker (Just run with argument -cf or --dnsprobe -cf )
		- IP Resolve -> Cloudfare IP Checker
	- Added Plugin Websocket Check



## [1.1.8] - 2020-06-29
- Update
        - Added New Plugin Generate Wordlist
	- Generate & make  wordlist based on collecting url resources (wayback,urlscan,commoncrawl)
		- To make that, we Extract All the paramater and path from our domain recon
	- Added New plugin to screenshot using gowitness
		- Default argument -ss (default running: gowitness)
		- You can choice another screenshot tools, like (-ss webscreeenshot)  
	- Update & Added package on "/lib/bin"
	- Added Extract Interest URL Like Document extension (pdf,docx),Javascript,Interesting path & Files
	- Fixing and Added regex to parsing url and parameter
	- Change native subdomain take over to using subjack 
	- Added to check cname (Subdomain > CNAME resolv > NXDOMAIN | Pattern matching )

## [1.1.9] - 2020-10-13
 - Update
        - Added Feature Sending notifications to a slack channel 

## [1.2.0] - 2020-12-14
 - Update
	- Fixed and update regular expresion shodan to crawling subdomain
	- Added Engine/Resources
              - DNSDB - OK
              - Spyse - Ok
              - RiskIQ/PassiveTotal - Ok
              - Facebook Cert Transparency - Ok
	- Remove Entrust Sources (Not accessible) anymore
	- Findsubdomains replace to Spyse
	
## [1.2.1] - 2020-01-09
 - Update
        - Added Feature Generate Network Graph Visualization Subdomain & Virtualhosts	
	- Fixing Bug on Engine/Resources


## [Unreleased]
 - Update
	- Output is now saved per domain: output/<domain>/<date>
	- Network graph is saved as graph.html in that folder, without the nGraph folder
	- Engine status shows ✕ and the reason when a source fails (HTTP error, unreachable, invalid response)
	- AlienVault and DNSDumpster use their API with a free key (ALIENVAULT_API, DNSDUMPSTER_API)
	- Added sources that need no API key: CrtName (crt.name), THC (ip.thc.org), Hexawatch
	- Bundled binaries in lib/bin are used directly when a tool is not installed
	- Ctrl+C skips the running step, keeps its results and goes on with the next step, twice stops the scan
	- Status code check sends 50 requests at the same time, httpx uses 100 threads (THREADS_* in sudomy.conf)
	- Live status of every source while the sources are running, -s runs the sources at the same time
	- dnsx runs first, a subdomain without an IP address is not probed (probe_subdomain.txt has the ones that are)
	- DNS relay (lib/dns_relay) that sends the questions of all steps over a few connections and asks again when an answer is missing (DNS_* in sudomy.conf)
	- The http/https probe uses httpx with 1000 threads, httprobe is used when httpx is too old or the relay does not work
	- Resolver, ping sweep and status code check use the addresses that dnsx found, httpx only checks the hosts that answered the probe
	- Cloudflare check downloads the list of ranges once, not for every IP address
	- JavaScript analysis (-jS/--js-analysis): endpoints, keys, subdomains and source maps in the scripts of the live hosts
	- Every scan saves a summary (summary.txt): possible takeovers, login pages, unusual ports, development hosts, internal addresses
 - Fixing
	- jq parse errors on sources that answer with an error page
	- UrlScan and CommonCrawl request url, Spyse loop on empty response
	- dnsx printed every subdomain twice and did not collect the IP addresses
	- httpx plugin picked the CLI of the Python HTTPX library
	- Missing file error when no url has a parameter
	- RapidDNS always returned 0 subdomains
	- Webarchive counted the lines of an error page as subdomains
	- Resolver and ping sweep never finished on a long list, they now show and save every result at once
	- A name with a space in it from a source broke the network graph and ended up in the IP address list
	- Results of the CNAME check and webanalyze were not indented like the other steps
	- dnsx and the DNS lookup of the takeover check show every result when it is found, not at the end
	- Parameter extraction took minutes without any output and kept the old value next to FUZZ
	- Network graph took minutes for a domain with thousands of subdomains
	- Status code check left out codes it did not know, like 308, 429 and 522
	- Status code check waited forever for a server that does not finish its answer (limit 30 seconds)
	- Hackertarget counted its error message as a subdomain
	- Hackertarget, RapidDNS, VirusTotal and Shodan were shown as ✓ when the request failed
	- Network graph with pyvis 0.3
	- Old IP, ASN and takeover lookup results were mixed in when scanning again on the same day
	- -o/--outfile removed the results of other domains scanned on the same date
	- Live hosts were missing in the results of a big domain because DNS questions got lost
	- A subdomain with the address 127.0.0.1 or an internal one was shown as a live host, that was the own computer or network (internal_ip.txt, PROBE_INTERNAL_IP in sudomy.conf)
 - Remove
	- Web screenshot feature (-sS/--screenshot, gowitness, aquatone)
	- Sources that are shut down or unusable: BinaryEdge, BufferOver, Facebook CT, Riddler, RiskIQ, Spyse, Threatcrowd, Threatminer (and the unused Entrust, Findsubdomains)
	- Sources without a free API for this lookup: Censys, DNSDB
