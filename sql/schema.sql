-- Riverside DC inbound-accuracy model
-- PostgreSQL 16. Every row is synthetic. The goods-in layer is simulated.
-- Load order: report_parameters, suppliers, skus, purchase_orders, receipts, stock_movements.

DROP SCHEMA IF EXISTS public CASCADE;
CREATE SCHEMA public;
GRANT ALL ON SCHEMA public TO postgres;
GRANT ALL ON SCHEMA public TO public;

CREATE TABLE report_parameters (
    as_of_date DATE NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    short_dated_days INTEGER NOT NULL,
    site_code TEXT NOT NULL
);

COMMENT ON TABLE report_parameters IS
    'One row: the as-of date, the reporting window, and the short-dated horizon.';

CREATE TABLE suppliers (
    supplier_id TEXT PRIMARY KEY,
    supplier_name TEXT NOT NULL,
    country TEXT NOT NULL,
    supplier_type TEXT NOT NULL,
    cold_chain_capable BOOLEAN NOT NULL,
    lead_time_days INTEGER NOT NULL CHECK (lead_time_days > 0)
);

COMMENT ON TABLE suppliers IS
    'Fictional supplier master. Forty companies. Not a real wholesaler file.';

CREATE TABLE skus (
    sku_id TEXT PRIMARY KEY,
    sku_name TEXT NOT NULL UNIQUE,
    therapeutic_area TEXT NOT NULL,
    dosage_form TEXT NOT NULL,
    storage_condition TEXT NOT NULL CHECK (storage_condition IN ('Ambient', 'Cold chain')),
    shelf_life_days INTEGER NOT NULL CHECK (shelf_life_days > 0),
    list_unit_cost_gbp NUMERIC(16, 2) NOT NULL CHECK (list_unit_cost_gbp > 0)
);

COMMENT ON TABLE skus IS
    'Synthetic catalogue of 6,000 labels. Names are not real products.';

CREATE TABLE purchase_orders (
    po_line_id TEXT PRIMARY KEY,
    po_number TEXT NOT NULL,
    supplier_id TEXT NOT NULL REFERENCES suppliers (supplier_id),
    sku_id TEXT NOT NULL REFERENCES skus (sku_id),
    site_code TEXT NOT NULL,
    order_date DATE NOT NULL,
    expected_date DATE NOT NULL,
    qty_ordered INTEGER NOT NULL CHECK (qty_ordered > 0),
    unit_cost_gbp NUMERIC(16, 2) NOT NULL CHECK (unit_cost_gbp > 0)
);

COMMENT ON TABLE purchase_orders IS
    'One row per purchase-order line at Riverside DC. The commercial backbone is synthetic.';

CREATE INDEX purchase_orders_supplier_idx ON purchase_orders (supplier_id);
CREATE INDEX purchase_orders_expected_idx ON purchase_orders (expected_date);

CREATE TABLE receipts (
    receipt_line_id TEXT PRIMARY KEY,
    receipt_number TEXT NOT NULL,
    po_line_id TEXT NOT NULL UNIQUE REFERENCES purchase_orders (po_line_id),
    received_date DATE NOT NULL,
    shift TEXT NOT NULL CHECK (shift IN ('Early', 'Late', 'Night')),
    qty_received INTEGER NOT NULL CHECK (qty_received >= 0),
    variance_reason TEXT CHECK (
        variance_reason IN ('shortage', 'overage', 'damage', 'wrong item', 'paperwork error')
    ),
    expiry_date DATE NOT NULL,
    batch_number TEXT NOT NULL UNIQUE,
    unit_cost_gbp NUMERIC(16, 2) NOT NULL CHECK (unit_cost_gbp > 0)
);

COMMENT ON TABLE receipts IS
    'Goods-in receipt lines. variance_reason, shift, expiry_date and unit_cost_gbp are simulated.';

CREATE INDEX receipts_received_idx ON receipts (received_date);

CREATE TABLE stock_movements (
    movement_id TEXT PRIMARY KEY,
    movement_date DATE NOT NULL,
    sku_id TEXT NOT NULL REFERENCES skus (sku_id),
    batch_number TEXT NOT NULL,
    expiry_date DATE NOT NULL,
    movement_type TEXT NOT NULL CHECK (movement_type IN ('GOODS_IN', 'PICK', 'WRITE_OFF')),
    qty INTEGER NOT NULL,
    unit_cost_gbp NUMERIC(16, 2) NOT NULL CHECK (unit_cost_gbp > 0),
    location_code TEXT NOT NULL,
    supplier_id TEXT NOT NULL REFERENCES suppliers (supplier_id),
    reference_id TEXT NOT NULL,
    CONSTRAINT stock_movements_qty_sign CHECK (
        (movement_type = 'GOODS_IN' AND qty > 0)
        OR (movement_type = 'PICK' AND qty < 0)
        OR (movement_type = 'WRITE_OFF' AND qty < 0)
    )
);

COMMENT ON TABLE stock_movements IS
    'Signed stock ledger. On-hand quantity is the sum of qty by batch. Synthetic movements.';

CREATE INDEX stock_movements_batch_idx ON stock_movements (sku_id, batch_number);
