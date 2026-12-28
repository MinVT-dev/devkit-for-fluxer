title: Contact
summary: Who runs {{instance.name}} and which address to use.

{{instance.name}} is run by {{operator.name}}. We are not Fluxer Platform AB, and its support team can't help with accounts on this instance.

| For | Write to |
| --- | --- |
| Help with your account, or a decision you disagree with | [{{contact.support}}](mailto:{{contact.support}}) |
| Your data | [{{contact.privacy}}](mailto:{{contact.privacy}}) |
| Illegal or harmful content | [{{contact.abuse}}](mailto:{{contact.abuse}}) |
| Security problems | [{{contact.security}}](mailto:{{contact.security}}) |
| Authorities and legal requests | [{{contact.legal}}](mailto:{{contact.legal}}) |

## Reporting illegal content

To let us act quickly, include:

- why you think the content is illegal
- where it is, such as a link to the message
- your name and email address, unless it is about sexual abuse of children
- a line saying you believe in good faith that your report is correct

We confirm that we got it, a person looks at it, and we tell you what we decided.

{{#if law.region = eu}}[{{contact.legal}}](mailto:{{contact.legal}}) is our point of contact for authorities, and [{{contact.support}}](mailto:{{contact.support}}) for users, under Articles 11 and 12 of the EU Digital Services Act. You can write to us in {{contact.languages}}.

{{/if}}## Who we are

{{operator.name}}{{#if operator.address}}, {{operator.address}}{{/if}}, {{operator.country}}{{#if operator.registration_number}}. Registration number {{operator.registration_number}}{{/if}}{{#if operator.vat_id}}. VAT ID {{operator.vat_id}}{{/if}}.
