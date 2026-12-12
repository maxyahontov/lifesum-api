# Getting a token

You need a JWT for your own account. Three ways, simplest first.

## 1. Email + password

Works only if your Lifesum account has a password (not Sign in with Apple / Google).

```sh
python3 lifesum_api.py login you@example.com      # asks for the password, prints the token
export LIFESUM_TOKEN=...
```

## 2. From the iOS / Android app with mitmproxy (WireGuard mode)

Works for any account, including Apple / Google sign-in. The app's token lives 90 days.
As of December 2026 the Lifesum iOS app does not pin certificates, so mitmproxy can read
its traffic.

1. Install [mitmproxy](https://mitmproxy.org) on your computer (phone and computer on
   the same network).
2. Start it in WireGuard mode, saving only Lifesum traffic, with the token addon:
   ```sh
   mitmdump --mode wireguard -s tools/mitm_token.py "~d lifesum"
   ```
   It prints a WireGuard config and a QR code.
3. On the phone install the **WireGuard** app, add a tunnel by scanning the QR code and
   turn it on.
4. In the phone's browser open `http://mitm.it`, install the mitmproxy certificate, then
   trust it: iOS → Settings → General → VPN & Device Management → install the profile;
   then Settings → General → About → Certificate Trust Settings → enable it.
5. Open Lifesum and pull the diary to refresh. The addon writes the token to
   `lifesum_token.txt` (mode 600) and prints its expiry.
6. Turn the WireGuard tunnel off. You can remove the certificate when done.

```sh
export LIFESUM_TOKEN=$(cat lifesum_token.txt)
python3 lifesum_api.py token      # shows the expiry
```

## 3. From the account website (short-lived)

Signing in at <https://account.lifesum.com> also creates a token, but the site keeps it in
an httpOnly cookie on its own server side, and it lives only ~48 h. Option 2 is better.

## Keep it safe

The token gives full access to your diary and profile. Don't commit it, don't paste it
into issues. Prefer an OS keychain, e.g. on macOS:

```sh
security add-generic-password -s lifesum-api -a token -w "$(cat lifesum_token.txt)" && rm lifesum_token.txt
export LIFESUM_TOKEN=$(security find-generic-password -s lifesum-api -a token -w)
```
