#Requires -Version 7.6
<#
.SYNOPSIS
    Exchange Online tasks of Every Message Has a Home, V2 (C5; Design 2.1, 2.2, 2B.6, 4.2 to 4.4 and 5.10).

.DESCRIPTION
    Each function reads or changes one thing, with the Exchange Online cmdlets of ExchangeOnlineManagement 3.11.1
    (Engineering Standard 2). Parameters are data, never code. Every function that changes something supports -WhatIf
    and -Confirm. Outputs carry a mailbox's business code, never its address, and never a subject or a body.
    No transcript is written: Exchange cmdlets echo addresses, and V2 keeps none (Engineering Standard 5).
    Nothing here removes a rule, a tag, a policy, a role assignment or an item.
#>

Set-StrictMode -Version Latest

function Get-EmhCode {
    <#
    .SYNOPSIS
        The business code of an address, or $null when the address is no pilot mailbox.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)][AllowEmptyString()][string] $Address,
        [Parameter(Mandatory)][hashtable] $Mailboxes
    )
    foreach ($code in $Mailboxes.Keys) {
        if ($Mailboxes[$code].Address -ieq $Address) { return $code }
    }
    return $null
}

function Assert-EmhModule {
    <#
    .SYNOPSIS
        PowerShell 7.6 or later and the pinned ExchangeOnlineManagement: version and manifest hash.
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][hashtable] $Pins)
    if ($PSVersionTable.PSVersion -lt [version]$Pins.PowerShell) {
        throw "PowerShell $($Pins.PowerShell) or later is the project pin"
    }
    $pin = $Pins.ExchangeOnlineManagement
    $module = Get-Module -Name ExchangeOnlineManagement | Select-Object -First 1
    if ($null -eq $module -or $module.Version -ne [version]$pin.Version) {
        throw "ExchangeOnlineManagement $($pin.Version) must be loaded"
    }
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $module.Path.Replace('.psm1', '.psd1')).Hash.ToLowerInvariant()
    if ($hash -ne $pin.ManifestSha256) { throw 'ExchangeOnlineManagement does not match its pinned hash' }
}

