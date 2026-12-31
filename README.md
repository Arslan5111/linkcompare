# LinkCompare

A small, dependency-free command-line and desktop dashboard tool for comparing how the same websites respond across two network connections (home Wi-Fi, a mobile hotspot, or a VPN).

[Русская документация](README.ru.md)

## Why it exists

A bandwidth test alone doesn't tell you whether the websites you actually need are reachable. LinkCompare repeats light HTTP HEAD requests to the same targets, records results locally, and lets you compare reports after changing connections. Its intended audience is people diagnosing inconsistent connectivity on their own devices and networks. This is an early release; real-world feedback is welcome. There are no claimed download or adoption numbers.

## Desktop dashboard (v0.2)

```sh
python3 desktop.py
```

Open the local browser dashboard. Enter a connection name and up to three permitted websites, select the sample count and optional download test, and click **Run measurement**. Switch connections, run another test, then compare the saved reports. The dashboard can import and export compatible CLI JSON reports.

The local HTTP/DNS/TLS probes run on your computer. The optional bandwidth test runs in your browser and uses Cloudflare's documented speed-test endpoint with four concurrent capped download streams and a 15-second deadline. Quick mode transfers up to 21 MB, Deep up to 101 MB, including a warmup. It measures actual bytes over elapsed time, not the physical maximum link speed. Cloudflare sees the test IP; LinkCompare itself has no analytics. Reports remain in browser local storage unless exported. The local server binds exclusively to loopback and checks Host, Origin and a random session token before accepting probe requests.

For reproducible comparisons, use the same targets, test mode and conditions. Stop the local server with Ctrl+C.

## Quick start (CLI)

Requires Python 3.9 or newer. No packages or API keys needed.

1. Connect your computer to your first network, such as home Wi-Fi.
2. Run:

```sh
python3 linkcompare.py probe --label wifi --out wifi.json --samples 10
```

3. Switch to your mobile hotspot or other connection and repeat with the same targets and settings.

```sh
python3 linkcompare.py probe --label hotspot --out hotspot.json --samples 10
python3 linkcompare.py compare wifi.json hotspot.json
```

On Windows use `py -3` if `python3` is unavailable.

Customize target websites when both reports should measure the same set of services:

```sh
python3 linkcompare.py probe --label network-a --target example.com --target www.iana.org --samples 10 --out a.json
python3 linkcompare.py show a.json
```

Each report includes individual observations, settings, and a per-target summary:

- HTTP reachability: percentage of requests returning an HTTP response, even an error.
- HTTP 2xx/3xx rate: successes or redirects; not proof that the full site or its app works.
- DNS timing: system name lookup time, which may be cached.
- Connect timing: connection establishment, including DNS and TLS where applicable; not raw ping.
- Response median and p95: time to response headers over the established connection; not download throughput.
- Counts by HTTP status and stage of failure (DNS, connection, or HTTP).

A percentage change in the comparison is shown in percentage points (pp).

## Privacy and limitations

Reports stay on your machine, and the tool has no telemetry. It does not record resolved IP addresses, cookies, credentials, or response bodies. Reports do retain the label, target URLs and timestamp; avoid sensitive labels or paths and review a report before sharing. Only probe services you are allowed to access. The default destinations are public example/reference sites; requests are sent directly, without using HTTP proxy environment settings. A system-level VPN still affects the OS network route.

HEAD is deliberately lightweight and unsupported by some sites. An HTTP result is not proof of full service functionality. A 403 or 405 can mean the server rejected the probe even when the network is working. The CLI does not follow redirects or measure bandwidth, packet loss, ICMP, censorship or IP geolocation. The desktop dashboard has an optional download throughput test. DNS lookup duration is controlled by the OS, not the socket timeout. Connection timeout applies per connection attempt, not the entire probe. A small sample is only a rough comparison; repeat the experiment at different times under similar conditions.

## Development

```sh
python3 -m unittest discover -s tests -v
```

The Python tests use a local HTTP server or mocks and do not require any public network service. Optional JavaScript engine tests run with Node.js 18+: `node test_speed.mjs`.

For problems, open an issue with Python version, OS, expected result and a sanitized report (never include passwords, tokens or private URLs). Contributions improving reproducibility, portability, or documentation are welcome.

## License

MIT. See [LICENSE](LICENSE).
