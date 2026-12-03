#Requires -Version 7.6
# Pester 5 tests of the Exchange tasks of V2 (C5). The Exchange Online cmdlets are stubs, mocked inside the module:
# no tenant is reached. MODEL data only (RFC 2606).

BeforeAll {
    # Stubs with the parameters the module passes, so that Pester can mock them.
    function global:Get-ServicePrincipal { param($Identity, $ErrorAction) }
    function global:New-ServicePrincipal { param($AppId, $ObjectId, $DisplayName) }
    function global:Get-ManagementScope { param($Identity, $ErrorAction) }
    function global:New-ManagementScope { param($Name, $RecipientRestrictionFilter) }
    function global:Get-ManagementRoleAssignment { param($RoleAssignee, $Role, $ErrorAction) }
    function global:New-ManagementRoleAssignment { param($App, $Role, $CustomResourceScope) }
    function global:Test-ServicePrincipalAuthorization { param($Identity, $Resource) }
    function global:Get-TransportRule { param($Identity, $ErrorAction) }
    function global:New-TransportRule {
        param($Name, $Mode, $SetHeaderName, $SetHeaderValue, $Comments, $SetAuditSeverity, $HeaderMatchesMessageHeader, $HeaderMatchesPatterns, $MessageTypeMatches)
    }
    function global:Get-EXOMailbox { param($Identity, $Properties) }
    function global:Get-Mailbox { param($Identity) }
    function global:Set-Mailbox { param($Identity, $MessageCopyForSentAsEnabled, $MessageCopyForSendOnBehalfEnabled, $RetentionPolicy) }
    function global:Get-MessageTraceV2 { param($StartDate, $EndDate, $ResultSize, $StartingRecipientAddress) }
    function global:Get-OrganizationConfig { }
    function global:Get-CASMailbox { param($Identity, $ResultSize, $Properties) }
    function global:Set-CASMailbox { param($Identity, $OwaMailboxPolicy) }
    function global:Get-RetentionPolicyTag { param($Identity, $ErrorAction) }
    function global:New-RetentionPolicyTag { param($Name, $Type, $RetentionEnabled, $AgeLimitForRetention, $RetentionAction) }
    function global:Get-RetentionPolicy { param($Identity, $ErrorAction) }
    function global:New-RetentionPolicy { param($Name, $RetentionPolicyTagLinks) }
    function global:Get-OwaMailboxPolicy { param($Identity, $ErrorAction) }
    function global:New-OwaMailboxPolicy { param($Name) }
    function global:Set-OwaMailboxPolicy { param($Identity, $OutlookDataFile) }

    $here = Split-Path -Parent $PSCommandPath
    Import-Module (Join-Path $here '..' 'EmhExchange' 'EmhExchange.psd1') -Force
    $script:Data = Import-PowerShellDataFile (Join-Path $here '..' 'data' 'pilot.model.psd1')
    $script:Source = Get-Content -Raw (Join-Path $here '..' 'EmhExchange' 'EmhExchange.psm1')
}

AfterAll {
    Remove-Module EmhExchange -ErrorAction SilentlyContinue
}

Describe 'codes, never addresses' {
    It 'finds a pilot mailbox by its address in any case, and nothing else' {
        Get-EmhCode -Address 'OCEAN.IMPORT.HOU01@kinward-model.example.org' -Mailboxes $Data.Mailboxes | Should -Be 'OCEAN-IMPORT-HOU01'
        Get-EmhCode -Address 'someone@example.com' -Mailboxes $Data.Mailboxes | Should -BeNullOrEmpty
        Get-EmhCode -Address '' -Mailboxes $Data.Mailboxes | Should -BeNullOrEmpty
    }
}