function Set-EmhRbacForApplication {
    <#
    .SYNOPSIS
        RBAC for Applications (Design 0.6, Appendix B, T3): the runtime may read the pilot mailboxes only.
    .DESCRIPTION
        A service principal pointer, a management scope over the pilot group, and one role assignment per role. RBAC for
        Applications adds to Entra grants, so a tenant-wide Mail.Read grant in Entra must be removed first; the test
        function shows whether a mailbox outside the pilot is still reachable.
        The pilot group is named by its distinguished name, which the MemberOfGroup filter requires. A scope of the same
        name with another filter, or an assignment of a role with another scope, stops the function before anything is
        written: it never widens or reuses a grant it did not make for the pilot (EM17 G-F64). Removing an old grant is
        a decision of its own (runbook, Permission change).
    #>
    [CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
    param(
        [Parameter(Mandatory)][hashtable] $App,
        [Parameter(Mandatory)][ValidatePattern('^CN=[^,]+,.+')][string] $PilotGroup,
        [string] $ScopeName = 'EMH pilot mailboxes',
        [ValidateSet('Application Mail.Read', 'Application Mail.ReadWrite')]
        [string[]] $Roles = @('Application Mail.Read')
    )
    $filter = "MemberOfGroup -eq '$PilotGroup'"
    $scope = Get-ManagementScope -Identity $ScopeName -ErrorAction SilentlyContinue
    if ($scope -and ([string]$scope.RecipientFilter).Trim() -ne $filter) {
        throw "The management scope '$ScopeName' exists with another filter; V2 does not reuse it. Compare it, then remove or rename it by decision."
    }
    $assignments = @{}
    foreach ($role in $Roles) {
        $existing = @(Get-ManagementRoleAssignment -RoleAssignee $App.ObjectId -Role $role -ErrorAction SilentlyContinue | Where-Object { $_ })
        $other = @($existing | Where-Object { $_.CustomResourceScope -ne $ScopeName })
        if ($other.Count -gt 0) {
            throw "The role '$role' is assigned to the app with another scope; V2 does not add to it. Remove that assignment by decision first."
        }
        $assignments[$role] = $existing.Count -gt 0
    }
    $done = [System.Collections.Generic.List[object]]::new()
    if (-not (Get-ServicePrincipal -Identity $App.ObjectId -ErrorAction SilentlyContinue)) {
        if ($PSCmdlet.ShouldProcess($App.DisplayName, 'New-ServicePrincipal')) {
            New-ServicePrincipal -AppId $App.AppId -ObjectId $App.ObjectId -DisplayName $App.DisplayName | Out-Null
            $done.Add([pscustomobject]@{ Step = 'service_principal'; Name = $App.DisplayName })
        }
    }
    if (-not $scope) {
        if ($PSCmdlet.ShouldProcess($ScopeName, 'New-ManagementScope')) {
            New-ManagementScope -Name $ScopeName -RecipientRestrictionFilter $filter | Out-Null
            $done.Add([pscustomobject]@{ Step = 'scope'; Name = $ScopeName })
        }
    }
    foreach ($role in $Roles) {
        if (-not $assignments[$role] -and $PSCmdlet.ShouldProcess("$role for $($App.DisplayName)", 'New-ManagementRoleAssignment')) {
            New-ManagementRoleAssignment -App $App.ObjectId -Role $role -CustomResourceScope $ScopeName | Out-Null
            $done.Add([pscustomobject]@{ Step = 'role_assignment'; Name = $role })
        }
    }
    return $done.ToArray()
}

function Test-EmhRbacForApplication {
    <#
    .SYNOPSIS
        The allow and the deny half of T3: every pilot mailbox in scope, every control mailbox out of it.
    .DESCRIPTION
        Test-ServicePrincipalAuthorization reads the Exchange side. The real Graph call from the runtime identity is
        the app's `rbac_probe` (runbook, section Tenant tests); RBAC takes up to two hours to apply.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][hashtable] $App,
        [Parameter(Mandatory)][hashtable] $Mailboxes,
        [Parameter(Mandatory)][hashtable] $Control,
        [string] $Role = 'Application Mail.Read',
        [switch] $FailOnError
    )
    $results = foreach ($set in @(@{ Map = $Mailboxes; Expected = $true }, @{ Map = $Control; Expected = $false })) {
        foreach ($code in ($set.Map.Keys | Sort-Object)) {
            $answer = Test-ServicePrincipalAuthorization -Identity $App.ObjectId -Resource $set.Map[$code].ObjectId |
                Where-Object { $_.RoleName -eq $Role }
            $inScope = [bool]($answer | Where-Object { $_.InScope })
            [pscustomobject]@{ Code = $code; Role = $Role; InScope = $inScope; Expected = $set.Expected; Pass = $inScope -eq $set.Expected }
        }
    }
    if ($FailOnError -and ($results | Where-Object { -not $_.Pass })) { throw 'RBAC for Applications does not hold (T3)' }
    return $results
}

