# Every Order Has a Home: Fact sheet

*Deliverable 08 · Edition 1.2 · Nov. 30, 2026 · Gandolfi Insight*

Every public fact the package relies on, its source, when it was checked and where the package uses it. A fact marked **open before sending** was confirmed only through a secondary source or could not be opened from the review environment. Open its page once before the package leaves Gandolfi Insight. Nothing here describes Kinward Freight's systems, which stay OPEN until A0.

| ID | Fact | Source | Checked | Used in | Status |
|---|---|---|---|---|---|
| F-01 | DCSA published Track & Trace 3.0.0 on Sept. 30, 2026. | DCSA announcement (brief note [3], https://dcsa.org/newsroom/track-and-trace-3-0-0-iot-reefer-visibility); trade reports of the same date (Safety4Sea, AJOT, Tradlinx) | Nov. 30, 2026 | Brief ch. 7 and note [3]; Design 0.3, 4.2 | Confirmed by secondary sources; open before sending |
| F-02 | Version 3.0.0 goes first to DCSA members and DCSA+ partners; the public release is planned for the second half of 2027. | Same as F-01 (Cyprus Shipping News, Oct. 6, 2026; AJOT) | Nov. 30, 2026 | Brief ch. 7; Design 4.2 | Confirmed by secondary sources |
| F-03 | Organizations on 2.2.0 have to plan and implement a migration to 3.0.0, because the information exchanged and the way it is shared both change. | Same as F-01 (Hellenic Shipping News, AJOT) | Nov. 30, 2026 | Brief ch. 7; Design 4.2; Carrier_Profile "Version migration" | Confirmed by secondary sources |
| F-04 | Version 3.0.0 represents changes to shipments and documents more clearly and improves how corrected or withdrawn events are communicated. | Riviera Maritime Media report on the 3.0.0 release | Nov. 30, 2026 | Design 0.3 | Confirmed by a secondary source |
| F-05 | DCSA's head of standards described 2.2.0 as one of DCSA's most widely used and adopted standards. | Riviera Maritime Media; Supply & Demand Chain Executive | Nov. 30, 2026 | Background for E-07 | Confirmed by secondary sources |
| F-06 | The Track & Trace Interface Standard 2.2 added a subscription callback API, with subscription ID and notification signature headers for security. | DCSA newsroom (brief note [2], https://dcsa.org/newsroom/dcsa-releases-track-trace-interface-standard-version-2-2); Container News | Nov. 30, 2026 | Brief ch. 2 and note [2]; Design 4.6; `adapters/push.py` | Confirmed; header format to confirm in the carrier profile |
| F-07 | CMA CGM publishes a Track and Trace API aligned with DCSA Track & Trace 2.2.0, with operations to search and retrieve events; its public and private connections differ in event coverage. | API directory listing of the CMA CGM portal (apis.io), pointing to https://api-portal.cma-cgm.com | Nov. 30, 2026 | Design 0.3 | Secondary source; open before sending |
| F-08 | WiseTech describes CargoWise Neo as giving a forwarder's customers live access to shipments, orders, declarations and invoices, with shipment milestones and documents. | cargowise.com pages for CargoWise Neo (brief note [1]) | Nov. 30, 2026 | Brief ch. 2 and note [1]; Design 0.3 | Confirmed on cargowise.com |
| F-09 | WiseTech published "The Kinward Freight on CargoWise" on Sept. 21, 2021. | wisetechglobal.com news | Nov. 30, 2026 | Background: Kinward Freight runs CargoWise | Confirmed (title and date) |
| F-10 | Kinward Freight's public website links a customer login and Track & Trace. | (company website, not linked) | Not reachable from the review environment | Background only: the brief names Kinward Freight's existing customer entry point without describing it | Open before citing |
| F-11 | UN/LOCODE, the United Nations Code for Trade and Transport Locations, is UNECE Recommendation No. 16 (ECE/TRADE/227), maintained by UNECE. | UN Statistics Division classification registry; Interoperable Europe | Nov. 30, 2026 | Design 1.6; CargoWise_Mapping | Confirmed |

## Not a public fact

The DCSA event codes in `DCSA_Event_Map.csv` and in the adapter (`CONF` with `BKG`, `ARRI`, `DEPA`, `LOAD`, `DISC`, `GTOT`, the classifiers `ACT`, `EST` and `PLN`, and the field names) follow the Track & Trace 2.2 interface standard and its event naming convention. They are a working assumption until the integration owner pins the carrier's actual profile and revision at A0 (row A0-2.1). The adapter refuses anything it cannot map, so a difference shows up as a recorded refusal, not as a wrong status.
