# Supplier Free Quantity Management — Odoo 20

Provides automated supplier-specific **Buy X, Get Y Free** offers in purchase RFQs/orders.

## Install

1. Copy the `supplier_free_quantity_management` folder to an Odoo 20 addons path.
2. Restart Odoo, update Apps List, search for **Supplier Free Quantity Management**, and install.
3. Dependencies: standard `purchase_stock` (Purchase + Inventory); bill generation comes from Purchase/Accounting integration.
4. Grant **Override Supplier Free Quantities** under Settings → Users → Access Rights to authorized purchasers. Only Purchase Managers can edit promotional rules.

## Configure

Go to **Purchase → Configuration → Supplier Free Quantity Rules** and create an offer:
- Supplier / company
- Purchased product and free product (can be the same or different)
- Minimum purchase quantity / free quantity
- Repeat for every threshold, or award just once per purchase order
- Optional start/end dates and priority

Thresholds are in the purchased product's default UoM; free quantities are in the free product's default UoM. Multiple tiers for the **same purchased product + free product** are treated as alternatives: the highest qualifying threshold wins, with priority as a tiebreaker. Offers for distinct free products may both apply.

## Usage

1. Create an RFQ for a matching vendor/product. A separate **Free** line is generated at a zero unit price.
2. Change the paid quantity; the automatically maintained line recalculates. Click **Refresh Free Offers** to resync.
3. A user in the override group can edit the free quantity on a draft RFQ. That quantity is preserved rather than recalculated until the free line is removed through a rule change/refresh process. Free quantities cannot be edited after confirmation.
4. Confirm the PO. The stock receipt includes the paid and free product lines; validate actual quantities received.
5. Create a vendor bill through standard Purchase flow; free line invoice value stays 0.
6. Net free units received are reported on PO lines and the PO summary (done supplier receipts minus returns to suppliers).

## Important behavior

- Offer dates are evaluated against the PO's **Order Deadline / date_order**, not the current date when you reopen the PO.
- Automatic syncing only changes **draft/sent** RFQs. Confirmed POs, and their movements/bills, are not silently changed.
- The free line is not editable except for free quantity by explicitly authorized users; vendor bill pricing remains zero through the PO bill-generation hook.
- The stock valuation result for free receipts depends on Odoo costing method and accounting configuration. This add-on **does not** redistribute paid-line cost across free units or override valuation journal entries.
- Totals of 'free units' across different products/UoMs are a simple informative sum, **not** a normalized equivalent unit count.
- This add-on targets Odoo 20 Community / Enterprise with standard purchase_stock architecture. Other third-party Purchase/Inventory modules could require compatibility adjustments.

## Test matrix

| Scenario | Expected |
| --- | --- |
| 10 paid, threshold 20 | No free line |
| 20 paid, buy-20-get-1 | 1 free line, qty 1, price 0 |
| 40 paid, repeating | 1 free line, qty 2 |
| 60 paid, repeating | 1 free line, qty 3 |
| 100 paid, once-only | 1 free line, qty 1 |
| Two overlapping thresholds for same products | Highest eligible threshold used |
| Different free product | Separate free product line |
| Different supplier/company | No cross-supplier/company offers |
| Outside offer dates | No free line |
| Edit paid qty on RFQ | One recalculated free line, no duplicate |
| Refresh RFQ repeatedly | No duplicate |
| Non-override user edits free qty | Access error |
| Override user edits free qty | Override preserved on draft |
| Confirm and receive | Free product stock moves and done receipts tracked |
| Generate vendor bill | Free line remains zero-priced |
| Edit confirmed PO free qty | Blocked |

## Automated tests

Odoo test cases are included under `tests/`. Run these TransactionCase tests only on a disposable database.

The retained-data integration script `qa/test_live_workflows.py` has been executed against `quarter_rebate`: 59 checks passed. It intentionally creates and commits test records, validates stock receipts/returns, and posts vendor bills. See `qa/RESULTS.md` for coverage and retained records. It is a manual Odoo-shell script, not a pytest test.

## Fixes in 19.0.1.0.1

- Duplicating a PO copies paid and section lines, then regenerates free offers. Old free lines no longer become ordinary zero-priced purchased lines.
- Free received quantities subtract supplier returns and exclude internal transfers.
- Internal synchronization uses a server-only identity token; a client-provided boolean context cannot bypass free-line permissions.

## PO quantity-save fix (19.0.1.0.2)

Free lines are excluded from standard cost/supplier repricing when quantities change, so their prices remain zero through onchange and form save. Unchanged protected values echoed by the form are accepted; real protected edits and unauthorized manual overrides remain blocked. Automatically synchronized quantities are not marked as manual overrides. See `qa/QUANTITY_SAVE_RESULTS.md` for the reproduced error, guarded integration tests, retained records and the initial stock-move deletion incident. Use `qa/test_quantity_save_no_delete.py` for retained-data testing; its guard prevents ORM record deletions.

## Stable free lines on tier changes (19.0.1.0.3)

Quantity changes now reuse saved free lines when another tier wins for the same purchased/free product pair. Offers that no longer qualify remain as zero-quantity free lines and are reused upon requalification; they do not count as active free offers. This prevents Missing Record errors caused by deleting a line that the form still references. PO 181 from the reported error was verified through a save/rollback test without permanently changing it. See `qa/TIER_CHANGE_RESULTS.md` for 107 guarded checks and retained records.
