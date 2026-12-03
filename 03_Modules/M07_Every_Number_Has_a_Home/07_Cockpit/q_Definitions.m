// q_Definitions.m · Every Number Has a Home · Cockpit
// Loads the CargoVault view qry_L_Definitions (released reports only) into the sheet L_Definitions, starting at A1.
// The data file comes from the Settings cell "CargoVault data file path" (defined name CV_DataFile).
let
    DataFile = Text.Trim(Text.From(Excel.CurrentWorkbook(){[Name = "CV_DataFile"]}[Content]{0}[Column1])),
    Source = Access.Database(File.Contents(DataFile), [CreateNavigationProperties = false]),
    View = Source{[Schema = "", Item = "qry_L_Definitions"]}[Data]
in
    View
