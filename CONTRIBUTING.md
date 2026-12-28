# Contributing

Corrections are welcome, most of all when Fluxer has changed and a skill is out of date. Say where you checked a fact: a docs page, a source file or a real response.

## Set up

You need Python 3.10 or newer. There is nothing to install.

```bash
python3 -m unittest discover tests
```

To try the plugin from your checkout, run `claude --plugin-dir .` in this folder.

## Updating the endpoint index

Don't edit `skills/fluxer-api/data` or `references/endpoints` by hand. With a checkout of [fluxerapp/fluxer](https://github.com/fluxerapp/fluxer):

```bash
python3 scripts/build_index.py --fluxer ../fluxer
```

The "Update index" workflow does the same every month and opens a pull request.

## Rules for changes

- Scripts use only the standard library, and each skill folder works on its own, because people install single skills.
- Every behaviour of a script has a test.
- `SKILL.md` stays short. Details go in `references`.
- Write plainly. Leave out facts you couldn't check.
- Date anything that can change, such as library versions.
- A policy template may promise only what a small operator can really do. A new promise also goes in `PROMISES` in `build_pages.py`.
