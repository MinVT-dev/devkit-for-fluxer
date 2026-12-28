# Which laws may apply

A starting point for finding the right questions, from December 2026. It isn't legal advice, laws change, and details differ by country. Tell the user which points you're unsure about, and check the official source before you rely on one.

## Does it apply to a small instance?

- **Friends or family only, by invitation, nothing public:** the GDPR leaves out purely personal activity, and that can cover a small private instance. The line isn't sharp. An open sign-up page is clearly past it.
- **Open to the public or run by an organisation:** assume that it applies, even without income.
- The law of the operator's country counts, and often also that of the people who use it.

## EU: GDPR

[Official text](https://eur-lex.europa.eu/eli/reg/2016/679/oj). Set `law.region` to `eu`.

| Asks for | Where it is |
| --- | --- |
| Who you are, what you store, why, on what ground, for how long and who gets it (Articles 13 and 14) | Privacy page |
| Access, correction, deletion and objection, answered within a month (Articles 12 to 22) | Privacy page, and work for the operator |
| A contract with each company that handles data for you (Article 28) | Operator: hosting and email companies offer one, often called a DPA |
| A list of what you process (Article 30) | Operator: `site.json` and the privacy page are most of it |
| Telling the authority about a risky breach within 72 hours (Article 33) | Operator |
| A parent's consent below the digital age of consent, 13 to 16 by country (Article 8) | Easiest: `minimum_age` of 16 |

Find the [data protection authority](https://www.edpb.europa.eu/about-edpb/about-edpb/members_en) for `law.authority_name`.

## EU: Digital Services Act

[Official text](https://eur-lex.europa.eu/eli/reg/2022/2065/oj). It covers hosting services, including small ones, with fewer duties for micro and small companies. Whether an unpaid hobby instance counts as a "service" is unclear.

The pages already include points of contact (Articles 11 and 12), moderation rules in the terms (Article 14), a way to report illegal content (Article 16), and reasons with a chance to object (Article 17). Article 18 asks hosts to tell the police about suspected crimes that threaten someone's life or safety.

## EU countries

Some want more, such as an imprint ("Impressum") with a full postal address in Germany and Austria. The contact page has the parts. Check whether yours needs a phone number or a page with that name.

## United Kingdom

UK GDPR is close to the EU's: set `law.region` to `uk`, with the ICO as authority. The Online Safety Act covers services where people see each other's posts and that have links with the UK, whatever their size. It asks for a written risk assessment on illegal content, one on access by children, and working reports and complaints. See [Ofcom](https://www.ofcom.org.uk/online-safety).

## United States

- **COPPA:** under-13s need a parent's verified consent. Keep `minimum_age` at 13 or higher.
- **Child sexual abuse material:** providers must report what they become aware of to [NCMEC](https://report.cybertip.org/) and keep it safe for that report. Don't copy it around.
- **DMCA:** protection against copyright claims for users' posts needs a registered agent in the [Copyright Office directory](https://www.copyright.gov/dmca-directory/).
- **State privacy laws** mostly start at sizes a community instance doesn't reach.

## Everywhere

- **AGPL:** if you changed Fluxer's code, offer your users the changed source. Set `software.modified` and `source_url`.
- **Trademark:** use your own instance name. You can say it "runs Fluxer". See the [policy](https://fluxer.com/trademark).
- **Payments:** selling premium brings consumer, tax and refund rules. That is the point to pay for advice.
