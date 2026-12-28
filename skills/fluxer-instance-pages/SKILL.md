---
name: fluxer-instance-pages
description: Use when someone self-hosts Fluxer and needs public pages for their instance, such as terms of service, a privacy policy, community guidelines, contact, abuse and DSA reporting, an about page or security.txt, or wants to link them in the Fluxer admin panel or check that a policy matches how the instance is set up.
license: MIT
---

# Pages for a self-hosted Fluxer instance

Fluxer's own terms and privacy policy cover only fluxer.com. Whoever runs an instance is responsible for its data and must tell people how it's handled, so they need their own pages.

The builder turns facts about the instance into six pages: about, terms, privacy, guidelines, contact and security, plus `security.txt`. A policy that doesn't match reality is worse than a short one, so the facts come first.

**This isn't legal advice.** Say so once. Recommend a lawyer when the instance takes payments, is run by a company, is meant for children or is open to the public at a larger scale.

## Steps

Needs only Python 3.10 or newer. Paths are relative to this skill's folder.

1. **Start from the live instance.** This reads its public discovery document and fills in name, colour, sign-up mode, deletion period and which outside services are on:

   ```bash
   python3 scripts/build_pages.py init site.json --from chat.example.com
   ```

2. **Ask for what is still missing**, a few questions at a time: who runs it (person or organisation, name, address, country), contact addresses, hosting company and country, backups, email service, how long server logs are kept, minimum age and whether adult content is allowed. Never invent an answer. For anything technical the user doesn't know, look it up with them using [references/data-flows.md](references/data-flows.md).

3. **Check.** This lists missing facts, risks, differences from the instance, and the promises the pages make:

   ```bash
   python3 scripts/build_pages.py check site.json --live chat.example.com
   ```

   Read the promises to the user, such as answering data requests within a month. If they can't keep one, change the page, not just the answer.

4. **Build and read together.**

   ```bash
   python3 scripts/build_pages.py build site.json public
   ```

   Every page says "Draft" until `reviewed` is `true` in `site.json`. Only the user can decide that, after reading the pages. Don't set it for them.

5. **Publish and link**, with their go-ahead: [references/publishing.md](references/publishing.md). In the admin panel, the addresses go in "Instance Config", under "Legal Documents".

## Changing the text

Templates are Markdown in `assets/templates`. Copy the skill's folder into the project before editing, so an update doesn't undo it. `{{operator.name}}` inserts a value from `site.json` and `{{#if features.payments}}…{{else}}…{{/if}}` depends on one. Keep the plain wording: short sentences, "you" and "we", no legal filler.

For another language, translate the templates and set `language`. Have a native speaker check the result.

Which laws may apply, and what each asks for: [references/laws.md](references/laws.md).

## Don't

- Don't copy the text of fluxer.com's policies. They describe another company's service and are wrong for this instance.
- Don't name the instance "Fluxer" or suggest that Fluxer Platform AB runs it. "Runs Fluxer" is fine.
- Don't write claims nobody checked, such as "we are GDPR compliant" or "military-grade encryption".
- Don't say messages are end-to-end encrypted. They aren't.

## Later

Run `check --live` again after turning a feature on or off, switching hosting or email, and at least once a year. Update `effective_date` when the meaning changes, and tell people first. `security.txt` expires after 330 days, so rebuild before then.
