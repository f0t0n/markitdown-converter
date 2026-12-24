# Security

## Reporting a vulnerability

Report it privately through GitHub: open this repository's **Security and quality** tab and choose **Report a vulnerability**, or go straight to [the form](https://github.com/f0t0n/markitdown-converter/security/advisories/new). Please don't open a public issue or pull request for it.

Say which version you use (`cat ~/.local/share/convert-to-markdown/INSTALLED`), what happens, and how to reproduce it.

## What is in scope

- the `convert-to-markdown` command;
- `install.sh`, which the README's install command runs straight from `main`;
- the installer and the uninstaller in each release;
- the isolation of the container a document is converted in: no network (`--network none`) and no folder of yours mounted. The document goes in on stdin, and only stdout and stderr come back.

A flaw in how [markitdown](https://github.com/microsoft/markitdown) itself reads a document belongs to that project, unless it gets past that isolation.

## Supported version

The newest [release](https://github.com/f0t0n/markitdown-converter/releases/latest). A fix ships as a new release; to get it, [update](README.md#update). A fix to `install.sh` is live as soon as it is on `main`.
