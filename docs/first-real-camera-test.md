# First camera try on a MacBook

This is for a non-expert. OpenWatch does **not** need an Arlo account or subscription for this path. The direct Arlo path is experimental. It has **not** been proven with a Pro 6 (`VMC4070`) or an Essential Pan Tilt (`VMC3083`).

## What you need

- The MacBook, plugged in, with OpenWatch installed.
- The Arlo camera, charged.
- A **separate camera Wi-Fi network**. A MacBook on normal macOS is a poor choice for hosting that network. Prefer a Raspberry Pi or other Linux computer, or a real Arlo SmartHub if you later decide you need one.
- Optional but easier: a normal RTSP Wi-Fi camera, which OpenWatch already supports without any Arlo pairing.

## Least disruptive test first

1. Start OpenWatch with `./scripts/start-mac.sh` and open http://127.0.0.1:8787.
2. Leave the simulated demo cameras on and confirm Live view works.
3. If you have any ordinary RTSP camera, add it with **Cameras → Add RTSP**. That does not change the Arlo camera.
4. Only after that, consider the experimental Arlo direct listener.

Do **not** factory-reset the Arlo camera for the first try.

## Optional Arlo Friend-account login

This path uses the unofficial `pyaarlo` library. It has **not** been verified with a real Pro 6 (`VMC4070`) or Essential Pan Tilt (`VMC3083`) in this repository. Do not use the owner’s primary Arlo login if you can avoid it.

1. Create a free secondary Arlo account and invite it as a **Friend** from the official Arlo app. Grant camera access.
2. Turn on **email or SMS 2FA** for that Friend account.
3. Start OpenWatch once with `./scripts/start-mac.sh` so `.venv` exists, then install the Catalina-safe bridge:

   ```bash
   ./scripts/install-arlo-mac.sh
   ```

   One-line copy-paste equivalent:

   ```bash
   .venv/bin/python -m pip install --only-binary=cryptography,curl_cffi,pycryptodome "pyaarlo==0.8.0.27" "cryptography==48.0.1"
   ```

   Older Intel Macs on macOS 10.15 Catalina often cannot compile `cryptography`, `curl_cffi`, or `pycryptodome`. The helper asks pip for prebuilt wheels and keeps `cryptography==48.0.1`, which still satisfies `requirements.txt` (`cryptography>=43.0.0`).
4. Restart OpenWatch, sign in as admin, and open **Cameras → Arlo login**.
5. Enter the Friend account, choose email or SMS, and type the 2FA code OpenWatch asks for. Finish that same sign-in; do not start a second login while the code prompt is open.
6. If Arlo rejects the password, wait and try again yourself. If the 2FA code fails or times out, start a new Friend-account sign-in to get a new code.

`VMC4070` is listed by pyaarlo 0.8.0.27. `VMC3083` is not listed, and pan/tilt is not available through that library.

## If you later try Arlo direct

This step can take the camera off the Arlo app.

**Warning:** pairing a camera to a homemade base station usually means removing it from Arlo cloud. Do this only if you accept that the official Arlo app may stop seeing the camera until you restore it.

1. On the camera-network computer, set:
   - `OPENWATCH_ARLO_DIRECT=1`
   - `OPENWATCH_ARLO_DIRECT_BIND=` the address of that camera network, not `0.0.0.0`
2. The camera looks for its base station on TCP port 4000 of the DHCP gateway. The listener must be reachable there.
3. In OpenWatch, open **Cameras → Arlo direct** and watch the status: waiting, registered, streaming, or unsupported.
4. `VMC3083` is documented by Arlo as unable to pair to a SmartHub or base station. Treat it as unsupported for this path.
5. `VMC4070` is not on the published tested lists for this protocol. If it never registers, stop. That is an expected possible result, not something to keep retrying by resetting the camera.

## How to put the camera back on the Arlo app

1. Turn off the experimental listener.
2. Power the camera off and on.
3. Open the official Arlo Secure app, add the camera again, and follow the app’s Bluetooth/Wi-Fi steps.
4. Confirm the camera appears in the Arlo app before relying on it.

## Credits

The ports and pairing behaviour come from public notes in [Meatballs1/arlo-cam-api](https://github.com/Meatballs1/arlo-cam-api), [mliang2/arlo-cam-api](https://github.com/mliang2/arlo-cam-api), and [frandallfarmer/arlo-open-base-station](https://github.com/frandallfarmer/arlo-open-base-station). OpenWatch does not copy their unlicensed source.
