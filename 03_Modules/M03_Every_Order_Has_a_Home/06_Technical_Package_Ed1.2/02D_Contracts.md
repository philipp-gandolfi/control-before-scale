# Every Order Has a Home: Technical Design, Appendix D · Contracts

*Deliverable 02D · Edition 1.2 · Nov. 30, 2026 · Gandolfi Insight*

Eight JSON Schema contracts (Draft 2020-12) are the language-neutral part of the package. They sit in `07_Reference_Implementation/src/eoh/contracts/schemas/`; this appendix prints each one with an example produced by the replay of EO-MODEL-0241, so the examples cannot drift from the rules. Every time is UTC with a literal `Z`. Every object refuses unknown properties. Identifiers use the reserved domain `example.com`. All values are MODEL.

| Contract | Purpose |
|---|---|
| `receipt.v1` | One inbound order message and what intake did with it. The example is the email copy of PO-MODEL-4711 (step M03). |
| `order.v1` | The authoritative order record at the end of the model order (after step M28). |
| `carrier-evidence.v1` | One normalized carrier fact. The example is the first S1 load event (step M10). |
| `feed-health.v1` | Liveness of one carrier connection, apart from any shipment. The example is the state after step M28. |
| `work-item.v1` | One exception in Kinward Freight's existing queue. The example is the S2 loading item (steps M18 to M20). |
| `customer-view.v1` | What one principal may see. The example is the billing contact's view after step M28. |
| `carrier-profile.v1` | The pinned profile of one carrier connection. MODEL values; Kinward Freight approves real ones at A0. |
| `acceptance-record.v1` | One dated observation in Kinward Freight's environment. A MODEL environment never passes. |

## receipt.v1

