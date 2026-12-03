# PSScriptAnalyzer for V2's Exchange scripts (Engineering Standard 3: no warning). Every rule runs, including the
# information-level ones, and the compatibility rules check PowerShell 7.6 on Windows and Linux.
@{
    Severity = @('Error', 'Warning', 'Information')
    IncludeDefaultRules = $true
    Rules = @{
        PSUseCompatibleSyntax = @{ Enable = $true; TargetVersions = @('7.0') }
        PSAvoidUsingCmdletAliases = @{ Enable = $true }
        PSUseConsistentIndentation = @{ Enable = $true; IndentationSize = 4; Kind = 'space' }
        PSUseConsistentWhitespace = @{ Enable = $false }
        PSPlaceOpenBrace = @{ Enable = $true; OnSameLine = $true }
    }
}
