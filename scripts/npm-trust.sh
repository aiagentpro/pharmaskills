#!/bin/sh
# One-time npm setup for the pharmaskills launcher (D62), modelled on tokenhound:
#
#   sh scripts/npm-trust.sh
#
# 1. Sets npm trusted publishing for the package, so the `npm` job in release.yml publishes
#    with provenance and no token. The publisher must match that job exactly:
#    GitHub Actions, repository aiagentpro/pharmaskills, workflow release.yml,
#    environment npm-publish, publishing allowed.
# 2. Deprecates the 0.0.0-stage placeholder that claimed the name, so nobody installs it.
#
# npm asks for two-factor confirmation on each command, so they run attached to this terminal
# and npm opens the browser (or asks for a code). If the package already has this exact
# publisher, npm says so; that counts as done.
#
# Runs npm 12 on Node 22 through npx, whatever Node is installed. Logs in through the browser
# when you are not logged in; no token is created or stored.
#
# Exit codes: 0 done, 1 a step failed (see npm's message), 2 setup.
set -u

PACKAGE=pharmaskills
REPO=aiagentpro/pharmaskills
WORKFLOW=release.yml
ENVIRONMENT=npm-publish
PLACEHOLDER=0.0.0-stage

# npm's browser two-factor step prints a link and waits in the terminal for the approval.
# Without an interactive terminal (an agent's `!` shell, CI) it fails at once with EOTP.
if ! [ -t 0 ] || ! [ -t 1 ]; then
	echo "npm-trust: run this in an interactive terminal (Terminal, iTerm), not a piped or" >&2
	echo "npm-trust: agent shell: npm waits there for the browser two-factor approval." >&2
	exit 2
fi

command -v npx >/dev/null 2>&1 || {
	echo "npm-trust: npx not found; install Node.js (https://nodejs.org) first" >&2
	exit 2
}

# npm 12 (trusted publishing commands) on Node 22, without changing the installed Node.
npm12() { npx -y -p node@22 -p npm@12.2.2 npm "$@"; }

echo "npm-trust: preparing npm 12 (the first run downloads it; this can take a minute)..."
if ! user=$(npm12 whoami 2>/dev/null); then
	echo "npm-trust: not logged in to npm; opening the browser to log in..."
	npm12 login --auth-type=web || {
		echo "npm-trust: npm login failed" >&2
		exit 2
	}
	user=$(npm12 whoami 2>/dev/null) || {
		echo "npm-trust: still not logged in" >&2
		exit 2
	}
fi
echo "npm-trust: logged in as $user"
echo "npm-trust: npm will ask you to confirm in the browser (or for a code)."
echo

failed=0

echo "== trusted publisher for $PACKAGE"
if npm12 trust github "$PACKAGE" --repo "$REPO" --file "$WORKFLOW" --env "$ENVIRONMENT" \
	--allow-publish --auth-type=web --yes; then
	echo "   OK: $PACKAGE trusts $REPO $WORKFLOW ($ENVIRONMENT)"
else
	echo "   FAILED: see npm's message above. If it says a trusted publisher already exists,"
	echo "   open https://www.npmjs.com/package/$PACKAGE/access and check it matches:"
	echo "   $REPO, $WORKFLOW, environment $ENVIRONMENT, publishing allowed."
	failed=1
fi
echo
sleep 3

echo "== deprecate the $PACKAGE@$PLACEHOLDER placeholder"
if ! npm12 view "$PACKAGE@$PLACEHOLDER" version >/dev/null 2>&1; then
	echo "   OK: no $PLACEHOLDER version; nothing to deprecate"
elif [ -n "$(npm12 view "$PACKAGE@$PLACEHOLDER" deprecated 2>/dev/null)" ]; then
	echo "   OK: already deprecated"
elif npm12 deprecate "$PACKAGE@$PLACEHOLDER" "placeholder; install $PACKAGE@latest" \
	--auth-type=web; then
	echo "   OK: deprecated"
else
	echo "   FAILED: see npm's message above"
	failed=1
fi
echo

if [ "$failed" -ne 0 ]; then
	echo "npm-trust: a step needs a look; fix it and re-run: sh scripts/npm-trust.sh"
	exit 1
fi
echo "npm-trust: all set. In the package settings on npmjs.com you can now set publishing"
echo "access to require two-factor authentication and disallow tokens."