One inbound order message and what intake did with it. The example is the email copy of PO-MODEL-4711 (step M03).

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/receipt.v1.json",
  "title": "Receipt",
  "description": "One inbound order message and what intake did with it. Message IDs are transport keys only.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "channel",
    "transport_key",
    "received_at",
    "sender",
    "customer_order_id",
    "disposition",
    "order_ref",
    "facts"
  ],
  "properties": {
    "contract": {
      "const": "receipt.v1"
    },
    "channel": {
      "enum": [
        "portal",
        "edi",
        "email"
      ]
    },
    "transport_key": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "received_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "sender": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "customer_order_id": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "disposition": {
      "enum": [
        "new_order",
        "clarification",
        "duplicate",
        "duplicate_of_amendment",
        "amendment_proposed",
        "unresolved",
        "retry"
      ]
    },
    "order_ref": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "facts": {
      "oneOf": [
        {
          "$ref": "#/$defs/facts"
        },
        {
          "type": "null"
        }
      ]
    }
  },
  "$defs": {
    "facts": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "quote_id",
        "quote_edition",
        "origin",
        "destination",
        "delivery_to",
        "lines"
      ],
      "properties": {
        "quote_id": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        },
        "quote_edition": {
          "oneOf": [
            {
              "type": "integer",
              "minimum": 1
            },
            {
              "type": "null"
            }
          ]
        },
        "origin": {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        "destination": {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        "delivery_to": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "lines": {
          "type": "array",
          "minItems": 1,
          "items": {
            "$ref": "#/$defs/line"
          }
        }
      }
    },
    "line": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "line_no",
        "containers",
        "equipment",
        "ready_date",
        "pickup"
      ],
      "properties": {
        "line_no": {
          "type": "integer",
          "minimum": 1
        },
        "containers": {
          "type": "integer",
          "minimum": 1
        },
        "equipment": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "ready_date": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
        },
        "pickup": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        }
      }
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "receipt.v1",
  "channel": "email",
  "transport_key": "<po-4711.20261203.0811@alder-reach.example>",
  "received_at": "2026-12-03T14:11:00Z",
  "sender": "orders@alder-reach.example",
  "customer_order_id": "po-model-4711",
  "disposition": "duplicate",
  "order_ref": "EO-MODEL-0241",
  "facts": {
    "quote_id": "Q-MODEL-1044",
    "quote_edition": 2,
    "origin": "DEHAM",
    "destination": "USHOU",
    "delivery_to": "MODEL-DOOR-HOU-77",
    "lines": [
      {
        "line_no": 1,
        "containers": 2,
        "equipment": "40HC",
        "ready_date": "2026-12-07",
        "pickup": "MODEL-PICKUP-DE-1"
      },
      {
        "line_no": 2,
        "containers": 1,
        "equipment": "40HC",
        "ready_date": "2026-12-09",
        "pickup": "MODEL-PICKUP-DE-2"
      }
    ]
  }
}
```

## order.v1

The authoritative order record at the end of the model order (after step M28).

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/order.v1.json",
  "title": "Order record",
  "description": "The authoritative order record: identity, effective facts, receipts, shipments, changes and documents.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "order_ref",
    "key",
    "status",
    "received_at",
    "visible_from",
    "clarification",
    "quote",
    "owner",
    "deputy",
    "effective_facts",
    "facts_versions",
    "receipts",
    "shipments",
    "amendments",
    "documents"
  ],
  "properties": {
    "contract": {
      "const": "order.v1"
    },
    "order_ref": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "key": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "org_id",
        "namespace",
        "customer_order_id"
      ],
      "properties": {
        "org_id": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "namespace": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "customer_order_id": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        }
      }
    },
    "status": {
      "enum": [
        "received",
        "in_clarification",
        "accepted"
      ]
    },
    "received_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "visible_from": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    },
    "clarification": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "quote": {
      "oneOf": [
        {
          "type": "null"
        },
        {
          "type": "object",
          "additionalProperties": false,
          "required": [
            "quote_id",
            "edition"
          ],
          "properties": {
            "quote_id": {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            "edition": {
              "type": "integer",
              "minimum": 1
            }
          }
        }
      ]
    },
    "owner": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "deputy": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "effective_facts": {
      "$ref": "#/$defs/facts"
    },
    "facts_versions": {
      "type": "integer",
      "minimum": 1
    },
    "receipts": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "channel",
          "transport_key",
          "received_at",
          "disposition"
        ],
        "properties": {
          "channel": {
            "enum": [
              "portal",
              "edi",
              "email"
            ]
          },
          "transport_key": {
            "type": "string",
            "pattern": "^[ -~]{1,80}$",
            "description": "Printable ASCII reference"
          },
          "received_at": {
            "type": "string",
            "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
            "description": "UTC time with a literal Z. Local display happens in the customer surface."
          },
          "disposition": {
            "enum": [
              "new_order",
              "duplicate",
              "duplicate_of_amendment",
              "amendment_proposed"
            ]
          }
        }
      }
    },
    "shipments": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/shipment"
      }
    },
    "amendments": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/amendment"
      }
    },
    "documents": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/document"
      }
    }
  },
  "$defs": {
    "facts": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "quote_id",
        "quote_edition",
        "origin",
        "destination",
        "delivery_to",
        "lines"
      ],
      "properties": {
        "quote_id": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        },
        "quote_edition": {
          "oneOf": [
            {
              "type": "integer",
              "minimum": 1
            },
            {
              "type": "null"
            }
          ]
        },
        "origin": {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        "destination": {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        "delivery_to": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "lines": {
          "type": "array",
          "minItems": 1,
          "items": {
            "$ref": "#/$defs/line"
          }
        }
      }
    },
    "line": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "line_no",
        "containers",
        "equipment",
        "ready_date",
        "pickup"
      ],
      "properties": {
        "line_no": {
          "type": "integer",
          "minimum": 1
        },
        "containers": {
          "type": "integer",
          "minimum": 1
        },
        "equipment": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "ready_date": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
        },
        "pickup": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        }
      }
    },
    "shipment": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "ref",
        "line_no",
        "containers",
        "load_port",
        "discharge_port",
        "booking",
        "carrier",
        "carrier_booking_ref",
        "planned_departure",
        "confirmation_event",
        "change_accepted_at",
        "cancelled_at",
        "milestones",
        "eta",
        "eta_in_review"
      ],
      "properties": {
        "ref": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "line_no": {
          "type": "integer",
          "minimum": 1
        },
        "containers": {
          "type": "integer",
          "minimum": 1
        },
        "load_port": {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        "discharge_port": {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        "booking": {
          "enum": [
            "none",
            "requested",
            "confirmed",
            "change_pending"
          ]
        },
        "carrier": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        },
        "carrier_booking_ref": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        },
        "planned_departure": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
              "description": "UTC time with a literal Z. Local display happens in the customer surface."
            },
            {
              "type": "null"
            }
          ]
        },
        "confirmation_event": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        },
        "change_accepted_at": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
              "description": "UTC time with a literal Z. Local display happens in the customer surface."
            },
            {
              "type": "null"
            }
          ]
        },
        "cancelled_at": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
              "description": "UTC time with a literal Z. Local display happens in the customer surface."
            },
            {
              "type": "null"
            }
          ]
        },
        "milestones": {
          "type": "object",
          "additionalProperties": false,
          "patternProperties": {
            "^(loaded|departed|arrived|discharged|gated_out|delivered)$": {
              "type": "string",
              "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
              "description": "UTC time with a literal Z. Local display happens in the customer surface."
            }
          }
        },
        "eta": {
          "oneOf": [
            {
              "type": "null"
            },
            {
              "type": "object",
              "additionalProperties": false,
              "required": [
                "eta",
                "created_time",
                "source"
              ],
              "properties": {
                "eta": {
                  "type": "string",
                  "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
                  "description": "UTC time with a literal Z. Local display happens in the customer surface."
                },
                "created_time": {
                  "type": "string",
                  "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
                  "description": "UTC time with a literal Z. Local display happens in the customer surface."
                },
                "source": {
                  "type": "string",
                  "pattern": "^[ -~]{1,80}$",
                  "description": "Printable ASCII reference"
                }
              }
            }
          ]
        },
        "eta_in_review": {
          "type": "boolean"
        }
      }
    },
    "document": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "doc_id",
        "kind",
        "version",
        "state",
        "shipment_ref"
      ],
      "properties": {
        "doc_id": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "kind": {
          "enum": [
            "quote",
            "pod",
            "invoice"
          ]
        },
        "version": {
          "type": "integer",
          "minimum": 1
        },
        "state": {
          "enum": [
            "draft",
            "released"
          ]
        },
        "shipment_ref": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        }
      }
    },
    "amendment": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "amendment_id",
        "status",
        "channel",
        "proposed_at",
        "needs_verification",
        "decided_at",
        "decided_by"
      ],
      "properties": {
        "amendment_id": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "status": {
          "enum": [
            "proposed",
            "accepted",
            "declined"
          ]
        },
        "channel": {
          "enum": [
            "portal",
            "edi",
            "email"
          ]
        },
        "proposed_at": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        "needs_verification": {
          "type": "boolean"
        },
        "decided_at": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
              "description": "UTC time with a literal Z. Local display happens in the customer surface."
            },
            {
              "type": "null"
            }
          ]
        },
        "decided_by": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[ -~]{1,80}$",
              "description": "Printable ASCII reference"
            },
            {
              "type": "null"
            }
          ]
        }
      }
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "order.v1",
  "order_ref": "EO-MODEL-0241",
  "key": {
    "org_id": "MODEL-ORG-A",
    "namespace": "PO",
    "customer_order_id": "PO-MODEL-4711"
  },
  "status": "accepted",
  "received_at": "2026-12-03T14:03:00Z",
  "visible_from": "2026-12-03T14:08:00Z",
  "clarification": null,
  "quote": {
    "quote_id": "Q-MODEL-1044",
    "edition": 2
  },
  "owner": "HOU-OCN-01 (MODEL)",
  "deputy": "HOU-OCN-02 (MODEL)",
  "effective_facts": {
    "quote_id": "Q-MODEL-1044",
    "quote_edition": 2,
    "origin": "DEHAM",
    "destination": "USHOU",
    "delivery_to": "MODEL-DOOR-HOU-77",
    "lines": [
      {
        "line_no": 1,
        "containers": 2,
        "equipment": "40HC",
        "ready_date": "2026-12-07",
        "pickup": "MODEL-PICKUP-DE-1"
      },
      {
        "line_no": 2,
        "containers": 1,
        "equipment": "40HC",
        "ready_date": "2026-12-09",
        "pickup": "MODEL-PICKUP-DE-2"
      }
    ]
  },
  "facts_versions": 1,
  "receipts": [
    {
      "channel": "edi",
      "transport_key": "ISA-000000101",
      "received_at": "2026-12-03T14:03:00Z",
      "disposition": "new_order"
    },
    {
      "channel": "email",
      "transport_key": "<po-4711.20261203.0811@alder-reach.example>",
      "received_at": "2026-12-03T14:11:00Z",
      "disposition": "duplicate"
    },
    {
      "channel": "edi",
      "transport_key": "ISA-000000177",
      "received_at": "2026-12-07T15:00:00Z",
      "disposition": "amendment_proposed"
    }
  ],
  "shipments": [
    {
      "ref": "S1",
      "line_no": 1,
      "containers": 2,
      "load_port": "DEHAM",
      "discharge_port": "USHOU",
      "booking": "confirmed",
      "carrier": "MODEL-CARRIER",
      "carrier_booking_ref": "CBR-MODEL-01",
      "planned_departure": "2026-12-10T20:00:00Z",
      "confirmation_event": "MODEL-CARRIER:MODEL-EV-0001",
      "change_accepted_at": null,
      "cancelled_at": null,
      "milestones": {
        "loaded": "2026-12-10T11:38:00Z",
        "arrived": "2027-01-04T18:40:00Z",
        "discharged": "2027-01-05T14:25:00Z",
        "gated_out": "2027-01-05T16:35:00Z",
        "delivered": "2027-01-06T18:00:00Z"
      },
      "eta": {
        "eta": "2027-01-04T14:00:00Z",
        "created_time": "2026-12-12T12:50:00Z",
        "source": "MODEL-CARRIER:MODEL-EV-0006"
      },
      "eta_in_review": false
    },
    {
      "ref": "S2",
      "line_no": 2,
      "containers": 1,
      "load_port": "DEHAM",
      "discharge_port": "USHOU",
      "booking": "confirmed",
      "carrier": "MODEL-CARRIER",
      "carrier_booking_ref": "CBR-MODEL-02",
      "planned_departure": "2026-12-12T18:00:00Z",
      "confirmation_event": "MODEL-CARRIER:MODEL-EV-0002",
      "change_accepted_at": null,
      "cancelled_at": null,
      "milestones": {
        "loaded": "2026-12-13T19:40:00Z",
        "arrived": "2027-01-05T21:30:00Z",
        "delivered": "2027-01-08T14:00:00Z"
      },
      "eta": {
        "eta": "2027-01-05T16:00:00Z",
        "created_time": "2026-12-13T20:05:00Z",
        "source": "MODEL-CARRIER:MODEL-EV-0009"
      },
      "eta_in_review": false
    }
  ],
  "amendments": [
    {
      "amendment_id": "EO-MODEL-0241-A1",
      "status": "declined",
      "channel": "edi",
      "proposed_at": "2026-12-07T15:00:00Z",
      "needs_verification": false,
      "decided_at": "2026-12-07T19:00:00Z",
      "decided_by": "HOU-OCN-01 (MODEL)"
    }
  ],
  "documents": [
    {
      "doc_id": "INV-MODEL-0241-1",
      "kind": "invoice",
      "version": 1,
      "state": "released",
      "shipment_ref": null
    },
    {
      "doc_id": "POD-MODEL-0241-S1",
      "kind": "pod",
      "version": 1,
      "state": "released",
      "shipment_ref": "S1"
    },
    {
      "doc_id": "POD-MODEL-0241-S2",
      "kind": "pod",
      "version": 1,
      "state": "released",
      "shipment_ref": "S2"
    },
    {
      "doc_id": "Q-MODEL-1044-E2",
      "kind": "quote",
      "version": 2,
      "state": "released",
      "shipment_ref": null
    }
  ]
}
```

