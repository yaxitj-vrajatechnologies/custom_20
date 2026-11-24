# Supplier Quarterly Rebate Management – Odoo 19

Manage supplier rebate agreements and calculate, approve and settle quarterly rebates.

## Workflow
1. **Settings > Users**: set *Supplier Rebate Access* to Yes or No for each user (Yes shows the Supplier Rebates menu and all its records; No hides the menu). Users who create or apply credit notes also need Accounting *Billing* rights.
2. **Purchase > Supplier Rebates > Rebate Agreements**: set the supplier, dates, fixed amount or percentage, basis (confirmed POs or posted vendor bills), minimum eligible amount, product eligibility, settlement method, purchase journal and rebate account. Then **Activate**. Only one active agreement per supplier and company may cover a given date.
3. **Quarterly Rebates**: create a rebate for an active agreement and quarter, then **Calculate Rebate**. Alternatively, enable *Automatic Quarter-End Processing* on the agreement and the daily scheduled action creates and calculates every completed quarter.
4. Check the amount, adjust *Actual Amount* if the supplier confirmed a different value (a reason is required), tick *Actual Amount Confirmed* and **Submit for Approval**.
5. A *Rebate Approver* **Approves** or **Rejects** it. A zero rebate is closed directly as *Settled*.
6. **Create Vendor Credit Note** creates a draft vendor refund with the rebate account and no tax. Accounting posts it.
7. Settle it:
   - *Supplier Credit Note*: **Apply to Vendor Bill** (or use Odoo's outstanding credits on the bill).
   - *Bank Refund*: **Register Bank Refund**.
8. **Refresh Settlement** sets the stage to *Settled* when fully reconciled. If the credit note was cancelled or reversed in Accounting, the rebate returns to *Approved* so you can create a new credit note.

## Calculation rules
- All amounts are in company currency.
- Bill basis: posted vendor bills minus vendor refunds of the supplier, by accounting date, using the posted untaxed line amounts. Rebate credit notes and their reversals are excluded.
- PO basis: confirmed purchase orders by order date, untaxed subtotal converted at the order date.
- Only matching product lines count when eligibility is restricted. Categories include sub-categories.
- Quarter dates are clipped to the agreement start and end dates.
- If the eligible total is zero or below the minimum, the expected rebate is zero. Otherwise the fixed amount or the percentage of the full eligible total applies.

## Notes
- Approved rebates are locked. The supplier reference can be edited until the credit note is created.
- Only draft or cancelled rebates can be deleted. Delete a cancelled rebate to redo that quarter.
- A rebate with a posted credit note cannot be cancelled until the credit note is reversed.

Support: https://vrajatechnologies.com/helpdesk
