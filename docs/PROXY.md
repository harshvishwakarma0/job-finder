# Proxy

Optional. The pipeline runs fine without a proxy; fixture mode never touches
the network.

## How it works

`app/core/proxy.py` builds a Playwright proxy configuration only when BOTH
conditions hold:

1. the source entry in `config/sources.yaml` has `proxy.enabled: true`, and
2. `APIFY_PROXY_URL` is set in the environment (or `.env`).

Otherwise no proxy is used. Credentials are read from environment variables
only, never from config files, and are masked in logs (see `RedactedDict`).

## Env vars

```bash
APIFY_PROXY_URL=http://proxy.example.com:8000
APIFY_PROXY_USERNAME=user
APIFY_PROXY_PASSWORD=secret
APIFY_PROXY_COUNTRY=SG   # optional; appended as -country-SG
```

## Per-source enablement

In `config/sources.yaml`:

```yaml
sources:
  linkedin:
    config:
      proxy:
        enabled: true
```

Only LinkedIn currently ships with `proxy.enabled: true` in the default
config; the other adapters expose the same setting and can be enabled the
same way.

## Honest expectations

- A proxy changes egress IPs; it does not guarantee access to sites that
  require authentication (LinkedIn authwall) or that run anti-bot
  challenges (We Work Remotely). Those sources remain BLOCKED until access
  can be verified independently.
- This project does not use stealth, fingerprint spoofing, CAPTCHA solving or
  other anti-bot bypass techniques, with or without a proxy.