function Set-EmhEdgeRule {
    <#
    .SYNOPSIS
        The mail flow rules of IN1 in test mode only (Design 2.1, F14): bulk, auto-replies and read receipts get a mark.
    .DESCRIPTION
        Mode Audit evaluates the conditions without the actions and without policy tips or incident reports. V2 never
        takes a would-be mark from test mode as input; the effect is read from the rule reports. A rule that exists is
        left as it is. Enforcing is a change of its own, with an owner and IT's approval.
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory)][string] $Owner,
        [Parameter(Mandatory)][string] $Approval,
        [Parameter(Mandatory)][datetime] $TestUntil
    )
    $comment = "EMH V2 edge (IN1). Owner: $Owner. Approval: $Approval. Test mode until $($TestUntil.ToString('yyyy-MM-dd'))."
    $rules = @(
        @{ Name = 'EMH edge: bulk'; Mark = 'bulk'; Condition = @{ HeaderMatchesMessageHeader = 'X-Microsoft-Antispam'; HeaderMatchesPatterns = @('BCL:[7-9]') } }
        @{ Name = 'EMH edge: auto-reply'; Mark = 'auto-reply'; Condition = @{ MessageTypeMatches = 'OOF' } }
        @{ Name = 'EMH edge: read receipt'; Mark = 'read-receipt'; Condition = @{ MessageTypeMatches = 'ReadReceipt' } }
    )
    foreach ($rule in $rules) {
        if (Get-TransportRule -Identity $rule.Name -ErrorAction SilentlyContinue) { continue }
        if ($PSCmdlet.ShouldProcess($rule.Name, 'New-TransportRule -Mode Audit')) {
            $condition = $rule.Condition
            New-TransportRule -Name $rule.Name -Mode Audit -SetHeaderName 'X-EMH-Edge' -SetHeaderValue $rule.Mark `
                -Comments $comment -SetAuditSeverity Low @condition | Out-Null
            [pscustomobject]@{ Rule = $rule.Name; Mode = 'Audit' }
        }
    }
}

function Get-EmhMailboxInventory {
    <#
    .SYNOPSIS
        What each pilot mailbox is, its archive and retention state and its sent-item copies (T1, T2), by code.
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][hashtable] $Mailboxes)
    foreach ($code in ($Mailboxes.Keys | Sort-Object)) {
        $m = Get-EXOMailbox -Identity $Mailboxes[$code].ObjectId -Properties ArchiveStatus, AutoExpandingArchiveEnabled, `
            RetentionPolicy, RetentionHoldEnabled, LitigationHoldEnabled, MessageCopyForSentAsEnabled, MessageCopyForSendOnBehalfEnabled
        [pscustomobject]@{
            Code = $code
            Type = [string]$m.RecipientTypeDetails
            ArchiveStatus = [string]$m.ArchiveStatus
            AutoExpandingArchive = [bool]$m.AutoExpandingArchiveEnabled
            RetentionPolicy = [string]$m.RetentionPolicy
            RetentionHold = [bool]$m.RetentionHoldEnabled
            LitigationHold = [bool]$m.LitigationHoldEnabled
            SentAsCopy = [bool]$m.MessageCopyForSentAsEnabled
            SendOnBehalfCopy = [bool]$m.MessageCopyForSendOnBehalfEnabled
        }
    }
}

function Set-EmhSharedMailboxStandard {
    <#
    .SYNOPSIS
        ENT22, F15, T2: sent-item copies stay in the shared mailbox for Send As and Send on Behalf; set, then read back.
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param([Parameter(Mandatory)][hashtable] $Mailboxes)
    foreach ($code in ($Mailboxes.Keys | Sort-Object)) {
        if ($PSCmdlet.ShouldProcess($code, 'Set-Mailbox -MessageCopyForSentAsEnabled -MessageCopyForSendOnBehalfEnabled')) {
            Set-Mailbox -Identity $Mailboxes[$code].ObjectId -MessageCopyForSentAsEnabled $true -MessageCopyForSendOnBehalfEnabled $true
        }
        $m = Get-Mailbox -Identity $Mailboxes[$code].ObjectId
        [pscustomobject]@{
            Code = $code
            SentAsCopy = [bool]$m.MessageCopyForSentAsEnabled
            SendOnBehalfCopy = [bool]$m.MessageCopyForSendOnBehalfEnabled
        }
    }
}

