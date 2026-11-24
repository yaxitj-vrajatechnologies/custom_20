from datetime import timedelta

from odoo import Command, fields
from odoo.tests.common import TransactionCase


class TestSupplierFreeQuantity(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor = cls.env['res.partner'].create({'name': 'Free Supplier Test', 'supplier_rank': 1})
        cls.product_a = cls.env['product.product'].create({
            'name': 'Free Offer Product A', 'is_storable': True, 'purchase_ok': True,
        })
        cls.product_b = cls.env['product.product'].create({
            'name': 'Free Offer Product B', 'is_storable': True, 'purchase_ok': True,
        })
        cls.rule = cls.env['supplier.free.quantity.rule'].create({
            'name': 'Buy 20 Get 1', 'partner_id': cls.vendor.id,
            'purchase_product_id': cls.product_a.id, 'free_product_id': cls.product_a.id,
            'min_qty': 20, 'free_qty': 1, 'company_id': cls.env.company.id,
        })

    def _order(self, qty):
        return self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({
                'name': self.product_a.name, 'product_id': self.product_a.id,
                'product_qty': qty, 'uom_id': self.product_a.uom_id.id,
                'date_planned': fields.Datetime.now(), 'price_unit': 100,
            })],
        })

    def test_repeat_threshold_and_duplicate_prevention(self):
        po = self._order(40)
        free_lines = po.order_line.filtered('is_supplier_free_line')
        self.assertEqual(len(free_lines), 1)
        self.assertEqual(free_lines.product_qty, 2)
        self.assertEqual(free_lines.price_unit, 0)
        self.assertEqual(po.amount_untaxed, 4000)
        po.action_refresh_supplier_free_offers()
        self.assertEqual(len(po.order_line.filtered('is_supplier_free_line')), 1)
        po.order_line.filtered(lambda l: not l.is_supplier_free_line).write({'product_qty': 60})
        self.assertEqual(po.order_line.filtered('is_supplier_free_line').product_qty, 3)

    def test_below_threshold(self):
        po = self._order(10)
        self.assertFalse(po.order_line.filtered('is_supplier_free_line'))

    def test_fixed_once_and_expired(self):
        self.rule.write({'calculation': 'once'})
        self.assertEqual(self._order(100).order_line.filtered('is_supplier_free_line').product_qty, 1)
        self.rule.write({'date_end': fields.Date.today() - timedelta(days=1)})
        self.assertFalse(self._order(100).order_line.filtered('is_supplier_free_line'))

    def test_highest_eligible_tier(self):
        self.env['supplier.free.quantity.rule'].create({
            'name': 'Buy 50 Get 5', 'partner_id': self.vendor.id,
            'purchase_product_id': self.product_a.id, 'free_product_id': self.product_a.id,
            'min_qty': 50, 'free_qty': 5, 'company_id': self.env.company.id,
        })
        po = self._order(60)
        free_lines = po.order_line.filtered('is_supplier_free_line')
        self.assertEqual(len(free_lines), 1)
        self.assertEqual(free_lines.product_qty, 5)

    def test_different_free_product(self):
        self.rule.write({'free_product_id': self.product_b.id})
        po = self._order(20)
        free_lines = po.order_line.filtered('is_supplier_free_line')
        self.assertEqual(free_lines.product_id, self.product_b)
        self.assertEqual(free_lines._prepare_account_move_line()['price_unit'], 0)