Describe 'the module pin' {
    It 'refuses another PowerShell, a missing module, another version and another hash' {
        $pins = @{ PowerShell = '99.0'; ExchangeOnlineManagement = @{ Version = '3.11.1'; ManifestSha256 = 'aa' } }
        { Assert-EmhModule -Pins $pins } | Should -Throw '*PowerShell 99.0*'
        $pins.PowerShell = '7.6'
        Mock -ModuleName EmhExchange Get-Module { $null }
        { Assert-EmhModule -Pins $pins } | Should -Throw '*must be loaded*'
        Mock -ModuleName EmhExchange Get-Module { [pscustomobject]@{ Version = [version]'3.10.0'; Path = '/m/ExchangeOnlineManagement.psm1' } }
        { Assert-EmhModule -Pins $pins } | Should -Throw '*must be loaded*'
        Mock -ModuleName EmhExchange Get-Module { [pscustomobject]@{ Version = [version]'3.11.1'; Path = '/m/ExchangeOnlineManagement.psm1' } }
        Mock -ModuleName EmhExchange Get-FileHash { [pscustomobject]@{ Hash = 'BB' } }
        { Assert-EmhModule -Pins $pins } | Should -Throw '*pinned hash*'
        Mock -ModuleName EmhExchange Get-FileHash { [pscustomobject]@{ Hash = 'AA' } }
        { Assert-EmhModule -Pins $pins } | Should -Not -Throw
        Should -Invoke -ModuleName EmhExchange Get-FileHash -ParameterFilter { $LiteralPath -eq '/m/ExchangeOnlineManagement.psd1' }
    }
}

Describe 'RBAC for Applications (T3)' {
    BeforeEach {
        Mock -ModuleName EmhExchange Get-ServicePrincipal { $null }
        Mock -ModuleName EmhExchange Get-ManagementScope { $null }
        Mock -ModuleName EmhExchange Get-ManagementRoleAssignment { $null }
        Mock -ModuleName EmhExchange New-ServicePrincipal { }
        Mock -ModuleName EmhExchange New-ManagementScope { }
        Mock -ModuleName EmhExchange New-ManagementRoleAssignment { }
    }

    It 'creates the pointer, the scope over the pilot group and one assignment per role' {
        $steps = Set-EmhRbacForApplication -App $Data.App -PilotGroup $Data.PilotGroup -Confirm:$false
        $steps.Step | Should -Be @('service_principal', 'scope', 'role_assignment')
        Should -Invoke -ModuleName EmhExchange New-ManagementScope -Times 1 -ParameterFilter {
            $RecipientRestrictionFilter -eq "MemberOfGroup -eq '$($Data.PilotGroup)'"
        }
        Should -Invoke -ModuleName EmhExchange New-ManagementRoleAssignment -Times 1 -ParameterFilter {
            $Role -eq 'Application Mail.Read' -and $CustomResourceScope -eq 'EMH pilot mailboxes'
        }
    }

    It 'changes nothing under -WhatIf, nor what exists for the pilot' {
        Set-EmhRbacForApplication -App $Data.App -PilotGroup $Data.PilotGroup -WhatIf | Should -BeNullOrEmpty
        Mock -ModuleName EmhExchange Get-ServicePrincipal { 'exists' }
        Mock -ModuleName EmhExchange Get-ManagementScope { [pscustomobject]@{ RecipientFilter = "MemberOfGroup -eq '$($Data.PilotGroup)'" } }
        Mock -ModuleName EmhExchange Get-ManagementRoleAssignment { [pscustomobject]@{ CustomResourceScope = 'EMH pilot mailboxes' } }
        Set-EmhRbacForApplication -App $Data.App -PilotGroup $Data.PilotGroup -Roles 'Application Mail.Read', 'Application Mail.ReadWrite' -Confirm:$false |
            Should -BeNullOrEmpty
        Should -Invoke -ModuleName EmhExchange New-ServicePrincipal -Times 0
        Should -Invoke -ModuleName EmhExchange New-ManagementScope -Times 0
        Should -Invoke -ModuleName EmhExchange New-ManagementRoleAssignment -Times 0
    }

    It 'stops before writing when a scope of that name has another filter (G-F64)' {
        Mock -ModuleName EmhExchange Get-ManagementScope { [pscustomobject]@{ RecipientFilter = "RecipientTypeDetails -eq 'SharedMailbox'" } }
        { Set-EmhRbacForApplication -App $Data.App -PilotGroup $Data.PilotGroup -Confirm:$false } | Should -Throw '*another filter*'
        Should -Invoke -ModuleName EmhExchange New-ServicePrincipal -Times 0
        Should -Invoke -ModuleName EmhExchange New-ManagementRoleAssignment -Times 0
    }

    It 'stops before writing when the role is assigned with another scope, and wants the group by its DN' {
        Mock -ModuleName EmhExchange Get-ManagementRoleAssignment { [pscustomobject]@{ CustomResourceScope = $null } }
        { Set-EmhRbacForApplication -App $Data.App -PilotGroup $Data.PilotGroup -Confirm:$false } | Should -Throw '*another scope*'
        Should -Invoke -ModuleName EmhExchange New-ManagementScope -Times 0
        { Set-EmhRbacForApplication -App $Data.App -PilotGroup 'EMH-Pilot-HOU01' -WhatIf } | Should -Throw '*PilotGroup*'
    }

    It 'passes when the pilot is in scope and the control is not, and fails otherwise' {
        Mock -ModuleName EmhExchange Test-ServicePrincipalAuthorization {
            [pscustomobject]@{ RoleName = 'Application Mail.Read'; InScope = ($Resource -eq '7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c') }
        }
        $results = Test-EmhRbacForApplication -App $Data.App -Mailboxes $Data.Mailboxes -Control $Data.Control -FailOnError
        $results.Pass | Should -Be @($true, $true)
        $results.Code | Should -Be @('OCEAN-IMPORT-HOU01', 'CONTROL-HOU01')
        Mock -ModuleName EmhExchange Test-ServicePrincipalAuthorization { [pscustomobject]@{ RoleName = 'Application Mail.Read'; InScope = $true } }
        { Test-EmhRbacForApplication -App $Data.App -Mailboxes $Data.Mailboxes -Control $Data.Control -FailOnError } | Should -Throw '*T3*'
        (Test-EmhRbacForApplication -App $Data.App -Mailboxes $Data.Mailboxes -Control $Data.Control).Pass | Should -Be @($true, $false)
    }
}

