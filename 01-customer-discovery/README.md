# 01 · Customer discovery — Northstar Facilities invoice review

Practice artifact for the business analyst course. Fictional company: a Dutch facilities-management company receives supplier invoices and employee expense receipts. Stakeholders are personas, not interviewed people.

## Project charter
**Problem:** inconsistent manual entry and slow exception review. **Scope:** receipt and invoice intake, document classification, fields, checks, GL recommendation, approval/rejection/correction, immutable review history. **Out of scope:** automatic bank payment, actual supplier messages, tax advice, ERP production integration. Sponsor: fictional finance director; product owner: AP team lead.

## Interview plan
| Persona | Questions | Hypothesis (to validate) |
|---|---|---|
| AP clerk | Walk through last invoice; where is data copied? Which fields are missing? | Data entry is a bottleneck. |
| Finance manager | What triggers a rejection? Who may approve? | Amount, duplicate, currency and vendor mismatches matter. |
| Employee | How do you submit receipts? What feedback is useful? | Clear status reduces emails. |
| IT/security | How are files retained? Who sees records? | No documents should be sent to unknown providers. |
| ERP owner | Which GL accounts and vendor IDs are canonical? | A fixed chart-of-accounts mapping can validate suggestions. |

## AS-IS and TO-BE
```mermaid
flowchart LR
 A[Email arrives] --> B[Clerk reads document] --> C[Manual ERP entry] --> D[Manager checks] --> E[Archive or email supplier]
 F[Upload] --> G[Extract and classify] --> H[Validate and suggest GL] --> I[Human review] --> J[Save decision and history]
```

## Requirements and testable acceptance
| ID | Requirement | Acceptance test |
|---|---|---|
| FR-1 | Accept PDF/image/text inputs | Valid <=10 MB file returns candidate fields; invalid file rejected |
| FR-2 | Identify invoice versus receipt | Known fixtures classified correctly; uncertain input explicitly marked |
| FR-3 | Validate total = net + VAT | Invalid total creates high-priority exception |
| FR-4 | Recommend approved GL account | Only approved mapping or manual review |
| FR-5 | Review decision with reason | Approve, reject or request correction; record timestamp and reviewer |
| FR-6 | Detect duplicate vendor + invoice ID | Duplicate flag and review blocking |
| NFR-1 | Authorization | No restricted knowledge retrieved for unauthorized role |
| NFR-2 | Reliability | Invalid inputs fail without data loss; integration tests run in CI |
| NFR-3 | Cost | Default runs locally without paid keys |

## Proposed KPIs (targets, not measured)
- Admin review time: baseline to be measured with 30 comparable invoices; objective 30% reduction, measured median.
- Required-field extraction accuracy: target 95% exact field matches on a human-labelled set; denominator = all required fields.
- Unapproved payment attempts: zero, because this app never initiates payments.
- Exception detection: target 100% for known rule violations in benchmark fixtures.

## Backlog and prioritization
Must: FR-1 through FR-5 and access controls. Should: duplicate detection and audit export. Could: chart analytics, ERP sandbox. Won't: bank payments or automated external email. Definition of done includes a failing-case test and sample data for each acceptance criterion.

## Risks and mitigations
Misread amounts -> deterministic checks + human review. Sensitive documents -> synthetic data only. Hallucinated GL -> allowlist + unknown option. Cost -> local mode by default. Duplicate processing -> idempotency key and exception queue. Scope changes -> prioritized backlog and stakeholder signoff.

## v4 risk register
The workbench supports likelihood and impact (1–5), owner, mitigation and status. Export contains risk records alongside requirements, KPIs and stakeholder notes. Risk scores are prioritization aids, not measured probabilities.