## carrier-evidence.v1

One normalized carrier fact. The example is the first S1 load event (step M10).

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/carrier-evidence.v1.json",
  "title": "Carrier evidence",
  "description": "One normalized carrier fact. Publisher identity and the three times stay separate.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "publisher",
    "event_id",
    "kind",
    "classifier",
    "event_time",
    "created_time",
    "received_at",
    "carrier_booking_ref",
    "location",
    "equipment_refs",
    "source_format"
  ],
  "properties": {
    "contract": {
      "const": "carrier-evidence.v1"
    },
    "publisher": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "event_id": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "kind": {
      "enum": [
        "booking_confirmed",
        "departure",
        "arrival",
        "loaded",
        "discharged",
        "gated_out"
      ]
    },
    "classifier": {
      "enum": [
        "ACT",
        "EST",
        "PLN",
        "REQ"
      ]
    },
    "event_time": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "created_time": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    },
    "received_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "carrier_booking_ref": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "location": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[A-Z]{2}[A-Z2-9]{3}$",
          "description": "UN/LOCODE after the approved alias list"
        },
        {
          "type": "null"
        }
      ]
    },
    "equipment_refs": {
      "type": "array",
      "items": {
        "type": "string",
        "pattern": "^[A-Z]{3}[UJZ][0-9]{7}$"
      }
    },
    "source_format": {
      "enum": [
        "DCSA-TNT-2.2.0",
        "DCSA-TNT-3.0.0",
        "EDI-IFTSTA",
        "EDI-IFTMBC",
        "X12-315",
        "X12-301",
        "CARGOWISE-NATIVE"
      ]
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "carrier-evidence.v1",
  "publisher": "MODEL-CARRIER",
  "event_id": "MODEL-EV-0003",
  "kind": "loaded",
  "classifier": "ACT",
  "event_time": "2026-12-10T11:30:00Z",
  "created_time": "2026-12-10T11:45:00Z",
  "received_at": "2026-12-10T13:00:00Z",
  "carrier_booking_ref": "CBR-MODEL-01",
  "location": "DEHAM",
  "equipment_refs": [
    "MDLU1000014"
  ],
  "source_format": "DCSA-TNT-2.2.0"
}
```

## feed-health.v1

Liveness of one carrier connection, apart from any shipment. The example is the state after step M28.

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/feed-health.v1.json",
  "title": "Feed health",
  "description": "Liveness of one carrier connection, tracked apart from any shipment.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "scope_id",
    "carrier",
    "failure_window_minutes",
    "last_success_at",
    "first_failure_at",
    "consecutive_failures",
    "incident_id",
    "checkpoint"
  ],
  "properties": {
    "contract": {
      "const": "feed-health.v1"
    },
    "scope_id": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "carrier": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "failure_window_minutes": {
      "type": "integer",
      "minimum": 1
    },
    "last_success_at": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    },
    "first_failure_at": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    },
    "consecutive_failures": {
      "type": "integer",
      "minimum": 0
    },
    "incident_id": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        {
          "type": "null"
        }
      ]
    },
    "checkpoint": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "feed-health.v1",
  "scope_id": "MODEL-CARRIER-TNT",
  "carrier": "MODEL-CARRIER",
  "failure_window_minutes": 240,
  "last_success_at": "2027-01-05T23:00:00Z",
  "first_failure_at": null,
  "consecutive_failures": 0,
  "incident_id": null,
  "checkpoint": "2027-01-05T23:00:00Z"
}
```

