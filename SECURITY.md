# Security policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | Yes       |

## Reporting a vulnerability

If you discover a security issue, please **do not** open a public GitHub issue.

Instead, email the maintainers with:

- A description of the vulnerability
- Steps to reproduce
- Potential impact

We will acknowledge receipt and work on a fix as soon as possible.

## Scope

This application runs locally, manages a PipeWire filter-chain subprocess, and
routes audio streams on your machine. It does not send audio over the network.

Report issues related to:

- Unsafe subprocess or file handling
- Path traversal in config generation
- Privilege escalation via install scripts

Out of scope: general audio quality tuning or third-party LADSPA plugin bugs in `swh-plugins`.
