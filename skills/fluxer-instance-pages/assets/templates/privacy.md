title: Privacy policy
summary: What {{instance.name}} stores about you, why, for how long and who else can see it.

{{operator.name}}{{#if operator.address}}, {{operator.address}}{{/if}}, {{operator.country}}, {{#if operator.kind = person}}runs{{else}}run{{/if}} {{instance.name}} and {{#if operator.kind = person}}is{{else}}are{{/if}} responsible for your data here{{#if law.region = eu}} (the controller under the GDPR){{/if}}{{#if law.region = uk}} (the controller under the UK GDPR){{/if}}. For anything about your data, write to [{{contact.privacy}}](mailto:{{contact.privacy}}).

{{instance.name}} runs on [Fluxer](https://fluxer.com). The company behind Fluxer does not run this instance and does not get its messages, files or accounts.

## The short version

- We use your data to run the chat, keep it safe and follow the law. We don't sell it, show ads or build advertising profiles.
- **Messages and calls are not end-to-end encrypted.** They are encrypted on the way to our server, but the people who run the server can technically read what is stored on it. We only look when we need to, such as for a report, a security problem or a legal duty.
- You can export your data and delete your account yourself in "User settings".

## What we store

| Data | Why |
| --- | --- |
| Username, display name, email address{{#if features.date_of_birth}}, date of birth{{/if}} and a hash of your password | To give you an account{{#if features.date_of_birth}} and apply age rules{{/if}} |
| Your profile, settings, friends and communities | To make the chat work the way you set it up |
| Messages, files, reactions, poll votes and other things you post | To deliver them to the people you share them with |
| IP address, device and app details, and sign-in times | To keep accounts safe, show you your sessions and stop abuse |
| Reports, and copies of what was reported | To handle reports and appeals |
| Moderation and admin actions, with who did them and why | To be able to check and explain decisions |
| Server logs | To find faults and attacks |

{{#if features.voice}}Calls pass through our voice server and are not recorded by it. Other people in a call, and bots, can record what they hear and see. In a peer-to-peer call, which you agree to first, the other people in the call can see your IP address.

{{/if}}{{#if features.geoip}}We look up the approximate place of an IP address in a database on our own server, for sign-in alerts and to spot abuse.

{{/if}}We get data about you from others when they mention, message or report you.

{{#if law.region = eu}}## Our legal grounds

- **Contract**, GDPR Article 6(1)(b): running your account and delivering what you post.
- **Legitimate interests**, Article 6(1)(f): security, preventing abuse, handling reports and keeping the service working. You can object to this.
- **Legal duty**, Article 6(1)(c): answering valid orders and keeping records the law requires.
- **Consent**, Article 6(1)(a): things you turn on yourself, such as notifications. You can turn them off again at any time.

{{/if}}{{#if law.region = uk}}## Our legal grounds

- **Contract**, UK GDPR Article 6(1)(b): running your account and delivering what you post.
- **Legitimate interests**, Article 6(1)(f): security, preventing abuse, handling reports and keeping the service working. You can object to this.
- **Legal duty**, Article 6(1)(c): answering valid orders and keeping records the law requires.
- **Consent**, Article 6(1)(a): things you turn on yourself, such as notifications. You can turn them off again at any time.

{{/if}}## Who else gets data

The people and communities you share with see what you post there. Bots see what the community's admins let them see, and the bot's developer can copy it.

These companies and services are involved in running {{instance.name}}:

| Who | What they handle |
| --- | --- |
| {{hosting.provider}}, {{hosting.country}} | Hosts our server, so everything we store is on its machines |
{{#if hosting.uploads_provider}}| {{hosting.uploads_provider}}, {{hosting.uploads_country}} | Stores uploaded files |
{{/if}}{{#if hosting.backup_provider}}| {{hosting.backup_provider}}, {{hosting.backup_country}} | Stores our backups |
{{/if}}{{#if features.email_provider}}| {{features.email_provider}} | Sends our emails, so it sees your email address and the email |
{{/if}}{{#if features.sso_provider}}| {{features.sso_provider}} | Signs you in, and knows when you sign in here |
{{/if}}{{#if features.push_relay}}| Fluxer Platform AB, Sweden | Passes notifications for the official mobile apps on to Apple or Google. They are encrypted for your device. The relay sees that a notification was sent, when, its type, for which device and from which instance. See its [notice](https://fluxer.com/push-relay) |
| Apple and Google | Deliver those notifications without being able to read them, and see when and to which device |
{{/if}}{{#if features.own_push}}| Apple and Google | Deliver notifications for our mobile apps, and see when and to which device |
{{/if}}{{#if features.gif_search}}| Klipy | Answers GIF searches. Our server asks for you, so Klipy gets the search words and not your IP address |
{{/if}}{{#if features.youtube_previews}}| Google (YouTube) | Gives our server the details for YouTube link previews |
{{/if}}{{#if features.bluesky}}| Bluesky | Confirms your Bluesky account if you link it to your profile |
{{/if}}{{#if features.payments}}| Stripe | Handles payments. We never get your full card number |
{{/if}}{{#if features.breached_password_check}}| Have I Been Pwned | Checks new passwords against known leaks. It gets the first five characters of a hash, never your password |
{{/if}}{{#if features.file_hash_check}}| MalwareBazaar | Gives us a list of known harmful files. We compare uploads on our own server and send it nothing about you |
{{/if}}

{{#if features.link_previews}}When someone posts a link, our server may fetch the page to make a preview. The site sees our server, not you. Playing an embedded video, or opening a link, connects your device to that site.

{{/if}}The official Fluxer apps contact Fluxer Platform AB for a few things whichever instance you use. The desktop app downloads updates from it, and the mobile apps send it crash reports if you turn that on. The [Fluxer privacy policy](https://fluxer.com/privacy) covers those.

We give data to authorities only when the law requires it, or in an emergency to prevent serious harm. We tell you first unless we're not allowed to.

{{#if law.region = eu}}When a provider above handles data outside the EEA, we rely on an EU adequacy decision or the EU standard contractual clauses. Ask us which one applies.

{{/if}}{{#if law.region = uk}}When a provider above handles data outside the UK, we rely on UK adequacy regulations or an approved transfer agreement. Ask us which one applies.

{{/if}}## How long we keep it

| Data | How long |
| --- | --- |
| Your account and what you post | Until you delete it, or delete your account |
| A deleted account | {{retention.deletion_grace_days}} days in which you can undo it, then we delete it |
| The IP address you last used | {{#if retention.last_ip_days}}{{retention.last_ip_days}} days after you were last active{{else}}Until your account is deleted{{/if}} |
| IP address and country of a signed-in session | {{#if retention.session_ip_days}}{{retention.session_ip_days}} days after the session was last used{{else}}As long as the session exists. Signing out ends it{{/if}} |
| Community bans | A keyed hash of your email address until the ban ends, and of your last IP address for up to 90 days |
| Resolved reports and their evidence | {{retention.report_days}} days, and at least 365 days for child safety reports or when a report led to action |
| Data exports you ask for | 7 days |
| Server logs | {{retention.server_log_days}} days |
| Backups | {{#if hosting.backup_days}}Deleted data stays in backups for up to {{hosting.backup_days}} days{{else}}We keep no backups{{/if}} |
| Moderation and admin records | As long as we need them for appeals, disputes and the law |

We keep something longer only when a legal duty, an open dispute or a security investigation requires it.

## Security

Connections to {{instance.name}} are encrypted. Passwords are stored only as hashes. {{#if hosting.disk_encrypted}}The disks of our server are encrypted. {{/if}}{{#if hosting.backups_encrypted}}Our backups are encrypted. {{/if}}Admin actions are logged. If a data breach puts you at risk, we tell you and the authorities as the law requires.

Found a security problem? See [how to report it](../security/).

## Your rights

You can do most things yourself in "User settings": see and change your details, export your data and delete messages or your account.

{{#if law.region = other}}Depending on where you live, you may{{else}}You can also{{/if}} ask us to give you a copy of your data, correct it, delete it, limit how we use it, or stop using it for something you object to. Write to [{{contact.privacy}}](mailto:{{contact.privacy}}) from your account's email address if you can. We answer within a month.

{{#if law.authority_name}}If you're not happy with our answer, you can complain to {{#if law.authority_url}}[{{law.authority_name}}]({{law.authority_url}}){{else}}{{law.authority_name}}{{/if}}{{#if law.region = eu}} or to the data protection authority where you live or work{{/if}}.

{{/if}}We don't make decisions about you with only a computer that have legal or similarly serious effects.

## Children

You need to be at least {{rules.minimum_age}} to use {{instance.name}}. If you think a younger child has an account, tell us at [{{contact.privacy}}](mailto:{{contact.privacy}}) and we will look into it.

## Cookies

The chat app sets no cookies. It uses your browser's local storage to keep you signed in and remember your settings, which the app needs to work. This page sets no cookies and loads nothing from other sites.

## Changes

When we change this policy, we update this page and its date. We announce changes that matter on {{instance.name}} before they apply.
