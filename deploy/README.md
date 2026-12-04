# Ubuntu VM reviewer demo (preparation)

This is a user-systemd unit for the synthetic demo. It does not configure HTTPS,
create a public endpoint, change the portfolio, or install itself. The unit
assumes a checkout at `~/Code/kenpath_assignment` and its `uv sync --locked` environment;
adjust both paths in a copy of the unit if the checkout is elsewhere. It uses
one application process on `127.0.0.1:18763`; check the port before installing.
Case data remains at `~/.local/share/namantaran-sahayak/cases.sqlite3` across
service restarts. Session tokens are in memory, so users must log in again after
a restart. Back up or delete demo data only deliberately.

## Configuration and installation

1. In the checkout run `uv sync --locked`. Prepare a separate private configuration
   file, not tracked by Git:

   ```sh
   mkdir -p ~/.config/namantaran-sahayak
   chmod 700 ~/.config/namantaran-sahayak
   umask 077
   nano ~/.config/namantaran-sahayak/demo.env
   ```

   Add these entries, replacing the placeholders locally. Do not copy real
   secrets into this repository or share them in logs. `APP_ALLOWED_ORIGIN` is
   the exact HTTPS origin of the final public link, without a trailing slash.

   ```dotenv
   APP_USERNAME=replace-with-reviewer-username
   APP_PASSWORD=replace-with-a-long-random-reviewer-password
   MUTATION_OPENAI_API_KEY=replace-with-your-openai-api-key
   MUTATION_OPENAI_MODEL=gpt-6-luna
   APP_ALLOWED_ORIGIN=https://replace-with-the-final-hostname
   ```

   The environment file is required. Keep its mode at `600`. The unit enables
   secure cookies, which require HTTPS for browser login. API usage may incur
   charges. Use synthetic cases only, and set a provider-side spending limit.
   Systemd environment variables are accessible to sufficiently privileged
   processes on the VM; file permissions are not a complete secrets vault.

   For optional Google sign-in, a Google Cloud project, OAuth consent-screen
   configuration, and Web OAuth client are required. Register the exact public
   callback `https://mutation.neeraj1909.dev/auth/google/callback` in the OAuth
   client. Add the following to the same private environment file, replacing
   placeholders locally:

   ```dotenv
   GOOGLE_CLIENT_ID=replace-with-google-client-id
   GOOGLE_CLIENT_SECRET=replace-with-google-client-secret
   GOOGLE_REDIRECT_URI=https://mutation.neeraj1909.dev/auth/google/callback
   ```

   Use the same HTTPS origin for `APP_ALLOWED_ORIGIN` and keep secure cookies
   enabled. Local development may instead register and use
   `http://127.0.0.1:8000/auth/google/callback`, with the corresponding local
   allowed origin and port. The Google button stays hidden when configuration
   is incomplete; the username/password option remains available. Google
   sign-in is intended to admit any successfully authenticated Google account
   to this shared demo. This does not establish government identity or roles.
   Case contents are shared, and AI requests may incur charges. Use fictional
   data only. Do not copy a client secret into the repository, logs or chat.

   **Status:** The public demo's Google Cloud client is configured for an
   external audience, and one Google account successfully signed in. A second
   independent account has not been tested. Consult [Google's OpenID Connect
   guidance](https://developers.google.com/identity/openid-connect/openid-connect)
   for current setup and consent requirements. Verify the actual configured
   consent screen and independent account access before promising reviewers
   that Google sign-in works; retain the password fallback throughout.

2. After HTTPS routing is established, install and start the unit:

   ```sh
   mkdir -p ~/.config/systemd/user
   cp deploy/namantaran-sahayak.service ~/.config/systemd/user/
   systemctl --user daemon-reload
   systemctl --user enable --now namantaran-sahayak.service
   systemctl --user status namantaran-sahayak.service
   ```

   The user manager must remain active after logout and start at boot; on this
   VM, `loginctl show-user "$USER" -p Linger` reported `Linger=yes` at the
   time this guide was prepared. Verify the current state when deploying.
   When changing the environment file, restart the service. Don't print its
   contents or publish the service logs without checking them for sensitive data.

## HTTPS routing

Prefer a stable HTTPS route controlled by the domain owner, with authentication
tested end to end. Preserve the existing `neeraj1909.dev` site and its routing.
The app renders prefix-aware asset and API paths using ASGI `root_path`; this has
only been tested locally. A path such as `/kenpath-assignment` still needs a
compatible, correctly configured proxy and external end-to-end testing. A static
portfolio link could redirect to a separate HTTPS host, changing the address
shown by the browser.

A Cloudflare Quick Tunnel pointing to `http://127.0.0.1:18763` is a temporary
fallback only. Its generated public hostname can change when restarted, and it
is unsuitable as a guaranteed stable reviewer link. Record the generated HTTPS
origin in the private `APP_ALLOWED_ORIGIN` setting and restart the app before
testing; don't expose the app until reviewer credentials, abuse limits, and
HTTPS are configured. Follow [Cloudflare's Quick Tunnel guide](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
and the service provider's current terms and limits. Check hostname and TLS,
login, all three stages, real AI assistance, decisions, history, and persistence
across restart through the actual public URL before calling the demo ready.

## Named Cloudflare tunnel

The optional `namantaran-tunnel.service` runs the host's `cloudflared` using a
private token file at `~/.config/namantaran-sahayak/tunnel.token`. It does not
contain the token in the unit or command arguments. Keep that file mode `600`
and its directory mode `700`, and never commit or share the token. Set up the
published route and confirm the Cloudflare zone is active before relying on a
public link. A leaked token must be rotated and existing replicas disconnected.

Install the service after obtaining the token privately:

```sh
cp deploy/namantaran-tunnel.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now namantaran-tunnel.service
systemctl --user status namantaran-tunnel.service
```

A tunnel does not add authentication. Test the app's login and rate limits
through the actual HTTPS route. User services depend on the VM and host staying
awake; sessions are lost after an application restart.