function Get-EmhTraceAggregate {
    <#
    .SYNOPSIS
        Message trace as counts only (Design 6.2, the baseline): per mailbox code, day, direction and status.
    .DESCRIPTION
        Get-MessageTraceV2 covers 90 days, at most 10 days per query and 5,000 rows per call; the next page starts at
        the last row's recipient and time. Addresses are turned into codes on the way in and dropped.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][hashtable] $Mailboxes,
        [Parameter(Mandatory)][datetime] $Start,
        [Parameter(Mandatory)][datetime] $End,
        [ValidateRange(1, 5000)][int] $PageSize = 5000
    )
    if (($End - $Start).TotalDays -gt 90) { throw 'message trace reaches back 90 days' }
    $counts = @{}
    for ($from = $Start; $from -lt $End; $from = $from.AddDays(10)) {
        $to = if ($from.AddDays(10) -lt $End) { $from.AddDays(10) } else { $End }
        $startingRecipient = $null
        $pages = 0
        do {
            $query = @{ StartDate = $from; EndDate = $to; ResultSize = $PageSize }
            if ($startingRecipient) { $query.StartingRecipientAddress = $startingRecipient }
            $rows = @(Get-MessageTraceV2 @query)
            foreach ($row in $rows) {
                $received = $row.Received.ToUniversalTime().ToString('yyyy-MM-dd')
                foreach ($pair in @(@($row.RecipientAddress, 'received'), @($row.SenderAddress, 'sent'))) {
                    $code = Get-EmhCode -Address $pair[0] -Mailboxes $Mailboxes
                    if ($null -eq $code) { continue }
                    $key = '{0}|{1}|{2}|{3}' -f $code, $received, $pair[1], $row.Status
                    $counts[$key] = 1 + [int]$counts[$key]
                }
            }
            $startingRecipient = $null
            if ($rows.Count -eq $PageSize) {
                $startingRecipient = $rows[-1].RecipientAddress
                $to = $rows[-1].Received
            }
            if (++$pages -gt 1000) { throw 'message trace did not end after 1,000 pages' }
        } while ($startingRecipient)
    }
    foreach ($key in ($counts.Keys | Sort-Object)) {
        $code, $day, $direction, $status = $key -split '\|'
        [pscustomobject]@{ Code = $code; Day = $day; Direction = $direction; Status = $status; Count = $counts[$key] }
    }
}

function Get-EmhEwsInventory {
    <#
    .SYNOPSIS
        EWS in the tenant (Design 4.4, decision 136): the organization switch, each pilot mailbox's, and counts only.
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][hashtable] $Mailboxes)
    $org = Get-OrganizationConfig
    $all = @(Get-CASMailbox -ResultSize Unlimited -Properties EwsEnabled)
    [pscustomobject]@{
        OrganizationEwsEnabled = $org.EwsEnabled
        MailboxesEwsOn = @($all | Where-Object { $_.EwsEnabled -eq $true }).Count
        MailboxesEwsOff = @($all | Where-Object { $_.EwsEnabled -eq $false }).Count
        MailboxesEwsDefault = @($all | Where-Object { $null -eq $_.EwsEnabled }).Count
        Pilot = @(foreach ($code in ($Mailboxes.Keys | Sort-Object)) {
                $cas = Get-CASMailbox -Identity $Mailboxes[$code].ObjectId -Properties EwsEnabled
                [pscustomobject]@{ Code = $code; EwsEnabled = $cas.EwsEnabled }
            })
    }
}

