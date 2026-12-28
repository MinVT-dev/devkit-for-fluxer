# Webhook limits, errors and integrations

Checked against the [Fluxer webhook docs](https://docs.fluxer.com/http-api/webhooks/) in December 2026.

## Addresses

Base: `ENDPOINTS.API_PUBLIC/webhooks/ID/TOKEN`, which is what "Copy webhook URL" gives. The same path below `/v1` works too.

| Request | Does | Limit |
| --- | --- | --- |
| `POST …` | Posts a message | 60 a minute |
| `GET …` | Returns the webhook | 100 per 10 seconds |
| `PATCH …` | Changes its name or avatar | 20 per 10 seconds |
| `DELETE …` | Deletes the webhook for good | 20 per 10 seconds |
| `GET …/messages/MESSAGE_ID` | Reads its own message | 60 a minute |
| `PATCH …/messages/MESSAGE_ID` | Edits its own message | 30 a minute |
| `DELETE …/messages/MESSAGE_ID` | Deletes its own message | 30 a minute |
| `POST …/github`, `/slack`, `/instatus`, `/libredesk` | Takes that service's format | see docs |

Send no `Authorization` header. For a message in a thread, add `?thread_id=`.

## Size limits

These are defaults. An instance can change message, embed and attachment limits, see `limits` in `/.well-known/fluxer`.

| Part | Limit |
| --- | --- |
| `content` | 4,000 characters |
| `username` | 1 to 80 |
| `embeds` | 10 |
| Embed `title` | 256 |
| Embed `description` | 1 to 4,096 |
| Embed `fields` | 25, with `name` 1 to 256 and `value` up to 1,024 |
| Embed `footer.text` | 1 to 2,048 |
| Embed `author.name` | 1 to 256 |
| Any URL | 2,048 |
| `sticker_ids` | 3 |
| `thread_name` | 1 to 100 |
| Webhooks | 15 in a channel, 1,000 in a community |

An embed image can point at a file in the same request with `attachment://name.png`, for png, jpg, jpeg, webp and gif.

## Errors

| Code | Cause | Fix |
| --- | --- | --- |
| `CANNOT_SEND_EMPTY_MESSAGE` | No content, embed, file or sticker | Often JSON sent without `Content-Type: application/json` |
| `INVALID_FORM_BODY` | A field breaks a rule | Read `path` in `errors` |
| `INVALID_API_ORIGIN` | Called from the instance's own web app address | Call it from a server |
| `UNKNOWN_WEBHOOK` | Deleted, or ID and token don't match | Make a new one. Webhooks of a followed channel have no usable token either |
| `UNKNOWN_CHANNEL` | `thread_id` isn't a thread in this channel | Check the ID |
| `WEBHOOK_FORUM_TARGET_REQUIRED` | A forum webhook without a target | Send `thread_name` or `thread_id` |
| `WEBHOOK_FORUM_TARGET_CONFLICT` | Both were sent | Send one |
| `FORUM_TAG_REQUIRED` | The forum wants a tag | Send `applied_tags` |
| `CONTENT_BLOCKED` | Matches the instance's blocklist | Change the text or ask an admin |
| `RATE_LIMITED` | Too many requests | Wait `retry_after` seconds |

## GitHub

In the repository: Settings, Webhooks, Add webhook. Payload URL is the Fluxer URL with `/github`, content type `application/json`. Leave the secret empty, Fluxer doesn't check it, and the URL itself is the secret.

Fluxer posts these events and quietly accepts all others:

- pushes, new and deleted branches and tags
- issues and pull requests that are opened, closed or reopened
- comments on issues, pull requests, commits and discussions
- submitted reviews and review comments
- finished check runs and check suites
- published releases, new discussions, forks and stars
- new collaborators, and a repository being created or made public

GitHub shows each delivery and Fluxer's answer under "Recent Deliveries". A 204 with no message means the event isn't in the list.

## GitHub Actions

Save the URL as the repository secret `FLUXER_WEBHOOK_URL`. Build the JSON with `jq`, so quotes in a commit message can't break it, and pass event text through `env`, so it can't run as shell code.

```yaml
- name: Tell Fluxer
  if: always()
  env:
    FLUXER_WEBHOOK_URL: ${{ secrets.FLUXER_WEBHOOK_URL }}
    RESULT: ${{ job.status }}
    TITLE: ${{ github.event.head_commit.message }}
    RUN: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
  run: |
    jq -n --arg result "$RESULT" --arg title "$TITLE" --arg run "$RUN" '{
      embeds: [{title: ("Build: " + $result), url: $run, description: $title[0:200],
        color: (if $result == "success" then 1736523 else 11740702 end)}],
      allowed_mentions: {parse: []}
    }' | curl --fail-with-body --silent --show-error -H 'Content-Type: application/json' -d @- "$FLUXER_WEBHOOK_URL"
```

## Slack format

`/slack` reads `text`, `username`, `icon_url` and `attachments` (`title`, `title_link`, `text`, `pretext`, `color`, `fields`, `footer`, `ts`, author and image fields). It ignores Block Kit `blocks`, so a tool that sends only blocks fails with an empty message.
