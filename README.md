# LinkCompare

A small, dependency-free command-line tool for comparing how the same websites respond across two network connections (home Wi-Fi, a mobile hotspot, or a VPN).

[Русская документация](README.ru.md)

## Why it exists

A bandwidth test alone doesn't tell you whether the websites you actually need are reachable. LinkCompare repeats light HTTP HEAD requests to the same targets, records results locally, and lets you compare reports after changing connections. Its intended audience is people diagnosing inconsistent connectivity on their own devices and networks. This is an early release; real-world feedback is welcome. There are no claimed download or adoption numbers.

## Quick start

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

HEAD is deliberately lightweight and unsupported by some sites. An HTTP result is not proof of full service functionality. A 403 or 405 can mean the server rejected the probe even when the network is working. There is no redirect following, bandwidth measurement, packet-loss or ICMP measurement, censorship detection or IP geolocation. DNS lookup duration is controlled by the OS, not the socket timeout. Connection timeout applies per connection attempt, not the entire probe. A small sample is only a rough comparison; repeat the experiment at different times under similar conditions.

## Development

```sh
python3 -m unittest discover -s tests -v
```

The tests use a local HTTP server or mocks and do not require any public network service.

For problems, open an issue with Python version, OS, expected result and a sanitized report (never include passwords, tokens or private URLs). Contributions improving reproducibility, portability, or documentation are welcome.

## License

MIT. See [LICENSE](LICENSE).
