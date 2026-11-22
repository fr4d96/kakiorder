# Run the mobile-first version on macOS

## Quick demo

Open the included demo.html in Safari or Chrome on your Mac. The sample kitchen
is interactive, uses local browser storage and does not need installation.
No real payment is taken. It does not synchronise between devices.

## Full application

Use Python 3.11 or newer (Python 3.13 was used in testing). In Terminal, change to
the extracted kakiorder directory containing run.py. On macOS, typing `cd ` and
dragging that folder from Finder into Terminal avoids guessing its path.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py --demo
```

Open http://localhost:8000 on the Mac and select Explore a sample kitchen. Keep
Terminal open. Control+C stops the server. Run without --demo to create your own
business rather than using the fictional kitchen.

To restart later, activate the existing .venv and run python run.py again. The
redesign does not require Node.js or a new frontend build tool.

## Try it on your actual phone, on the same Wi-Fi

For a private development preview using sample data only:

```sh
source .venv/bin/activate
python run.py --demo --host 0.0.0.0 --port 8000
```

Find your Mac's local IPv4 address in its network settings. For example, when the
Mac's address is 192.168.1.25, open this on the phone:

```text
http://192.168.1.25:8000
```

Replace the example IP with the actual Mac address. Both devices must be on the
same trusted network. Allow the local connection if the macOS firewall asks.
A guest Wi-Fi network or access-point isolation may prevent devices connecting.
The Mac must remain awake and the server must stay running. localhost on the phone
means the phone, not the Mac.

Use the sample kitchen only for this unencrypted LAN test. Do not expose this
port through your router, publish it on the internet, enter real customer data or
use live payment credentials here. Real customers need the HTTPS deployment in
DEPLOYMENT.md. The standalone HTML and full server use separate data stores.

The full server generates menu links using its request origin unless
PUBLIC_BASE_URL overrides it. A link opened via the phone's local-IP address is
still a private-network link, not a public ordering address.

## Preserve your existing business data

Stop the old server first. Back up its complete data folder, including hidden
.secret and the uploads/receipts subfolders. Do not discard it when replacing
source code. No database migration is needed for this interface-only release.

One approach is to keep the data in its existing location and point the new app
at it before starting:

```sh
export KAKIORDER_DATA="/absolute/path/to/your/existing/kakiorder/data"
python run.py
```

Replace the path with the real path. Never point two independently running app
instances at the same data directory. Keep the backup until the upgraded app has
been checked.

## Home-screen shortcut

The full app includes a web manifest and icons. Use your mobile browser's Add to
Home Screen option when available. This is a web app, not an App Store/Play Store
binary. It still needs the server and an internet or local-network connection;
there are no offline orders, push notifications or background payment checks.
