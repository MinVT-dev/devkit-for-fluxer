title: About {{instance.name}}
summary: What {{instance.name}} is and who runs it.

{{instance.about}}

{{instance.name}} is run by {{operator.name}} on a server in {{hosting.country}}. {{#if instance.signup = invite}}You need an invitation to join.{{/if}}{{#if instance.signup = approval}}Anyone can ask for an account, and we approve each one.{{/if}}{{#if instance.signup = open}}Anyone can make an account.{{/if}}

[Open {{instance.name}}]({{instance.url}})

## Runs Fluxer

{{instance.name}} runs [Fluxer](https://fluxer.com), free and open source chat software under the AGPL licence. {{#if software.modified}}We changed it, and you can get [our source code]({{software.source_url}}).{{else}}You can read its [source code]({{software.source_url}}).{{/if}} We are not part of Fluxer Platform AB, and it doesn't run or endorse this instance.

You can use it in your browser or with the [Fluxer apps](https://fluxer.com/download). In an app, choose "Add another instance" on the sign-in screen and enter {{instance.url}}.

## Pages

- [Terms of service](../terms/)
- [Privacy policy](../privacy/)
- [Community guidelines](../guidelines/)
- [Contact](../contact/)
- [Reporting a security problem](../security/)
{{#if instance.status_url}}- [Status]({{instance.status_url}})
{{/if}}
