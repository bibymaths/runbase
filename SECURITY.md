# Security policy

## Supported versions

Security fixes go to the `main` branch. Projects made from this template
should take them from there.

## Reporting a vulnerability

Please **do not** open a public issue. Report it privately through GitHub:
the repository's **Security** tab → **Report a vulnerability** (GitHub's
private vulnerability reporting). Include what you found, how to reproduce
it, and what it affects.

You can expect an acknowledgement within a week. We agree on a fix and a
disclosure date with you, and credit you in the advisory unless you prefer
otherwise.

## Scope

The API (authentication, roles, job submission, the runners and schedulers,
storage and artifact downloads), the worker, the web app and the template's
scripts. Runbase runs the commands of the tools its admins register: a tool
that does harm when run as designed is the registering admin's
responsibility, not a vulnerability. Deployments made from the template are
run by their own operators: report issues in a deployment to its operator.
