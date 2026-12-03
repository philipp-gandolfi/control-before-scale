@{
    RootModule = 'EmhExchange.psm1'
    ModuleVersion = '0.5.0'
    GUID = '5d0f7e6a-2b1c-4e3d-9f8a-7b6c5d4e3f2a'
    Author = 'Every Message Has a Home, V2'
    Description = 'Exchange Online tasks of V2 (C5): RBAC for Applications, edge rules in test mode, inventories, MRM and OWA policy.'
    PowerShellVersion = '7.6'
    CompatiblePSEditions = @('Core')
    FunctionsToExport = @(
        'Get-EmhCode', 'Assert-EmhModule', 'Set-EmhRbacForApplication', 'Test-EmhRbacForApplication', 'Set-EmhEdgeRule',
        'Get-EmhMailboxInventory', 'Set-EmhSharedMailboxStandard', 'Get-EmhTraceAggregate', 'Get-EmhEwsInventory',
        'Set-EmhMrmPolicy', 'Set-EmhOwaMailboxPolicy'
    )
    CmdletsToExport = @()
    VariablesToExport = @()
    AliasesToExport = @()
    PrivateData = @{ PSData = @{ Tags = @('Exchange', 'MODEL') } }
}
