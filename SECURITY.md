# Security

Report a problem in this project through "Report a vulnerability" on the repository's Security tab, not in a public issue. For problems in Fluxer itself, follow the [Fluxer security policy](https://fluxer.com/security).

## What the scripts do

| Script | Network | Writes |
| --- | --- | --- |
| `fluxer_api.py` | None, except `discover` and `--live`, which read public documents from the instance you name | Nothing |
| `fluxer_webhook.py` | Only the address in `FLUXER_WEBHOOK_URL`, which it never prints | Nothing |
| `build_pages.py` | None, except `--from` and `--live`, as above | The folder you name |
| `status_page.py` | The addresses in your `config.json`, or the page you ask it to verify | The folder you name |

They use only Python's standard library. The plugin has no hooks, no background processes and no MCP server, and collects nothing.
