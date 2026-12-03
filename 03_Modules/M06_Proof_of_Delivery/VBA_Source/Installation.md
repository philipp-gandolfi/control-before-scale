# Installation

1. Unblock the downloaded ZIP and workbook. In Windows, right-click each downloaded file, choose Properties, check Unblock if shown and click OK. Extract the ZIP after unblocking it. Keep a copy of the original workbook.
2. Open the workbook in desktop Excel. Press Alt+F11. Choose File > Import File and import all six `.bas` files. Each file creates one standard module. Remove an older installed version only when replacing that version deliberately. Do not import `ThisWorkbook.txt` as a standard module.
3. In Project Explorer, open ThisWorkbook under Microsoft Excel Objects. Paste the two events from `ThisWorkbook.txt` into that code window. Keep one `Option Explicit` line. If either event already exists, merge its call rather than adding a second event with the same name.
4. Choose Debug > Compile VBAProject. Resolve any reported error before proceeding. The package needs no added Outlook, Scripting or ADODB reference.
5. Save the workbook as `ProofOfDelivery.xlsm`. Keep the original `.xlsx` file. Close and reopen the `.xlsm` copy under the organization's macro policy.
6. Press Alt+F8 and run `POD_InstallButtons`. Confirm the three navy buttons appear within `ck_ButtonArea` on Cockpit. Running the installer again updates them. Run it again after renaming the workbook.

IT should provide a trusted location or sign the macros under its approved policy. Test imports on a copy before using live records. Follow the host verification checks before accepting the package.

The workbook starts no macro when it opens. The two edit events run only when Excel permits macros. With macros disabled, use the core workbook and the manual steps in Guide.
