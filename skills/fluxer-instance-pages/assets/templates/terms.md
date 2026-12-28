title: Terms of service
summary: The agreement between you and the people who run {{instance.name}}.

These terms are between you and {{operator.name}} ("we"), who {{#if operator.kind = person}}runs{{else}}run{{/if}} {{instance.name}} at [{{instance.url}}]({{instance.url}}). By making an account you agree to them.

{{instance.name}} runs on [Fluxer](https://fluxer.com), which is free and open source software. Fluxer Platform AB makes Fluxer. It does not run this instance, isn't a party to these terms and can't help with your account here.

## Who can use {{instance.name}}

You need to be at least {{rules.minimum_age}} years old. If the law where you live sets a higher age for agreeing to terms or for using a service like this without a parent, that age applies.

{{#if instance.signup = invite}}Accounts are by invitation. {{/if}}{{#if instance.signup = approval}}We approve each new account before it can be used. {{/if}}Give accurate details, keep your password to yourself and tell us at [{{contact.support}}](mailto:{{contact.support}}) if you think someone else is using your account.

## What you may not do

Follow our [community guidelines](../guidelines/). You also may not:

- break the law, or help someone else break it, through {{instance.name}}
- try to get into accounts, data or systems that aren't yours
- overload the service, get around its limits or disrupt it for others
- collect other people's data without their permission

Bots and other automation are allowed when they follow the same rules. You are responsible for what your bots do and for the data they collect.

## Your content

You keep all rights to what you post. You give us permission to store it, copy it, convert it and show it to the people you share it with, only as far as that is needed to run {{instance.name}}. This permission ends when the content is deleted, apart from copies in backups and reports, which our [privacy policy](../privacy/) covers.

Only post what you have the right to share. Someone who thinks content here breaks their rights or the law can write to [{{contact.abuse}}](mailto:{{contact.abuse}}).

## Moderation

We can remove content, limit features, suspend an account or close it when these terms or the guidelines are broken, or when the law requires it. A person makes these decisions. Community owners and their moderators also make decisions inside their own communities.

When we act on your account or content, we tell you what we did and why, unless the law stops us or telling you would help spam or put someone at risk. If you think we got it wrong, reply or write to [{{contact.support}}](mailto:{{contact.support}}) within six months and we will look again.

{{#if features.payments}}## Payments

Prices, what you get and how renewal works are shown before you pay. Stripe handles the payment. You can cancel a subscription at any time and keep what you paid for until the period ends.

{{#if law.region = eu}}If you are a consumer in the EU, you normally have 14 days to withdraw from a purchase, and the checkout tells you if that right ends earlier because you asked us to start right away.

{{/if}}{{#if law.region = uk}}If you are a consumer in the UK, you normally have 14 days to cancel a purchase, and the checkout tells you if that right ends earlier because you asked us to start right away.

{{/if}}{{/if}}## Availability

{{#if features.payments}}We work to keep {{instance.name}} running, but we don't promise that it is always available or free of errors.{{else}}{{instance.name}} is free to use. We run it with care, but we don't promise that it is always available, free of errors or that it will exist forever.{{/if}} Keep your own copy of anything you can't afford to lose. You can export your data under "Privacy" in "User settings".

Don't rely on {{instance.name}} for emergencies.

If we plan to close the instance, we will tell you at least 30 days ahead where we can, so you can export your data.

## Ending your account

You can delete your account at any time under "Account" in "User settings". You can undo this for {{retention.deletion_grace_days}} days by signing in again.

## Responsibility

Nothing in these terms limits rights you have as a consumer, or our liability where the law doesn't allow that, such as for intent, gross negligence, death or injury.

Beyond that, and as far as the law allows, we are not liable for indirect loss, for what other people post, or for loss caused by events outside our control.

## Changes

When we change these terms, we update this page and its date. If a change matters to you, we announce it on {{instance.name}} at least 30 days before it applies, unless the law or an urgent security problem requires it sooner. You can delete your account if you don't agree.

## Law and disputes

{{law.governing}} law applies to these terms. If you are a consumer, you also keep the protection of the mandatory law of the country you live in, and you can go to the courts there.

Please write to us first at [{{contact.support}}](mailto:{{contact.support}}). Most problems are quicker to solve that way.

If one part of these terms turns out not to be valid, the rest still applies.

## Contact

{{operator.name}}{{#if operator.address}}, {{operator.address}}{{/if}}, {{operator.country}}. Email [{{contact.support}}](mailto:{{contact.support}}).
