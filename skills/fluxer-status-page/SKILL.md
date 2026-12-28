---
name: fluxer-status-page
description: Use when a self-hosted Fluxer instance needs a status page, uptime checks, an incident or maintenance notice, or when Fluxer's apps don't show incidents from an existing status page (status_page_format is null, /api/summary.json, Instatus). Also for writing incident updates for a Fluxer instance.
license: MIT
---

# Status page for a Fluxer instance

Fluxer's web and desktop apps can show an instance's incidents and maintenance themselves. They read `/api/summary.json` on the status page every minute or so. Most status page tools use another format, and then the app only links to the page. The script here makes a page in the right format.

## Host it somewhere else

A status page on the same server goes down with the chat. Use another provider or a static host. GitHub Pages works, costs nothing and sends the header Fluxer needs. Options, with a ready workflow: [references/hosting.md](references/hosting.md).

## Set up

Needs only Python 3.10 or newer. Paths are relative to this skill's folder.

```bash
python3 scripts/status_page.py init status --name "Example Chat" --url https://status.example.com --instance https://chat.example.com
python3 scripts/status_page.py check status
```

1. `init` writes `status/config.json` with checks for the web app, the API and the Gateway. If the Gateway address in `/.well-known/fluxer` differs from the one in the file, change it.
2. Set the name, colour and services. A service without `check` is updated by hand.
3. `check` tests each service and builds the site in `status/public`. After two failures in a row it opens an incident, and it closes it when the check passes again.
4. Copy the script into the user's project, publish `status/public` and run `check` every 5 minutes.
5. Test the published page. This applies the same rules as Fluxer:

   ```bash
   python3 scripts/status_page.py verify https://status.example.com --origin https://chat.example.com
   ```

6. In the admin panel, open "Instance Config" and set "Status page URL" to the address **without a slash at the end**, and "Status page history URL" to the same address with `/history/`. Fluxer checks a new address right away.

## When something breaks

```bash
python3 scripts/status_page.py incident open status --title "Uploads fail" --impact minor --component api --message "Files over 10 MB don't arrive. We're looking into it."
python3 scripts/status_page.py incident update status ID --state identified --message "The storage server is full. We're adding space."
python3 scripts/status_page.py incident update status ID --state resolved --message "Uploads work again."
python3 scripts/status_page.py maintenance status --title "Upgrade" --start 2027-01-05T20:00Z --end 2027-01-05T21:00Z --message "The chat is away for a few minutes."
python3 scripts/status_page.py build status
```

`open` and `maintenance` print the ID. Publishing tells everyone who uses the chat, so show the text to the user first.

| Impact | Use when |
| --- | --- |
| `minor` | Something is slow or fails for some people |
| `major` | An important part doesn't work |
| `critical` | Nobody can use the chat |

**Writing updates:** say what people notice, then what you're doing, then when you'll write again. Name the cause only when you know it. Leave out blame, guesses and internal names. The title is what the app shows, so write "Messages arrive late", not "NATS consumer lag".

## The app shows nothing

| Check | Fix |
| --- | --- |
| `verify` reports CORS | Send `Access-Control-Allow-Origin: *` on `/api/summary.json` |
| `verify` passes | Look at `status_page_format` in the instance's `/.well-known/fluxer`. `fluxer` is right. `null` means Fluxer couldn't read it at the last try, and it looks again after up to 24 hours. Saving a changed address makes it look right away |
| The incident is there, the app is silent | The event needs a `url`. Maintenance also needs `ends_at` |
| Another tool makes the page | Compare its output with [references/summary-format.md](references/summary-format.md) |