## work-item.v1

One exception in Kinward Freight's existing queue. The example is the S2 loading item (steps M18 to M20).

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/work-item.v1.json",
  "title": "Work item",
  "description": "One exception in the existing Kinward Freight work queue, with one accountable owner and a backup.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "item_id",
    "kind",
    "owner_role",
    "owner",
    "backup",
    "opened_at",
    "due_at",
    "refs",
    "reason",
    "next_action",
    "status",
    "closed_at",
    "closure"
  ],
  "properties": {
    "contract": {
      "const": "work-item.v1"
    },
    "item_id": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "kind": {
      "enum": [
        "intake",
        "master_data",
        "amendment",
        "missing_milestone",
        "evidence_review",
        "feed_incident",
        "invoice",
        "publication_hold"
      ]
    },
    "owner_role": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "owner": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "backup": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "opened_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "due_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "refs": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "pattern": "^[ -~]{1,80}$",
        "description": "Printable ASCII reference"
      }
    },
    "reason": {
      "type": "string",
      "maxLength": 2000
    },
    "next_action": {
      "type": "string",
      "maxLength": 2000
    },
    "status": {
      "enum": [
        "open",
        "closed"
      ]
    },
    "closed_at": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    },
    "closure": {
      "oneOf": [
        {
          "type": "string",
          "maxLength": 2000
        },
        {
          "type": "null"
        }
      ]
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "work-item.v1",
  "item_id": "WI-MODEL-0003",
  "kind": "missing_milestone",
  "owner_role": "shipment owner",
  "owner": "HOU-OCN-01 (MODEL)",
  "backup": "HOU-OCN-02 (MODEL)",
  "opened_at": "2026-12-13T15:00:00Z",
  "due_at": "2026-12-13T19:00:00Z",
  "refs": [
    "EO-MODEL-0241",
    "S2",
    "CBR-MODEL-02"
  ],
  "reason": "loaded expected by 2026-12-13T06:00:00Z; the feed answered at 2026-12-13T15:00:00Z without it",
  "next_action": "Verify the leg with the carrier, set the next customer update and record the disposition",
  "status": "closed",
  "closed_at": "2026-12-13T21:00:00Z",
  "closure": "evidence MODEL-CARRIER:MODEL-EV-0008 received"
}
```

## customer-view.v1

What one principal may see. The example is the billing contact's view after step M28.

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/customer-view.v1.json",
  "title": "Customer view",
  "description": "What one authorized principal may see of one order. Never contains internal owners' notes, drafts or other organizations.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "order_ref",
    "principal_id",
    "status",
    "headline",
    "received_at",
    "need",
    "change_in_review",
    "shipments",
    "documents",
    "rendered"
  ],
  "properties": {
    "contract": {
      "const": "customer-view.v1"
    },
    "order_ref": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "principal_id": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "status": {
      "enum": [
        "received",
        "in_clarification",
        "accepted"
      ]
    },
    "headline": {
      "type": "string",
      "maxLength": 2000
    },
    "received_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    },
    "need": {
      "oneOf": [
        {
          "type": "string",
          "maxLength": 2000
        },
        {
          "type": "null"
        }
      ]
    },
    "change_in_review": {
      "type": "boolean"
    },
    "shipments": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "ref",
          "stage",
          "eta",
          "eta_as_of",
          "pod",
          "next_update_by",
          "progress",
          "change_pending",
          "eta_review"
        ],
        "properties": {
          "ref": {
            "type": "string",
            "pattern": "^[ -~]{1,80}$",
            "description": "Printable ASCII reference"
          },
          "stage": {
            "enum": [
              "awaiting_booking",
              "awaiting_confirmation",
              "change_pending",
              "booked",
              "loaded",
              "departed",
              "arrived",
              "discharged",
              "gated_out",
              "delivered"
            ]
          },
          "eta": {
            "oneOf": [
              {
                "type": "string",
                "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
              },
              {
                "type": "null"
              }
            ]
          },
          "eta_as_of": {
            "oneOf": [
              {
                "type": "string",
                "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
              },
              {
                "type": "null"
              }
            ]
          },
          "pod": {
            "enum": [
              "none",
              "pending",
              "available"
            ]
          },
          "next_update_by": {
            "oneOf": [
              {
                "type": "string",
                "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
                "description": "UTC time with a literal Z. Local display happens in the customer surface."
              },
              {
                "type": "null"
              }
            ]
          },
          "progress": {
            "oneOf": [
              {
                "type": "string",
                "maxLength": 2000
              },
              {
                "type": "null"
              }
            ]
          },
          "change_pending": {
            "type": "boolean"
          },
          "eta_review": {
            "type": "boolean"
          }
        }
      }
    },
    "documents": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "doc_id",
          "kind",
          "version",
          "shipment_ref"
        ],
        "properties": {
          "doc_id": {
            "type": "string",
            "pattern": "^[ -~]{1,80}$",
            "description": "Printable ASCII reference"
          },
          "kind": {
            "enum": [
              "quote",
              "pod",
              "invoice"
            ]
          },
          "version": {
            "type": "integer",
            "minimum": 1
          },
          "shipment_ref": {
            "oneOf": [
              {
                "type": "string",
                "pattern": "^[ -~]{1,80}$",
                "description": "Printable ASCII reference"
              },
              {
                "type": "null"
              }
            ]
          }
        }
      }
    },
    "rendered": {
      "type": "string",
      "maxLength": 2000
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "customer-view.v1",
  "order_ref": "EO-MODEL-0241",
  "principal_id": "A-BILL",
  "status": "accepted",
  "headline": "Delivered",
  "received_at": "2026-12-03T14:03:00Z",
  "need": null,
  "change_in_review": false,
  "shipments": [
    {
      "ref": "S1",
      "stage": "delivered",
      "eta": null,
      "eta_as_of": null,
      "pod": "available",
      "next_update_by": null,
      "progress": null,
      "change_pending": false,
      "eta_review": false
    },
    {
      "ref": "S2",
      "stage": "delivered",
      "eta": null,
      "eta_as_of": null,
      "pod": "available",
      "next_update_by": null,
      "progress": null,
      "change_pending": false,
      "eta_review": false
    }
  ],
  "documents": [
    {
      "doc_id": "Q-MODEL-1044-E2",
      "kind": "quote",
      "version": 2,
      "shipment_ref": null
    },
    {
      "doc_id": "POD-MODEL-0241-S1",
      "kind": "pod",
      "version": 1,
      "shipment_ref": "S1"
    },
    {
      "doc_id": "POD-MODEL-0241-S2",
      "kind": "pod",
      "version": 1,
      "shipment_ref": "S2"
    },
    {
      "doc_id": "INV-MODEL-0241-1",
      "kind": "invoice",
      "version": 1,
      "shipment_ref": null
    }
  ],
  "rendered": "Delivered. S1: delivered, POD available. S2: delivered, POD available. Docs: quote ed. 2, POD S1, POD S2, invoice INV-MODEL-0241-1 v1."
}
```

