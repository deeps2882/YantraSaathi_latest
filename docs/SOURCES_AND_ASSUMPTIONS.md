# Sources, evidence and assumptions

Reference date supplied for the task: 29 December 2026. Research performed while preparing the package. Web snippets and retrieved pages support only the points stated below; this is not a certification of live programme rules, current prices or complete district correctness.

## Official programme context and help portal

- **Agriculture — District Bengaluru Urban, Government of Karnataka**
  https://bengaluruurban.nic.in/en/departments/agriculture-department/
  Retrieved page describes Krishi Yanthradhare as custom-hire/service centres intended to help farmers access machinery. Used only to support the reference concept, not to infer live availability, discount eligibility, prices or an affiliation.
- **Department of Agriculture — Kodagu District**
  https://kodagu.nic.in/en/department-of-agriculture/
  Search result identifies `https://raitamitra.karnataka.gov.in` as the Karnataka Agriculture Department website. The app's official-portal button opens that website externally. No specific public booking endpoint was verified or invented.
- **Digital Platform for Farm Mechanization and Technology, Government of India**
  https://agrimachinery.nic.in/index
  Search result identifies the government mechanization platform and FARMS FAQ. The app does not integrate with this platform.
- **FAQ_CHC_MobAPP.pdf**
  https://agrimachinery.nic.in/Files/FAQ_CHC_MobAPP.pdf
  Located as an official FARMS reference. The fetch returned binary PDF content rather than a usable parsed text document, so detailed policy or pricing claims are not based on its body.

## Historical rental-rate evidence, not December 2026 quotations

- **Fiscal Policy Institute Bengaluru — InternReport_Mallikarjun_28052024.pdf**
  https://fpibengaluru.karnataka.gov.in/storage/pdf-files/Intern%20Reports/InternReport_Mallikarjun_28052024.pdf
  Search-indexed table 5.6 lists per-hour custom-hiring comparisons, including disc plough ₹650 CHSC / ₹700 local; 42-blade rotovator ₹1000 / ₹1100; seed drill ₹700 / ₹800; leveller blade ₹650 / ₹700; bund former ₹500 / ₹600; combine harvester ₹1500 / ₹2000. Full PDF fetch failed with `ConnectError('')`; this package explicitly treats these as dated search-indexed historical benchmarks, not independently reverified present-day tariffs.

The six corresponding seeded base prices use those local-farmer figures. Tractor, power tiller and all other catalogue values are explicitly unverified planning assumptions. They are plausible starting points for a pricing discussion, not representations of actual 2026 market quotations. Owner/operator, horsepower, crop, location, transport, fuel, soil and season can materially change rental terms. No supported current market quote was found for every requested machine type.

Permanent drip systems are not generally interchangeable with portable kit hire; storage, hand tools, dryers, grading and precision equipment may use a different commercial unit. Their hourly values are illustrative equivalents to demonstrate the requested pricing engine. Obtain actual product-specific owner quotations and choose appropriate billing units before launch.

## District reference data

The offline lists are hand-curated application reference data, not a live registry integration. They include five southern states plus optional adjacent/southern Union Territory coverage. Maintain both copies in `mobile/src/districts.json` and `backend/data/districts.json` together.

Evidence checked:

- **History — Alluri Sitharamaraju District**
  https://allurisitharamaraju.ap.gov.in/history/
  Search snippet states Andhra Pradesh increased from 26 to 28 districts with effect from 31 December 2025. Direct page fetch failed because the TLS certificate had expired. The reference list includes Markapuram and Polavaram; verify final spellings and boundaries against an official current registry before launch.
- **Two new districts, Polavaram and Markapuram, come into force — The Hindu**
  https://www.thehindu.com/news/national/andhra-pradesh/two-new-districts-polavaram-and-markapuram-come-into-force/article70461053.ece
  Search result corroborates the two additional district names. No claims beyond that are based on this article.
- **Chief Commissioner of Land Administration — District websites**
  https://ccla.ap.gov.in/CCLA/DistrictWebistes.html
  Located in search; direct fetch failed with `ConnectError('')`.
- **Districts — Information and Public Relations Department, Government of Telangana**
  https://ipr.telangana.gov.in/districts/
  Located in search with district-name snippet; direct fetch failed with `ConnectError('')`.
- **Details of all 33 districts in Telangana State**
  https://brahminparishad.telangana.gov.in/resources/downloads/Details_of_all_33_Districts.pdf
  Official search snippet confirms a 33-district reference.
- **Tamil Nadu Government Portal — District collectors**
  https://www.tn.gov.in/district_collector.php
  Located in search; direct fetch failed with `ConnectError('')`.
- **Karnataka Cabinet approves renaming of Ramanagara district as Bengaluru South — The Economic Times**
  https://economictimes.indiatimes.com/news/bengaluru-news/karnataka-cabinet-approves-renaming-of-ramanagara-district-as-bengaluru-south/articleshow/121342569.cms
  Search result supports using Bengaluru South rather than Ramanagara as the display name. This is a press report, not a government gazette verification.

Kerala, Tamil Nadu, Karnataka and UT entries were not individually verified against current gazette notifications. A state/district list is included to make the prototype usable; no claim of fully verified coverage as of December 2026 is made. Puducherry's Karaikal, Mahe, Puducherry and Yanam are presented as districts/regions to avoid claiming all four are formal districts.

Recommended launch task: reconcile all reference entries and aliases with the current authoritative Local Government Directory/state district administration, add stable IDs and version metadata, and establish a maintenance process. Do not silently treat historic aliases as different farmers or service areas.

## Build approach

- **Expo Build** https://docs.expo.dev/build/introduction/
  Retrieved documentation confirms hosted Android/iOS builds, internal distribution, managed signing options and the EAS CLI workflow.
- **Expo SDK reference** https://docs.expo.dev/versions/latest/
  Retrieved documentation states SDK versions target specific React Native versions and recommends the official project generator. The setup script therefore bootstraps a current compatible blank template instead of hard-coding an unverified December 2026 SDK combination.

No Expo/npm dependency download, JSX compilation, Android SDK, Xcode, signed mobile build, signing operation or store submission was performed here.

## Explicit business assumptions requested or chosen

- YantraSaathi name, hourly booking concept, farmer fields, six languages, contact phone/email and requested SC/ST-or-women 50% discount come from the requester.
- Small/medium/large acre thresholds, 0.9/1.0/1.1 rate factors, 10% FPO discount, best-discount-not-stacking rule and ₹300 sample delivery charge are prototype assumptions, not verified government rules.
- Income, caste category, gender and Aadhaar suffix are optional to reduce unnecessary collection. Aadhaar last four digits do not verify identity.
- Eligibility is self-declared. This package does not verify entitlement or budget subsidy funding.
- All seeded centres, assets and accounts are fictional. Bengaluru is only a convenient demonstration search area, not an assertion about the requester's location.
- Google Maps links provide a map view. Asset availability is computed from this application's database, never inferred from Google Maps.
