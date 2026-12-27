# Security

## What MacLayer does not protect you from

**MacLayer is not a sandbox.** A Mac app that you run with it can read, change and delete your files and use the network, as any Windows program
can. Only run apps from makers you trust.

## Reporting a problem

Please report privately what could harm people, for example:

- `maclayer analyze` or `convert` runs code of the app they look at
- unpacking an archive or a disk image writes outside its folder
- a download is accepted although its checksum is wrong

Use [**Report a vulnerability**](https://github.com/AwaisSDev/MacLayer/security/advisories/new) in the repository's *Security* tab. If that is not
offered, open an issue that says only that you found a security problem, without details, and a maintainer will arrange a private way.

Please say which version you used and how to see the problem. Fixes go into the newest version.
