# Security and data handling

Use a dedicated server and restrict tailnet membership. Review grants so only your devices can reach HTTPS port 443. Port 8443 is a separate viewer. Anyone who can reach it can see agenda items marked public and use a valid share link. Limit access to intended viewers. A phone link can include private tasks. Revoke links under the sharing controls when finished.

The installer uses [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve) and refuses detected Funnel configurations. Do not run Funnel, port forwarding or a separate public proxy for either backend. Public TLS certificates may disclose the node's DNS name in transparency logs. Use an appropriate machine name.

The owner dashboard requires HTTP Basic authentication over private HTTPS or an SSH tunnel. Browsers may retain a login and offline planner data. Use trusted devices, close the browser and clear the site's stored data before handing a device to someone else. A password reset does not erase local browser data. Root on the host can read stored credentials and files. Use disk encryption and encrypted backups if required.

The service uses a systemd dynamic user. Code lives outside the writable data directory. Root owns the credential file, and systemd passes a private credential copy to the service. There is no Docker socket grant. Administrative activity visible to an unprivileged process varies with host policy.

SAM accepts private updates from the paired account. The installer checks a random Start challenge and asks for explicit owner confirmation. Do not forward that link or share your bot token. A bot already attached to a webhook is rejected. Pairing requires a dedicated bot because long polling can consume pending updates. Review the [Telegram Bot API](https://core.telegram.org/bots/api#getupdates). If a token leaks, revoke it in BotFather and pair a new dedicated bot.

Normal local commands do not need Groq. When enabled, SAM may send eligible user text, recent conversation and planning context to Groq. Image analysis requires its own approval. Telegram receives files sent via its service. Direct browser transfers go to your server.

Never commit credentials, planner data, uploaded files, pairing links, logs or backups. Report bugs privately to the maintainer with sensitive values removed.
