# Build and release guide — source only

The supplied source has not been compiled into a native Android or iOS application in the delivery workspace. Follow this guide on a developer workstation, resolve all diagnostics, and complete production hardening before release. Do not submit a shared-PIN demo as a finished public service.

## Initialize and validate

1. Run `node setup-mobile.mjs` from the project root.
2. In `mobile`, run `npx expo-doctor` and resolve all issues. Install any SDK-compatible corrections using `npx expo install`, not arbitrary React Native versions.
3. Configure a real HTTPS staging API endpoint in `.env`. There is no public hosting provisioned by this ZIP.
4. Confirm legal control of the Android package and Apple bundle identifiers; `org.silverrupee.yantrasaathi.*` values are placeholders, not a statement of registered ownership.
5. Replace/review icons, brand presentation, support details, location permission translations and store listing assets.
6. Exercise every user role on physical Android and iOS devices and run the manual QA checklist.

## Three separately built apps

The shared source renders only the role specified by `EXPO_PUBLIC_APP_VARIANT` in a role-specific build. Server authorization still independently verifies the signed-in role; client visibility is not the security boundary.

Profiles in `mobile/eas.json`:

| Profile | Variant | Android output | iOS purpose |
|---|---|---|---|
| customer-apk | customer | APK, internal demo | internal distribution if configured |
| owner-apk | owner | APK, internal demo | internal distribution if configured |
| admin-apk | admin | APK, internal demo | internal distribution if configured |
| customer-store | customer | AAB | store build |
| owner-store | owner | AAB | store build |
| admin-store | admin | AAB | store build |

The profile names ending in `apk` should normally be used with `--platform android`. iOS internal distribution has separate Apple provisioning/device requirements.

## Expo project ownership and signing

Install/use EAS CLI on your workstation and sign into your own account:

```sh
npx eas-cli@latest login
```

Set the desired variant in the terminal before initializing its Expo project. On macOS/Linux:

```sh
export EXPO_PUBLIC_APP_VARIANT=customer
npx eas-cli@latest init
```

PowerShell equivalent:

```powershell
$env:EXPO_PUBLIC_APP_VARIANT='customer'
npx eas-cli@latest init
```

The dynamic configuration expects an optional `EXPO_PUBLIC_EAS_PROJECT_ID` environment variable. If EAS reports that it cannot modify the dynamic configuration automatically, use the UUID EAS gives you and set that variable, then rerun configuration. The UUID is a public project identifier, not a secret. Do not fabricate one.

Create a distinct Expo project ID for each variant. The safest initial setup is three copies of the initialized mobile project, one for each variant, each with its own `.env` setting `EXPO_PUBLIC_APP_VARIANT`, `EXPO_PUBLIC_EAS_PROJECT_ID` and HTTPS `EXPO_PUBLIC_API_URL`. Alternatively maintain a carefully tested per-variant EAS environment. Never reuse a customer EAS project ID for the owner or admin project inadvertently.

For cloud builds, also configure `EXPO_PUBLIC_API_URL` with the actual HTTPS staging/production address in each Expo project's EAS environment. APK profiles explicitly select the `preview` environment; store profiles select `production`. Set the applicable variant and project ID there as needed. A local `.env` is ignored by Git/upload rules and must not be assumed to reach a remote builder. The public API URL is not a secret, but tokens and PINs must never be embedded. Confirm the resolved environment in the EAS build logs.

Use your own credentials to configure Android keystores and Apple certificates/profiles when EAS prompts. No keys, certificates, Expo account, Google Play account or Apple developer account is included.

## Android preview APK

From the customer-configured `mobile` folder:

```sh
npx eas-cli@latest build --platform android --profile customer-apk
```

Repeat in the owner/admin configured folders with `owner-apk` and `admin-apk`. EAS returns build download links after a successful build. An APK is an installable Android package; these commands have not been run for this delivery.

## Google Play store bundle

After production authentication, API hosting, policy and operational work are completed:

```sh
npx eas-cli@latest build --platform android --profile customer-store
```

Upload the successful AAB to the appropriate Google Play Console application, complete its required testing/review steps and declarations, and verify signing. Repeat for owner/admin if you decide those should also be public apps. Consider private distribution for admin instead of a public store listing.

Do not assume a successful build means the app is approved or ready to collect personal data.

## Apple iOS build

On the customer project, using your Apple developer account and correct bundle identifier:

```sh
npx eas-cli@latest build --platform ios --profile customer-store
```

EAS cloud builds can produce the signed iOS artifact using an appropriately provisioned Apple account. Follow the EAS/TestFlight/App Store Connect process for testing, review and submission. Repeat in the owner/admin projects if needed. iOS does not install Android APKs.

Review Apple's export-compliance questions truthfully for the final dependency set and feature set; this prototype deliberately does not make a blanket export declaration for you.

## Store submission prerequisites

Consult the official current checklists for both stores immediately before submission. At minimum prepare support and privacy-policy web pages, in-app and web account-deletion workflows where required, accurate privacy/data-safety declarations, screenshots and metadata in supported languages, appropriate reviewer access, working backend services, current platform-target/build settings, permissions justification and truthful descriptions of pricing and government independence.

Authoritative build documentation reviewed for this package:

- Expo Build introduction: https://docs.expo.dev/build/introduction/
- Expo SDK reference: https://docs.expo.dev/versions/latest/

Platform submission requirements change. No claim is made that this document verifies every current Google/Apple requirement or that this package is store compliant.
