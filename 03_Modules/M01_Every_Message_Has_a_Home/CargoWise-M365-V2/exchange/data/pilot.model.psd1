# MODEL data for the Exchange scripts (RFC 2606, invented IDs). IT replaces it with Kinward Freight's values; the business code
# is the key, the address is an attribute (Design 2.2). Outputs carry the code, never the address.
@{
    Mailboxes = @{
        'OCEAN-IMPORT-HOU01' = @{ Address = 'ocean.import.hou01@kinward-model.example.org'; ObjectId = '7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c' }
    }
    # A mailbox outside the pilot: the deny half of the RBAC test (T3)
    Control = @{
        'CONTROL-HOU01' = @{ Address = 'control.hou01@kinward-model.example.org'; ObjectId = '11111111-2222-4333-8444-555555555555' }
    }
    # Clerk mailboxes that use new Outlook: the OWA mailbox policy blocks PST files there (Design 4.3, F50)
    Clerks = @('john.doe@kinward-model.example.org')
    PilotGroup = 'CN=EMH-Pilot-HOU01,OU=MODEL,DC=kinward-model,DC=example,DC=org'
    App = @{ AppId = '22222222-3333-4444-8555-666666666666'; ObjectId = '33333333-4444-4555-8666-777777777777'; DisplayName = 'EMH V2 runtime (MODEL)' }
}
