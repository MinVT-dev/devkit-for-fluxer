title: Community guidelines
summary: What is and isn't okay on {{instance.name}}, and what we do about it.

These rules apply everywhere on {{instance.name}}: communities, direct messages, calls, profiles, names and emoji. Communities can add stricter rules of their own, but can't allow what is forbidden here.

## Treat people like people

- **No harassment.** Don't threaten, stalk, bully or gang up on anyone, and don't encourage others to.
- **No hate.** Don't attack or dehumanise people for things like ethnicity, nationality, religion, disability, sex, gender identity or sexual orientation.
- **Respect privacy.** Don't share someone's address, phone number, private messages or other personal details without their permission.
- **No intimate images without consent.** This includes edited and generated ones.

## Keep it safe

- **Protect children.** Any sexual content involving someone under 18, real, drawn or generated, is forbidden. So is grooming. We remove it, close the account and report it to the authorities.
- **No violence or terrorism.** Don't threaten, plan or celebrate violence, or support violent groups.
- **No encouraging self-harm.** Talking about your own struggles is fine. Pushing someone towards self-harm or an eating disorder isn't.
- **No illegal trade.** Don't sell or arrange weapons, drugs, stolen data or other illegal goods.

{{#if rules.adult_content = forbidden}}## Adult content

Sexual content and extreme gore are not allowed on {{instance.name}}.
{{/if}}{{#if rules.adult_content = marked}}## Adult content

Adult content between consenting adults is allowed only in channels marked 18+, and only for people who are 18 or older. Keep it out of names, avatars and unmarked channels.
{{/if}}

## Play fair

- **No spam.** This covers unwanted bulk messages, raids, invite spam and fake engagement.
- **No scams, malware or phishing.**
- **No impersonation.** Parody is fine when it's clear.
- **No getting around bans** with another account.
- **Respect other people's work.** Don't share what you don't have the rights to.

{{#each rules.extra}}- {{this}}
{{/each}}

## Reporting

Use "Report" on the message, profile or community. You can also write to [{{contact.abuse}}](mailto:{{contact.abuse}}), without an account too. Say what it is and where to find it.

If someone is in immediate danger, call your local emergency number first.

## What happens next

A person on our team looks at each report. Depending on how serious it is and whether it happened before, we may do nothing, remove content, warn someone, limit or suspend an account, or close it. For the worst cases we act right away.

We tell the person we act against what we did and why, and they can ask us to look again at [{{contact.support}}](mailto:{{contact.support}}). We don't tell them who reported it.