function Set-EmhMrmPolicy {
    <#
    .SYNOPSIS
        A new MRM policy with one default archive tag, assigned per approved mailbox (Design 2B.6, 4.2; EM08-48).
    .DESCRIPTION
        Only Exchange retention tags move mail to the archive. While eDocs does not hold the record, no tag moves earlier
        than 730 days. A shorter tag is a counted migration: the count of items it will move must be given, and the desk
        is told first. The Default MRM Policy is never changed; a new policy is made and assigned per mailbox.
    #>
    [CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
    param(
        [Parameter(Mandatory)][hashtable] $Mailboxes,
        [Parameter(Mandatory)][ValidateRange(365, 3650)][int] $AgeLimitDays,
        [string] $PolicyName = 'EMH pilot archive',
        [switch] $EdocsHoldsTheRecord,
        [Nullable[int]] $CountedItems
    )
    if ($AgeLimitDays -lt 730 -and -not ($EdocsHoldsTheRecord -and $null -ne $CountedItems)) {
        throw 'a tag under 730 days needs eDocs to hold the record and the counted items (EM08-48)'
    }
    if ($PolicyName -eq 'Default MRM Policy') { throw 'the Default MRM Policy is never changed' }
    $tagName = "EMH archive after $AgeLimitDays days"
    if (-not (Get-RetentionPolicyTag -Identity $tagName -ErrorAction SilentlyContinue) -and $PSCmdlet.ShouldProcess($tagName, 'New-RetentionPolicyTag')) {
        New-RetentionPolicyTag -Name $tagName -Type All -RetentionEnabled $true -AgeLimitForRetention $AgeLimitDays -RetentionAction MoveToArchive | Out-Null
    }
    if (-not (Get-RetentionPolicy -Identity $PolicyName -ErrorAction SilentlyContinue) -and $PSCmdlet.ShouldProcess($PolicyName, 'New-RetentionPolicy')) {
        New-RetentionPolicy -Name $PolicyName -RetentionPolicyTagLinks $tagName | Out-Null
    }
    foreach ($code in ($Mailboxes.Keys | Sort-Object)) {
        if ($PSCmdlet.ShouldProcess($code, "Set-Mailbox -RetentionPolicy '$PolicyName'")) {
            Set-Mailbox -Identity $Mailboxes[$code].ObjectId -RetentionPolicy $PolicyName
            [pscustomobject]@{ Code = $code; RetentionPolicy = $PolicyName; AgeLimitDays = $AgeLimitDays }
        }
    }
}

function Set-EmhOwaMailboxPolicy {
    <#
    .SYNOPSIS
        PSTs in new Outlook (Design 4.3, F50): an OWA mailbox policy with OutlookDataFile, assigned to the clerks.
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory)][string[]] $Clerks,
        [string] $PolicyName = 'EMH pilot clerks',
        [ValidateSet('Deny', 'NoExportNoOpenNoGrow', 'NoExportNoGrow', 'NoExport')]
        [string] $OutlookDataFile = 'Deny'
    )
    if (-not (Get-OwaMailboxPolicy -Identity $PolicyName -ErrorAction SilentlyContinue) -and $PSCmdlet.ShouldProcess($PolicyName, 'New-OwaMailboxPolicy')) {
        New-OwaMailboxPolicy -Name $PolicyName | Out-Null
    }
    if ($PSCmdlet.ShouldProcess($PolicyName, "Set-OwaMailboxPolicy -OutlookDataFile $OutlookDataFile")) {
        Set-OwaMailboxPolicy -Identity $PolicyName -OutlookDataFile $OutlookDataFile
    }
    $assigned = 0
    foreach ($clerk in $Clerks) {
        if ($PSCmdlet.ShouldProcess('a clerk mailbox', "Set-CASMailbox -OwaMailboxPolicy '$PolicyName'")) {
            Set-CASMailbox -Identity $clerk -OwaMailboxPolicy $PolicyName
            $assigned++
        }
    }
    [pscustomobject]@{ Policy = $PolicyName; OutlookDataFile = $OutlookDataFile; Assigned = $assigned }
}

Export-ModuleMember -Function Get-EmhCode, Assert-EmhModule, Set-EmhRbacForApplication, Test-EmhRbacForApplication, `
    Set-EmhEdgeRule, Get-EmhMailboxInventory, Set-EmhSharedMailboxStandard, Get-EmhTraceAggregate, Get-EmhEwsInventory, `
    Set-EmhMrmPolicy, Set-EmhOwaMailboxPolicy