## carrier-profile.v1

The pinned profile of one carrier connection. MODEL values; Kinward Freight approves real ones at A0.

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/carrier-profile.v1.json",
  "title": "Carrier profile",
  "description": "The pinned, approved profile of one carrier connection. Credentials never appear here.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "provider",
    "lane",
    "enterprise",
    "path",
    "interface",
    "booking_evidence",
    "event_classes",
    "delivery_mode",
    "failure_window_minutes",
    "reconciliation_times_local",
    "time_zone",
    "milestone_windows_hours",
    "secret_reference",
    "approved_by",
    "approved_at"
  ],
  "properties": {
    "contract": {
      "const": "carrier-profile.v1"
    },
    "provider": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "lane": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "enterprise": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "path": {
      "enum": [
        "cargowise-native",
        "approved-edi",
        "direct-provider"
      ]
    },
    "interface": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "name",
        "version",
        "revision"
      ],
      "properties": {
        "name": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "version": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        },
        "revision": {
          "type": "string",
          "pattern": "^[ -~]{1,80}$",
          "description": "Printable ASCII reference"
        }
      },
      "description": "The pinned interface, for example DCSA Track & Trace 2.2.0 and the carrier's profile revision"
    },
    "booking_evidence": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "pattern": "^[ -~]{1,80}$",
        "description": "Printable ASCII reference"
      }
    },
    "event_classes": {
      "type": "array",
      "minItems": 1,
      "items": {
        "enum": [
          "shipment",
          "transport",
          "equipment"
        ]
      }
    },
    "delivery_mode": {
      "enum": [
        "poll",
        "push",
        "edi"
      ]
    },
    "poll_minutes": {
      "type": "integer",
      "minimum": 1
    },
    "overlap_minutes": {
      "type": "integer",
      "minimum": 0
    },
    "failure_window_minutes": {
      "type": "integer",
      "minimum": 1
    },
    "reconciliation_times_local": {
      "type": "array",
      "minItems": 2,
      "maxItems": 2,
      "items": {
        "type": "string",
        "pattern": "^[0-2][0-9]:[0-5][0-9]$"
      }
    },
    "time_zone": {
      "type": "string",
      "pattern": "^[A-Za-z]+/[A-Za-z_]+$"
    },
    "milestone_windows_hours": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "loaded",
        "arrived"
      ],
      "properties": {
        "loaded": {
          "type": "integer",
          "minimum": 1
        },
        "arrived": {
          "type": "integer",
          "minimum": 1
        }
      }
    },
    "secret_reference": {
      "type": "string",
      "pattern": "^vault:[A-Za-z0-9/_-]+$",
      "description": "A pointer into Kinward Freight's secret store, never the secret"
    },
    "approved_by": {
      "type": "string",
      "pattern": "^[ -~]{1,80}$",
      "description": "Printable ASCII reference"
    },
    "approved_at": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
      "description": "UTC time with a literal Z. Local display happens in the customer surface."
    }
  }
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "carrier-profile.v1",
  "provider": "MODEL-CARRIER",
  "lane": "DEHAM-USHOU FCL",
  "enterprise": "MODEL-ENTERPRISE",
  "path": "direct-provider",
  "interface": {
    "name": "DCSA Track & Trace",
    "version": "2.2.0",
    "revision": "MODEL-profile-r1"
  },
  "booking_evidence": [
    "DCSA shipment event CONF/BKG"
  ],
  "event_classes": [
    "shipment",
    "transport",
    "equipment"
  ],
  "delivery_mode": "poll",
  "poll_minutes": 120,
  "overlap_minutes": 1440,
  "failure_window_minutes": 240,
  "reconciliation_times_local": [
    "09:00",
    "16:00"
  ],
  "time_zone": "America/Chicago",
  "milestone_windows_hours": {
    "loaded": 12,
    "arrived": 12
  },
  "secret_reference": "vault:kinward/carriers/model-carrier",
  "approved_by": "PILOT-01 (MODEL)",
  "approved_at": "2026-12-01T15:00:00Z"
}
```

## acceptance-record.v1

One dated observation in Kinward Freight's environment. A MODEL environment never passes.

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/kinward-model/eoh/acceptance-record.v1.json",
  "title": "Acceptance record",
  "description": "One dated observation in Kinward Freight's environment. A model row never passes.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract",
    "case",
    "gate",
    "must_pass",
    "status",
    "actual_result",
    "environment",
    "observed_at",
    "evidence_reference",
    "observer"
  ],
  "properties": {
    "contract": {
      "const": "acceptance-record.v1"
    },
    "case": {
      "type": "string",
      "pattern": "^(A0-[12]\\.[0-9]+|R[0-9]{2})$"
    },
    "gate": {
      "enum": [
        "A0",
        "G1"
      ]
    },
    "must_pass": {
      "type": "boolean"
    },
    "status": {
      "enum": [
        "OPEN",
        "PASS",
        "FAIL",
        "N/A"
      ]
    },
    "actual_result": {
      "type": "string",
      "maxLength": 2000
    },
    "environment": {
      "type": "string",
      "maxLength": 2000
    },
    "observed_at": {
      "oneOf": [
        {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
          "description": "UTC time with a literal Z. Local display happens in the customer surface."
        },
        {
          "type": "null"
        }
      ]
    },
    "evidence_reference": {
      "type": "string",
      "maxLength": 2000
    },
    "observer": {
      "type": "string",
      "maxLength": 2000
    }
  },
  "allOf": [
    {
      "if": {
        "properties": {
          "status": {
            "const": "PASS"
          }
        }
      },
      "then": {
        "properties": {
          "actual_result": {
            "minLength": 1
          },
          "environment": {
            "minLength": 1,
            "not": {
              "pattern": "MODEL"
            }
          },
          "observed_at": {
            "type": "string",
            "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
            "description": "UTC time with a literal Z. Local display happens in the customer surface."
          },
          "evidence_reference": {
            "minLength": 1
          },
          "observer": {
            "minLength": 1
          }
        }
      }
    },
    {
      "if": {
        "properties": {
          "status": {
            "const": "FAIL"
          }
        }
      },
      "then": {
        "properties": {
          "actual_result": {
            "minLength": 1
          },
          "evidence_reference": {
            "minLength": 1
          }
        }
      }
    }
  ]
}
```

### Example (MODEL, validated against the schema)

```json
{
  "contract": "acceptance-record.v1",
  "case": "A0-1.2",
  "gate": "A0",
  "must_pass": true,
  "status": "OPEN",
  "actual_result": "",
  "environment": "",
  "observed_at": null,
  "evidence_reference": "",
  "observer": ""
}
```