Describe 'edge rules in test mode (Design 2.1)' {
    It 'creates the three rules in Audit mode only, and leaves an existing rule alone' {
        Mock -ModuleName EmhExchange Get-TransportRule { if ($Identity -eq 'EMH edge: bulk') { 'exists' } }
        Mock -ModuleName EmhExchange New-TransportRule { }
        $made = Set-EmhEdgeRule -Owner 'MODEL desk lead' -Approval 'CHG-MODEL-1' -TestUntil ([datetime]'2027-01-31')
        $made.Rule | Should -Be @('EMH edge: auto-reply', 'EMH edge: read receipt')
        Should -Invoke -ModuleName EmhExchange New-TransportRule -Times 2 -Exactly -ParameterFilter {
            $Mode -eq 'Audit' -and $SetHeaderName -eq 'X-EMH-Edge' -and $Comments -like '*CHG-MODEL-1*2027-01-31*'
        }
        Should -Invoke -ModuleName EmhExchange New-TransportRule -Times 0 -ParameterFilter { $Mode -ne 'Audit' }
        Set-EmhEdgeRule -Owner 'o' -Approval 'a' -TestUntil ([datetime]'2027-01-31') -WhatIf | Should -BeNullOrEmpty
    }
}

Describe 'inventories by code' {
    It 'reads the pilot mailboxes without an address' {
        Mock -ModuleName EmhExchange Get-EXOMailbox {
            [pscustomobject]@{
                RecipientTypeDetails = 'SharedMailbox'; ArchiveStatus = 'Active'; AutoExpandingArchiveEnabled = $true
                RetentionPolicy = 'Default MRM Policy'; RetentionHoldEnabled = $false; LitigationHoldEnabled = $false
                MessageCopyForSentAsEnabled = $true; MessageCopyForSendOnBehalfEnabled = $false
                PrimarySmtpAddress = 'ocean.import.hou01@kinward-model.example.org'
            }
        }
        $row = Get-EmhMailboxInventory -Mailboxes $Data.Mailboxes
        $row.Code | Should -Be 'OCEAN-IMPORT-HOU01'
        ($row | ConvertTo-Json) | Should -Not -Match '@'
        $row.SendOnBehalfCopy | Should -BeFalse
    }

    It 'sets the sent-item copies and reads them back (T2)' {
        Mock -ModuleName EmhExchange Set-Mailbox { }
        Mock -ModuleName EmhExchange Get-Mailbox { [pscustomobject]@{ MessageCopyForSentAsEnabled = $true; MessageCopyForSendOnBehalfEnabled = $true } }
        $row = Set-EmhSharedMailboxStandard -Mailboxes $Data.Mailboxes
        ($row.SentAsCopy -and $row.SendOnBehalfCopy) | Should -BeTrue
        Should -Invoke -ModuleName EmhExchange Set-Mailbox -Times 1 -ParameterFilter { $MessageCopyForSentAsEnabled -and $MessageCopyForSendOnBehalfEnabled }
        Set-EmhSharedMailboxStandard -Mailboxes $Data.Mailboxes -WhatIf | Out-Null
        Should -Invoke -ModuleName EmhExchange Set-Mailbox -Times 1 -Exactly
    }

    It 'counts EWS in the tenant and reads each pilot mailbox' {
        Mock -ModuleName EmhExchange Get-OrganizationConfig { [pscustomobject]@{ EwsEnabled = $null } }
        Mock -ModuleName EmhExchange Get-CASMailbox {
            if ($ResultSize) { @([pscustomobject]@{ EwsEnabled = $true }, [pscustomobject]@{ EwsEnabled = $false }, [pscustomobject]@{ EwsEnabled = $null }) }
            else { [pscustomobject]@{ EwsEnabled = $false } }
        }
        $ews = Get-EmhEwsInventory -Mailboxes $Data.Mailboxes
        @($ews.MailboxesEwsOn, $ews.MailboxesEwsOff, $ews.MailboxesEwsDefault) | Should -Be @(1, 1, 1)
        $ews.Pilot[0].Code | Should -Be 'OCEAN-IMPORT-HOU01'
        $ews.Pilot[0].EwsEnabled | Should -BeFalse
    }
}

