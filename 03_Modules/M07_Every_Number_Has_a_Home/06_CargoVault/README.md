# CargoVault: Access source code

Beta edition · November 2026

CargoVault is delivered as source code, so IT can read every line before anything runs. The seven modules build the application inside a blank Microsoft Access file. Nothing here is a ready-made database file.

## Install (summary)

The full procedure, with checks after each step, is in `04_Implementation_and_Pilot_Test_Guide.md`.

1. Create a local folder such as `C:\CargoVault` and add it to Access **Trusted Locations** (File > Options > Trust Center).
2. In Access, create a blank database `C:\CargoVault\CargoVault_App.accdb`.
3. Open the Visual Basic editor (Alt+F11) and import the seven files with File > Import File:
   `modCV_Util.bas`, `modCV_Setup.bas`, `modCV_Import.bas`, `modCV_Report.bas`, `modCV_Pack.bas`, `modCV_Archive.bas`, `modCV_UI.bas`.
4. Choose Debug > Compile. It must finish without a message.
5. Open the Immediate window (Ctrl+G), type `SetupCargoVault` and press Enter. This builds the Control Panel and the other forms and opens **Settings**.
6. In **Settings**, enter the four folders, press **Save paths**, then **Create a MODEL data file** and choose `09_Sample_Data/TradeLaneMap_MODEL.csv`.

Every further user copies `CargoVault_App.accdb` to a trusted local folder, opens **Settings** and presses **Connect to a data file**.

## What each module does

| Module | Job |
|---|---|
| `modCV_Util` | Settings, message catalog, the column contract, CSV reading and writing, number formats, file fingerprints |
| `modCV_Setup` | First installation, MODEL and LIVE data files, linking, reference tables, the views Power Query reads |
| `modCV_Import` | **Import new files** with the checks IMP-001 to IMP-014 in the order of the reference sheet |
| `modCV_Report` | **Prepare monthly report**, the draft review sheet and **Release monthly report** |
| `modCV_Pack` | **Export Claude Pack**: the nine files with Display columns and the small-group rule |
| `modCV_Archive` | **Write archive copy** with fingerprints and a rebuild note |
| `modCV_UI` | The forms and the click handler behind every button |

## Requirements

Windows with Microsoft 365 Access and Excel of the same bitness; the data file on a file-server share (SMB), never in OneDrive or a SharePoint library; the Windows tool `certutil` for SHA-256 fingerprints (part of Windows). No add-ins and no extra references beyond the standard Access set.

## What was checked, and what is not yet

The rules in this code follow the reference calculations in `09_Sample_Data/generator`. A Python twin that follows the same steps reproduces the expected Claude Packs byte for byte, except the release time. A static check finds no unbalanced blocks, no undeclared variables and no calls to missing procedures. The code has not been run in Access by Gandolfi Insight: compiling it and running the MODEL rehearsal are pilot tests at Kinward Freight.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