Describe 'message trace as counts (the baseline)' {
    It 'pages by the last recipient and time, keeps counts per code and drops every address' {
        $day = [datetime]::new(2026, 11, 20, 9, 0, 0, [System.DateTimeKind]::Utc)
        Mock -ModuleName EmhExchange Get-MessageTraceV2 {
            if (-not $StartingRecipientAddress) {
                @(
                    [pscustomobject]@{ RecipientAddress = 'ocean.import.hou01@kinward-model.example.org'; SenderAddress = 'carrier@example.com'; Received = $day; Status = 'Delivered' }
                    [pscustomobject]@{ RecipientAddress = 'carrier@example.com'; SenderAddress = 'ocean.import.hou01@kinward-model.example.org'; Received = $day; Status = 'Delivered' }
                )
            } else {
                @([pscustomobject]@{ RecipientAddress = 'ocean.import.hou01@kinward-model.example.org'; SenderAddress = 'x@example.com'; Received = $day; Status = 'FilteredAsSpam' })
            }
        }
        $rows = Get-EmhTraceAggregate -Mailboxes $Data.Mailboxes -Start ([datetime]'2026-11-20') -End ([datetime]'2026-11-25') -PageSize 2
        ($rows | ConvertTo-Json) | Should -Not -Match '@'
        ($rows | ForEach-Object { "$($_.Code)|$($_.Day)|$($_.Direction)|$($_.Status)|$($_.Count)" }) | Should -Be @(
            'OCEAN-IMPORT-HOU01|2026-11-20|received|Delivered|1',
            'OCEAN-IMPORT-HOU01|2026-11-20|received|FilteredAsSpam|1',
            'OCEAN-IMPORT-HOU01|2026-11-20|sent|Delivered|1'
        )
        Should -Invoke -ModuleName EmhExchange Get-MessageTraceV2 -Times 1 -Exactly -ParameterFilter { $StartingRecipientAddress -eq 'carrier@example.com' }
        { Get-EmhTraceAggregate -Mailboxes $Data.Mailboxes -Start ([datetime]'2026-01-01') -End ([datetime]'2026-11-25') } | Should -Throw '*90 days*'
    }

    It 'queries at most ten days at a time' {
        Mock -ModuleName EmhExchange Get-MessageTraceV2 { @() }
        Get-EmhTraceAggregate -Mailboxes $Data.Mailboxes -Start ([datetime]'2026-10-01') -End ([datetime]'2026-10-25') | Should -BeNullOrEmpty
        Should -Invoke -ModuleName EmhExchange Get-MessageTraceV2 -Times 3 -Exactly
        Should -Invoke -ModuleName EmhExchange Get-MessageTraceV2 -Times 0 -ParameterFilter { ($EndDate - $StartDate).TotalDays -gt 10 }
    }

    It 'stops a trace that never ends' {
        Mock -ModuleName EmhExchange Get-MessageTraceV2 { @([pscustomobject]@{ RecipientAddress = 'r@example.com'; SenderAddress = 's@example.com'; Received = [datetime]'2026-11-20'; Status = 'Delivered' }) }
        { Get-EmhTraceAggregate -Mailboxes $Data.Mailboxes -Start ([datetime]'2026-11-20') -End ([datetime]'2026-11-21') -PageSize 1 } | Should -Throw '*1,000 pages*'
    }
}

Describe 'the archive rule in MRM (Design 2B.6)' {
    BeforeEach {
        Mock -ModuleName EmhExchange Get-RetentionPolicyTag { $null }
        Mock -ModuleName EmhExchange Get-RetentionPolicy { $null }
        Mock -ModuleName EmhExchange New-RetentionPolicyTag { }
        Mock -ModuleName EmhExchange New-RetentionPolicy { }
        Mock -ModuleName EmhExchange Set-Mailbox { }
    }

    It 'makes a new policy with one archive tag and assigns it per mailbox' {
        $rows = Set-EmhMrmPolicy -Mailboxes $Data.Mailboxes -AgeLimitDays 1095 -Confirm:$false
        $rows.RetentionPolicy | Should -Be 'EMH pilot archive'
        Should -Invoke -ModuleName EmhExchange New-RetentionPolicyTag -Times 1 -ParameterFilter {
            $RetentionAction -eq 'MoveToArchive' -and $AgeLimitForRetention -eq 1095 -and $Type -eq 'All'
        }
        Should -Invoke -ModuleName EmhExchange New-RetentionPolicy -Times 1 -ParameterFilter { $RetentionPolicyTagLinks -eq 'EMH archive after 1095 days' }
    }

    It 'refuses a tag under 730 days without eDocs and the count, and never touches the Default MRM Policy' {
        { Set-EmhMrmPolicy -Mailboxes $Data.Mailboxes -AgeLimitDays 365 -Confirm:$false } | Should -Throw '*730 days*'
        { Set-EmhMrmPolicy -Mailboxes $Data.Mailboxes -AgeLimitDays 365 -EdocsHoldsTheRecord -Confirm:$false } | Should -Throw '*730 days*'
        Set-EmhMrmPolicy -Mailboxes $Data.Mailboxes -AgeLimitDays 365 -EdocsHoldsTheRecord -CountedItems 4200 -Confirm:$false | Should -Not -BeNullOrEmpty
        { Set-EmhMrmPolicy -Mailboxes $Data.Mailboxes -AgeLimitDays 1095 -PolicyName 'Default MRM Policy' -Confirm:$false } | Should -Throw '*never changed*'
    }

    It 'changes nothing under -WhatIf' {
        Set-EmhMrmPolicy -Mailboxes $Data.Mailboxes -AgeLimitDays 1095 -WhatIf | Should -BeNullOrEmpty
        Should -Invoke -ModuleName EmhExchange New-RetentionPolicyTag -Times 0
        Should -Invoke -ModuleName EmhExchange Set-Mailbox -Times 0
    }
}

Describe 'PSTs in new Outlook (F50)' {
    It 'sets OutlookDataFile and assigns the policy to the clerks without naming them' {
        Mock -ModuleName EmhExchange Get-OwaMailboxPolicy { $null }
        Mock -ModuleName EmhExchange New-OwaMailboxPolicy { }
        Mock -ModuleName EmhExchange Set-OwaMailboxPolicy { }
        Mock -ModuleName EmhExchange Set-CASMailbox { }
        $row = Set-EmhOwaMailboxPolicy -Clerks $Data.Clerks
        ($row.Policy, $row.OutlookDataFile, $row.Assigned) | Should -Be @('EMH pilot clerks', 'Deny', 1)
        ($row | ConvertTo-Json) | Should -Not -Match '@'
        Should -Invoke -ModuleName EmhExchange Set-OwaMailboxPolicy -Times 1 -ParameterFilter { $OutlookDataFile -eq 'Deny' }
        Mock -ModuleName EmhExchange Get-OwaMailboxPolicy { 'exists' }
        (Set-EmhOwaMailboxPolicy -Clerks $Data.Clerks -WhatIf).Assigned | Should -Be 0
        Should -Invoke -ModuleName EmhExchange New-OwaMailboxPolicy -Times 1 -Exactly
    }
}

Describe 'the module itself' {
    It 'removes, disables and deletes nothing' {
        $Source | Should -Not -Match '(?m)\b(Remove|Disable|Clear|Stop)-[A-Z]'
        $Source | Should -Not -Match '(?i)-Mode\s+Enforce'
        $Source | Should -Not -Match '(?i)Start-Transcript'
    }

    It 'lets every changing function show what it would do' {
        foreach ($name in (Get-Command -Module EmhExchange | Where-Object { $_.Verb -in 'Set', 'New' }).Name) {
            (Get-Command $name).Parameters.ContainsKey('WhatIf') | Should -BeTrue -Because $name
        }
    }
}
