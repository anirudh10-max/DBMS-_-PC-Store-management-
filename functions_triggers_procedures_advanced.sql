-- functions_triggers_procedures_advanced.sql
-- Enhanced business logic for frontend and backend efficiency
-- RUN THIS FILE AS: mysql -u root -p pc_store < functions_triggers_procedures_advanced.sql

USE pc_store;

-- =========================
-- UTILITY FUNCTIONS
-- =========================

DELIMITER //

-- Calculate subtotal for order (before tax)
DROP FUNCTION IF EXISTS fn_order_subtotal//
CREATE FUNCTION fn_order_subtotal(p_order_id BIGINT)
RETURNS DECIMAL(14,2)
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_subtotal DECIMAL(14,2);
  SELECT IFNULL(SUM(quantity * unit_price_at_order - line_discount), 0)
  INTO v_subtotal
  FROM order_line
  WHERE order_id = p_order_id;
  RETURN v_subtotal;
END//

-- Calculate tax (18% GST)
DROP FUNCTION IF EXISTS fn_calculate_tax//
CREATE FUNCTION fn_calculate_tax(p_amount DECIMAL(14,2))
RETURNS DECIMAL(14,2)
DETERMINISTIC
BEGIN
  RETURN ROUND(p_amount * 0.18, 2);
END//

-- Calculate order total (subtotal + tax)
DROP FUNCTION IF EXISTS fn_order_total//
CREATE FUNCTION fn_order_total(p_order_id BIGINT)
RETURNS DECIMAL(14,2)
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_subtotal DECIMAL(14,2);
  DECLARE v_tax DECIMAL(14,2);
  
  SET v_subtotal = fn_order_subtotal(p_order_id);
  SET v_tax = fn_calculate_tax(v_subtotal);
  
  RETURN v_subtotal + v_tax;
END//

-- Calculate order balance (remaining to be paid)
DROP FUNCTION IF EXISTS fn_order_balance//
CREATE FUNCTION fn_order_balance(p_order_id BIGINT)
RETURNS DECIMAL(14,2)
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_total DECIMAL(14,2);
  DECLARE v_paid DECIMAL(14,2);
  
  SET v_total = fn_order_total(p_order_id);
  
  SELECT IFNULL(SUM(amount), 0) 
  INTO v_paid 
  FROM payment 
  WHERE order_id = p_order_id AND status = 'SUCCESS';
  
  RETURN v_total - v_paid;
END//

-- Calculate customer lifetime value
DROP FUNCTION IF EXISTS fn_customer_lifetime_value//
CREATE FUNCTION fn_customer_lifetime_value(p_customer_id BIGINT)
RETURNS DECIMAL(14,2)
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_total DECIMAL(14,2);
  
  SELECT IFNULL(SUM(fn_order_total(o.order_id)), 0)
  INTO v_total
  FROM `order` o
  WHERE o.customer_id = p_customer_id
    AND o.status NOT IN ('CART', 'CANCELLED');
  
  RETURN v_total;
END//

-- Check component stock at warehouse
DROP FUNCTION IF EXISTS fn_check_component_stock//
CREATE FUNCTION fn_check_component_stock(
  p_warehouse_id BIGINT,
  p_component_id BIGINT
)
RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_available INT;
  
  SELECT (quantity_on_hand - reserved_quantity)
  INTO v_available
  FROM inventory
  WHERE warehouse_id = p_warehouse_id 
    AND component_id = p_component_id;
  
  RETURN IFNULL(v_available, 0);
END//

-- Check if product can be built at warehouse
DROP FUNCTION IF EXISTS fn_can_build_product//
CREATE FUNCTION fn_can_build_product(
  p_warehouse_id BIGINT,
  p_product_id BIGINT,
  p_quantity INT
)
RETURNS BOOLEAN
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_can_build BOOLEAN DEFAULT TRUE;
  DECLARE v_component_id BIGINT;
  DECLARE v_qty_required INT;
  DECLARE v_available INT;
  DECLARE done INT DEFAULT FALSE;
  
  DECLARE cur CURSOR FOR
    SELECT component_id, qty_required
    FROM product_component
    WHERE product_id = p_product_id;
  
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;
  
  OPEN cur;
  check_loop: LOOP
    FETCH cur INTO v_component_id, v_qty_required;
    IF done THEN
      LEAVE check_loop;
    END IF;
    
    SET v_available = fn_check_component_stock(p_warehouse_id, v_component_id);
    
    IF v_available < (v_qty_required * p_quantity) THEN
      SET v_can_build = FALSE;
      LEAVE check_loop;
    END IF;
  END LOOP;
  CLOSE cur;
  
  RETURN v_can_build;
END//

-- Get total product stock across all warehouses
DROP FUNCTION IF EXISTS fn_get_product_total_stock//
CREATE FUNCTION fn_get_product_total_stock(p_product_id BIGINT)
RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_total INT;
  
  SELECT IFNULL(SUM(quantity_available - reserved_quantity), 0)
  INTO v_total
  FROM product_inventory
  WHERE product_id = p_product_id;
  
  RETURN v_total;
END//

-- Get product stock at specific warehouse
DROP FUNCTION IF EXISTS fn_get_product_stock//
CREATE FUNCTION fn_get_product_stock(
  p_warehouse_id BIGINT,
  p_product_id BIGINT
)
RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_available INT;
  
  SELECT (quantity_available - reserved_quantity)
  INTO v_available
  FROM product_inventory
  WHERE warehouse_id = p_warehouse_id 
    AND product_id = p_product_id;
  
  RETURN IFNULL(v_available, 0);
END//

-- Calculate loyalty discount percentage
DROP FUNCTION IF EXISTS fn_get_loyalty_discount//
CREATE FUNCTION fn_get_loyalty_discount(p_loyalty_status VARCHAR(40))
RETURNS DECIMAL(5,2)
DETERMINISTIC
BEGIN
  RETURN CASE p_loyalty_status
    WHEN 'PLATINUM' THEN 10.00
    WHEN 'GOLD' THEN 7.50
    WHEN 'SILVER' THEN 5.00
    WHEN 'BRONZE' THEN 2.00
    ELSE 0.00
  END;
END//

DELIMITER ;

-- =========================
-- TRIGGERS
-- =========================

DELIMITER //

-- 1. Validate order line before insert
DROP TRIGGER IF EXISTS trg_orderline_validate//
CREATE TRIGGER trg_orderline_validate
BEFORE INSERT ON order_line
FOR EACH ROW
BEGIN
  IF NEW.quantity <= 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Quantity must be greater than 0';
  END IF;
  
  IF NEW.line_discount < 0 OR 
     NEW.line_discount > (NEW.quantity * NEW.unit_price_at_order) THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Invalid discount amount';
  END IF;
  
  IF (SELECT is_active FROM product WHERE product_id = NEW.product_id) = FALSE THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Product is not available for sale';
  END IF;
END//

-- 2. Reserve product inventory when order line is added
DROP TRIGGER IF EXISTS trg_reserve_product_inventory//
CREATE TRIGGER trg_reserve_product_inventory
AFTER INSERT ON order_line
FOR EACH ROW
BEGIN
  DECLARE v_warehouse_id BIGINT;
  DECLARE v_available INT;
  
  SELECT warehouse_id INTO v_warehouse_id
  FROM `order`
  WHERE order_id = NEW.order_id;
  
  SET v_available = fn_get_product_stock(v_warehouse_id, NEW.product_id);
  
  IF v_available >= NEW.quantity THEN
    UPDATE product_inventory
    SET reserved_quantity = reserved_quantity + NEW.quantity
    WHERE warehouse_id = v_warehouse_id
      AND product_id = NEW.product_id;
  ELSE
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Insufficient product inventory';
  END IF;
END//

-- 3. Release reservation if order line is deleted
DROP TRIGGER IF EXISTS trg_release_product_reservation//
CREATE TRIGGER trg_release_product_reservation
AFTER DELETE ON order_line
FOR EACH ROW
BEGIN
  DECLARE v_warehouse_id BIGINT;
  
  SELECT warehouse_id INTO v_warehouse_id
  FROM `order`
  WHERE order_id = OLD.order_id;
  
  UPDATE product_inventory
  SET reserved_quantity = reserved_quantity - OLD.quantity
  WHERE warehouse_id = v_warehouse_id
    AND product_id = OLD.product_id
    AND reserved_quantity >= OLD.quantity;
END//

-- 4. Update order status after payment
DROP TRIGGER IF EXISTS trg_payment_update_order_status//
CREATE TRIGGER trg_payment_update_order_status
AFTER INSERT ON payment
FOR EACH ROW
BEGIN
  DECLARE v_total DECIMAL(14,2);
  DECLARE v_paid DECIMAL(14,2);
  DECLARE v_current_status VARCHAR(30);
  
  IF NEW.status = 'SUCCESS' THEN
    SET v_total = fn_order_total(NEW.order_id);
    
    SELECT IFNULL(SUM(amount), 0)
    INTO v_paid
    FROM payment
    WHERE order_id = NEW.order_id 
      AND status = 'SUCCESS';
    
    SELECT status INTO v_current_status
    FROM `order`
    WHERE order_id = NEW.order_id;
    
    IF v_current_status = 'PENDING' THEN
      IF v_paid >= v_total THEN
        UPDATE `order`
        SET status = 'CONFIRMED'
        WHERE order_id = NEW.order_id;
      END IF;
    END IF;
  END IF;
END//

-- 5. Validate payment amount
DROP TRIGGER IF EXISTS trg_payment_validate//
CREATE TRIGGER trg_payment_validate
BEFORE INSERT ON payment
FOR EACH ROW
BEGIN
  DECLARE v_balance DECIMAL(14,2);
  
  IF NEW.amount <= 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Payment amount must be positive';
  END IF;
  
  SET v_balance = fn_order_balance(NEW.order_id);
  
  IF NEW.amount > v_balance + 0.01 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Payment exceeds order balance';
  END IF;
END//

-- 6. Validate address ownership
DROP TRIGGER IF EXISTS trg_order_validate_addresses//
CREATE TRIGGER trg_order_validate_addresses
BEFORE INSERT ON `order`
FOR EACH ROW
BEGIN
  IF NEW.ship_customer_id IS NOT NULL AND 
     NEW.ship_customer_id <> NEW.customer_id THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Shipping address must belong to customer';
  END IF;
  
  IF NEW.bill_customer_id IS NOT NULL AND 
     NEW.bill_customer_id <> NEW.customer_id THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Billing address must belong to customer';
  END IF;
  
  IF (SELECT is_active FROM warehouse WHERE warehouse_id = NEW.warehouse_id) = FALSE THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Selected warehouse is not active';
  END IF;
END//

-- 7. Update inventory when stock is received
DROP TRIGGER IF EXISTS trg_stock_receipt_update_inventory//
CREATE TRIGGER trg_stock_receipt_update_inventory
AFTER INSERT ON stock_receipt
FOR EACH ROW
BEGIN
  INSERT INTO inventory (warehouse_id, component_id, quantity_on_hand, last_restocked)
  VALUES (NEW.warehouse_id, NEW.component_id, NEW.quantity_received, NEW.received_date)
  ON DUPLICATE KEY UPDATE
    quantity_on_hand = quantity_on_hand + NEW.quantity_received,
    last_restocked = NEW.received_date;
END//

-- 8. Deduct components and add product when assembled
DROP TRIGGER IF EXISTS trg_assembly_update_inventory//
CREATE TRIGGER trg_assembly_update_inventory
AFTER INSERT ON assembly_record
FOR EACH ROW
BEGIN
  DECLARE done INT DEFAULT FALSE;
  DECLARE v_component_id BIGINT;
  DECLARE v_qty_required INT;
  DECLARE v_total_required INT;
  
  DECLARE cur CURSOR FOR
    SELECT component_id, qty_required
    FROM product_component
    WHERE product_id = NEW.product_id;
  
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;
  
  IF fn_can_build_product(NEW.warehouse_id, NEW.product_id, NEW.quantity_assembled) = FALSE THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Insufficient components for assembly';
  END IF;
  
  OPEN cur;
  deduct_loop: LOOP
    FETCH cur INTO v_component_id, v_qty_required;
    IF done THEN
      LEAVE deduct_loop;
    END IF;
    
    SET v_total_required = v_qty_required * NEW.quantity_assembled;
    
    UPDATE inventory
    SET quantity_on_hand = quantity_on_hand - v_total_required
    WHERE warehouse_id = NEW.warehouse_id
      AND component_id = v_component_id;
  END LOOP;
  CLOSE cur;
  
  INSERT INTO product_inventory (warehouse_id, product_id, quantity_available, last_assembled)
  VALUES (NEW.warehouse_id, NEW.product_id, NEW.quantity_assembled, NEW.assembled_date)
  ON DUPLICATE KEY UPDATE
    quantity_available = quantity_available + NEW.quantity_assembled,
    last_assembled = NEW.assembled_date;
END//

-- 9. Finalize order when shipped (deduct from inventory)
DROP TRIGGER IF EXISTS trg_order_shipped_finalize_inventory//
CREATE TRIGGER trg_order_shipped_finalize_inventory
AFTER UPDATE ON `order`
FOR EACH ROW
BEGIN
  DECLARE done INT DEFAULT FALSE;
  DECLARE v_product_id BIGINT;
  DECLARE v_quantity INT;
  
  DECLARE cur CURSOR FOR
    SELECT product_id, quantity
    FROM order_line
    WHERE order_id = NEW.order_id;
  
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;
  
  IF OLD.status <> 'SHIPPED' AND NEW.status = 'SHIPPED' THEN
    OPEN cur;
    ship_loop: LOOP
      FETCH cur INTO v_product_id, v_quantity;
      IF done THEN
        LEAVE ship_loop;
      END IF;
      
      UPDATE product_inventory
      SET quantity_available = quantity_available - v_quantity,
          reserved_quantity = reserved_quantity - v_quantity
      WHERE warehouse_id = NEW.warehouse_id
        AND product_id = v_product_id;
    END LOOP;
    CLOSE cur;
    
    UPDATE `order`
    SET shipped_date = NOW()
    WHERE order_id = NEW.order_id AND shipped_date IS NULL;
  END IF;
  
  IF OLD.status NOT IN ('CANCELLED') AND NEW.status = 'CANCELLED' THEN
    OPEN cur;
    cancel_loop: LOOP
      FETCH cur INTO v_product_id, v_quantity;
      IF done THEN
        LEAVE cancel_loop;
      END IF;
      
      UPDATE product_inventory
      SET reserved_quantity = reserved_quantity - v_quantity
      WHERE warehouse_id = NEW.warehouse_id
        AND product_id = v_product_id;
    END LOOP;
    CLOSE cur;
  END IF;
END//

DELIMITER ;

-- =========================
-- STORED PROCEDURES
-- =========================

DELIMITER //

-- 1. Receive stock from supplier
DROP PROCEDURE IF EXISTS sp_receive_stock//
CREATE PROCEDURE sp_receive_stock(
  IN p_supplier_id BIGINT,
  IN p_warehouse_id BIGINT,
  IN p_component_id BIGINT,
  IN p_quantity INT,
  IN p_unit_cost DECIMAL(12,2),
  IN p_received_by VARCHAR(80),
  OUT p_receipt_id BIGINT
)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Stock receipt failed';
  END;
  
  START TRANSACTION;
  
  IF p_quantity <= 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Quantity must be positive';
  END IF;
  
  IF (SELECT COUNT(*) FROM supplier WHERE supplier_id = p_supplier_id AND is_active = TRUE) = 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Invalid or inactive supplier';
  END IF;
  
  INSERT INTO stock_receipt (
    supplier_id, warehouse_id, component_id, 
    quantity_received, unit_cost, received_date, received_by
  ) VALUES (
    p_supplier_id, p_warehouse_id, p_component_id,
    p_quantity, p_unit_cost, NOW(), p_received_by
  );
  
  SET p_receipt_id = LAST_INSERT_ID();
  
  COMMIT;
END//

-- 2. Assemble products from components
DROP PROCEDURE IF EXISTS sp_assemble_product//
CREATE PROCEDURE sp_assemble_product(
  IN p_product_id BIGINT,
  IN p_warehouse_id BIGINT,
  IN p_quantity INT,
  IN p_assembled_by VARCHAR(80),
  OUT p_assembly_id BIGINT
)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Assembly failed - check component availability';
  END;
  
  START TRANSACTION;
  
  IF p_quantity <= 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Quantity must be positive';
  END IF;
  
  IF (SELECT is_active FROM product WHERE product_id = p_product_id) = FALSE THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Product is not active';
  END IF;
  
  INSERT INTO assembly_record (
    product_id, warehouse_id, quantity_assembled, 
    assembled_date, assembled_by
  ) VALUES (
    p_product_id, p_warehouse_id, p_quantity,
    NOW(), p_assembled_by
  );
  
  SET p_assembly_id = LAST_INSERT_ID();
  
  COMMIT;
END//

-- 3. Create order with inventory validation
DROP PROCEDURE IF EXISTS sp_create_order//
CREATE PROCEDURE sp_create_order(
  IN p_customer_id BIGINT,
  IN p_warehouse_id BIGINT,
  IN p_ship_customer_id BIGINT,
  IN p_ship_address_id INT,
  IN p_bill_customer_id BIGINT,
  IN p_bill_address_id INT,
  OUT p_order_id BIGINT
)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order creation failed';
  END;
  
  START TRANSACTION;
  
  IF (SELECT COUNT(*) FROM customer WHERE customer_id = p_customer_id) = 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Customer not found';
  END IF;
  
  IF (SELECT COUNT(*) FROM address 
      WHERE customer_id = p_ship_customer_id 
        AND address_id = p_ship_address_id) = 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Shipping address not found';
  END IF;
  
  IF (SELECT COUNT(*) FROM address 
      WHERE customer_id = p_bill_customer_id 
        AND address_id = p_bill_address_id) = 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Billing address not found';
  END IF;
  
  INSERT INTO `order` (
    customer_id, warehouse_id, order_date, status,
    ship_customer_id, ship_address_id,
    bill_customer_id, bill_address_id
  ) VALUES (
    p_customer_id, p_warehouse_id, NOW(), 'PENDING',
    p_ship_customer_id, p_ship_address_id,
    p_bill_customer_id, p_bill_address_id
  );
  
  SET p_order_id = LAST_INSERT_ID();
  
  COMMIT;
END//

-- 4. Add product to order
DROP PROCEDURE IF EXISTS sp_add_order_line//
CREATE PROCEDURE sp_add_order_line(
  IN p_order_id BIGINT,
  IN p_product_id BIGINT,
  IN p_quantity INT,
  IN p_discount DECIMAL(12,2)
)
BEGIN
  DECLARE v_price DECIMAL(12,2);
  DECLARE v_loyalty_discount DECIMAL(5,2);
  DECLARE v_loyalty_status VARCHAR(40);
  DECLARE v_final_discount DECIMAL(12,2);
  
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Adding order line failed';
  END;
  
  START TRANSACTION;
  
  SELECT base_price INTO v_price
  FROM product
  WHERE product_id = p_product_id AND is_active = TRUE;
  
  IF v_price IS NULL THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Product not found or inactive';
  END IF;
  
  SELECT c.loyalty_status INTO v_loyalty_status
  FROM `order` o
  JOIN customer c ON o.customer_id = c.customer_id
  WHERE o.order_id = p_order_id;
  
  SET v_loyalty_discount = fn_get_loyalty_discount(v_loyalty_status);
  SET v_final_discount = p_discount + (v_price * p_quantity * v_loyalty_discount / 100);
  
  INSERT INTO order_line (
    order_id, product_id, quantity, 
    unit_price_at_order, line_discount
  ) VALUES (
    p_order_id, p_product_id, p_quantity,
    v_price, v_final_discount
  );
  
  COMMIT;
END//

-- 5. Record payment
DROP PROCEDURE IF EXISTS sp_record_payment//
CREATE PROCEDURE sp_record_payment(
  IN p_order_id BIGINT,
  IN p_method VARCHAR(30),
  IN p_amount DECIMAL(12,2),
  IN p_txn_ref VARCHAR(120),
  OUT p_payment_id BIGINT
)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Payment recording failed';
  END;
  
  START TRANSACTION;
  
  IF (SELECT COUNT(*) FROM `order` WHERE order_id = p_order_id) = 0 THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order not found';
  END IF;
  
  INSERT INTO payment (
    order_id, method, amount, paid_at, txn_ref, status
  ) VALUES (
    p_order_id, p_method, p_amount, NOW(), p_txn_ref, 'SUCCESS'
  );
  
  SET p_payment_id = LAST_INSERT_ID();
  
  COMMIT;
END//

-- 6. Update order status
DROP PROCEDURE IF EXISTS sp_update_order_status//
CREATE PROCEDURE sp_update_order_status(
  IN p_order_id BIGINT,
  IN p_new_status VARCHAR(30),
  IN p_tracking_number VARCHAR(120)
)
BEGIN
  DECLARE v_current_status VARCHAR(30);
  
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Status update failed';
  END;
  
  START TRANSACTION;
  
  SELECT status INTO v_current_status
  FROM `order`
  WHERE order_id = p_order_id;
  
  IF v_current_status IS NULL THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order not found';
  END IF;
  
  IF v_current_status = 'CANCELLED' THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Cannot update cancelled order';
  END IF;
  
  IF v_current_status = 'DELIVERED' THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order already delivered';
  END IF;
  
  UPDATE `order`
  SET status = p_new_status,
      tracking_number = COALESCE(p_tracking_number, tracking_number),
      delivered_date = CASE WHEN p_new_status = 'DELIVERED' THEN NOW() ELSE delivered_date END
  WHERE order_id = p_order_id;
  
  COMMIT;
END//

-- 7. Get low stock alerts
DROP PROCEDURE IF EXISTS sp_get_low_stock_alerts//
CREATE PROCEDURE sp_get_low_stock_alerts(
  IN p_warehouse_id BIGINT
)
BEGIN
  SELECT 
    w.name AS warehouse_name,
    c.component_id,
    c.name AS component_name,
    c.type,
    i.quantity_on_hand,
    i.reserved_quantity,
    (i.quantity_on_hand - i.reserved_quantity) AS available,
    i.reorder_level,
    (i.reorder_level - (i.quantity_on_hand - i.reserved_quantity)) AS shortage
  FROM inventory i
  JOIN component c ON i.component_id = c.component_id
  JOIN warehouse w ON i.warehouse_id = w.warehouse_id
  WHERE (p_warehouse_id IS NULL OR i.warehouse_id = p_warehouse_id)
    AND (i.quantity_on_hand - i.reserved_quantity) <= i.reorder_level
  ORDER BY shortage DESC, c.type, c.name;
END//

-- 8. Check product availability
DROP PROCEDURE IF EXISTS sp_check_product_availability//
CREATE PROCEDURE sp_check_product_availability(
  IN p_product_id BIGINT
)
BEGIN
  SELECT 
    w.warehouse_id,
    w.name AS warehouse_name,
    w.city,
    w.state,
    pi.quantity_available,
    pi.reserved_quantity,
    (pi.quantity_available - pi.reserved_quantity) AS available_now,
    pi.last_assembled
  FROM warehouse w
  LEFT JOIN product_inventory pi 
    ON w.warehouse_id = pi.warehouse_id 
    AND pi.product_id = p_product_id
  WHERE w.is_active = TRUE
  ORDER BY available_now DESC;
END//

-- 9. Get customer order history
DROP PROCEDURE IF EXISTS sp_get_customer_orders//
CREATE PROCEDURE sp_get_customer_orders(
  IN p_customer_id BIGINT
)
BEGIN
  SELECT 
    o.order_id,
    o.order_date,
    o.status,
    fn_order_subtotal(o.order_id) AS subtotal,
    fn_calculate_tax(fn_order_subtotal(o.order_id)) AS tax,
    fn_order_total(o.order_id) AS total,
    fn_order_balance(o.order_id) AS balance,
    w.name AS warehouse_name,
    o.tracking_number,
    o.shipped_date,
    o.delivered_date
  FROM `order` o
  JOIN warehouse w ON o.warehouse_id = w.warehouse_id
  WHERE o.customer_id = p_customer_id
  ORDER BY o.order_date DESC;
END//

-- 10. Get order details
DROP PROCEDURE IF EXISTS sp_get_order_details//
CREATE PROCEDURE sp_get_order_details(
  IN p_order_id BIGINT
)
BEGIN
  SELECT 
    o.order_id,
    o.order_date,
    o.status,
    c.customer_id,
    CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
    c.loyalty_status,
    w.name AS warehouse_name,
    CONCAT(sa.line1, ', ', sa.city, ', ', sa.state, ' ', sa.pincode) AS shipping_address,
    CONCAT(ba.line1, ', ', ba.city, ', ', ba.state, ' ', ba.pincode) AS billing_address,
    fn_order_subtotal(o.order_id) AS subtotal,
    fn_calculate_tax(fn_order_subtotal(o.order_id)) AS tax,
    fn_order_total(o.order_id) AS total,
    fn_order_balance(o.order_id) AS balance,
    o.tracking_number,
    o.shipped_date,
    o.delivered_date
  FROM `order` o
  JOIN customer c ON o.customer_id = c.customer_id
  JOIN warehouse w ON o.warehouse_id = w.warehouse_id
  LEFT JOIN address sa ON o.ship_customer_id = sa.customer_id 
    AND o.ship_address_id = sa.address_id
  LEFT JOIN address ba ON o.bill_customer_id = ba.customer_id 
    AND o.bill_address_id = ba.address_id
  WHERE o.order_id = p_order_id;
  
  SELECT 
    ol.product_id,
    p.name AS product_name,
    p.category,
    p.brand,
    ol.quantity,
    ol.unit_price_at_order,
    ol.line_discount,
    (ol.quantity * ol.unit_price_at_order - ol.line_discount) AS line_total
  FROM order_line ol
  JOIN product p ON ol.product_id = p.product_id
  WHERE ol.order_id = p_order_id;
  
  SELECT 
    payment_id,
    method,
    amount,
    paid_at,
    txn_ref,
    status
  FROM payment
  WHERE order_id = p_order_id
  ORDER BY paid_at;
END//

-- 11. Get product BOM
DROP PROCEDURE IF EXISTS sp_get_product_bom//
CREATE PROCEDURE sp_get_product_bom(
  IN p_product_id BIGINT
)
BEGIN
  SELECT 
    c.component_id,
    c.name AS component_name,
    c.type,
    c.brand,
    c.model,
    pc.qty_required,
    c.base_cost,
    (pc.qty_required * c.base_cost) AS total_component_cost
  FROM product_component pc
  JOIN component c ON pc.component_id = c.component_id
  WHERE pc.product_id = p_product_id
  ORDER BY c.type, c.name;
END//

-- 12. Search products with filters
DROP PROCEDURE IF EXISTS sp_search_products//
CREATE PROCEDURE sp_search_products(
  IN p_category VARCHAR(80),
  IN p_brand VARCHAR(80),
  IN p_min_price DECIMAL(12,2),
  IN p_max_price DECIMAL(12,2),
  IN p_search_term VARCHAR(160)
)
BEGIN
  SELECT 
    p.product_id,
    p.name,
    p.category,
    p.brand,
    p.base_price,
    p.spec_cpu,
    p.spec_gpu,
    p.spec_ram_gb,
    p.spec_storage_gb,
    fn_get_product_total_stock(p.product_id) AS total_stock,
    GROUP_CONCAT(DISTINCT pt.tag) AS tags
  FROM product p
  LEFT JOIN product_tag pt ON p.product_id = pt.product_id
  WHERE p.is_active = TRUE
    AND (p_category IS NULL OR p.category = p_category)
    AND (p_brand IS NULL OR p.brand = p_brand)
    AND (p_min_price IS NULL OR p.base_price >= p_min_price)
    AND (p_max_price IS NULL OR p.base_price <= p_max_price)
    AND (p_search_term IS NULL OR p.name LIKE CONCAT('%', p_search_term, '%'))
  GROUP BY p.product_id
  ORDER BY p.base_price;
END//

-- 13. Get dashboard statistics
DROP PROCEDURE IF EXISTS sp_get_dashboard_stats//
CREATE PROCEDURE sp_get_dashboard_stats()
BEGIN
  SELECT 
    (SELECT COUNT(*) FROM customer) AS total_customers,
    (SELECT COUNT(*) FROM `order` WHERE status NOT IN ('CART','CANCELLED')) AS total_orders,
    (SELECT COUNT(*) FROM `order` WHERE status = 'PENDING') AS pending_orders,
    (SELECT COUNT(*) FROM `order` WHERE status = 'PROCESSING') AS processing_orders,
    (SELECT COUNT(*) FROM `order` WHERE status = 'SHIPPED') AS shipped_orders,
    (SELECT IFNULL(SUM(fn_order_total(order_id)), 0) 
     FROM `order` 
     WHERE status IN ('CONFIRMED','PROCESSING','SHIPPED','DELIVERED')) AS total_revenue,
    (SELECT COUNT(*) 
     FROM inventory 
     WHERE (quantity_on_hand - reserved_quantity) <= reorder_level) AS low_stock_items,
    (SELECT COUNT(*) FROM product WHERE is_active = TRUE) AS active_products;
    
  SELECT 
    o.order_id,
    CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
    o.order_date,
    o.status,
    fn_order_total(o.order_id) AS total,
    w.name AS warehouse
  FROM `order` o
  JOIN customer c ON o.customer_id = c.customer_id
  JOIN warehouse w ON o.warehouse_id = w.warehouse_id
  WHERE o.status NOT IN ('CART','CANCELLED')
  ORDER BY o.order_date DESC
  LIMIT 10;
  
  SELECT 
    p.product_id,
    p.name,
    p.category,
    SUM(ol.quantity) AS units_sold,
    SUM(ol.quantity * ol.unit_price_at_order - ol.line_discount) AS revenue
  FROM order_line ol
  JOIN product p ON ol.product_id = p.product_id
  JOIN `order` o ON ol.order_id = o.order_id
  WHERE o.status IN ('CONFIRMED','PROCESSING','SHIPPED','DELIVERED')
    AND o.order_date >= DATE_SUB(NOW(), INTERVAL 30 DAY)
  GROUP BY p.product_id
  ORDER BY units_sold DESC
  LIMIT 10;
END//

-- 14. Get customer profile
DROP PROCEDURE IF EXISTS sp_get_customer_profile//
CREATE PROCEDURE sp_get_customer_profile(
  IN p_customer_id BIGINT
)
BEGIN
  SELECT 
    customer_id,
    CONCAT(first_name, ' ', IFNULL(middle_name, ''), ' ', last_name) AS full_name,
    first_name,
    middle_name,
    last_name,
    dob,
    loyalty_status,
    fn_get_loyalty_discount(loyalty_status) AS loyalty_discount_pct,
    created_at,
    fn_customer_lifetime_value(customer_id) AS lifetime_value,
    (SELECT COUNT(*) FROM `order` WHERE customer_id = p_customer_id 
     AND status NOT IN ('CART','CANCELLED')) AS total_orders
  FROM customer
  WHERE customer_id = p_customer_id;
  
  SELECT email, is_primary
  FROM customer_email
  WHERE customer_id = p_customer_id;
  
  SELECT phone, is_primary
  FROM customer_phone
  WHERE customer_id = p_customer_id;
  
  SELECT 
    address_id,
    label,
    CONCAT(line1, ', ', IFNULL(CONCAT(line2, ', '), ''), 
           city, ', ', state, ' ', pincode, ', ', country) AS full_address,
    is_default
  FROM address
  WHERE customer_id = p_customer_id
  ORDER BY is_default DESC, address_id;
END//

-- 15. Cancel order
DROP PROCEDURE IF EXISTS sp_cancel_order//
CREATE PROCEDURE sp_cancel_order(
  IN p_order_id BIGINT,
  IN p_reason TEXT
)
BEGIN
  DECLARE v_current_status VARCHAR(30);
  
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order cancellation failed';
  END;
  
  START TRANSACTION;
  
  SELECT status INTO v_current_status
  FROM `order`
  WHERE order_id = p_order_id;
  
  IF v_current_status IS NULL THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order not found';
  END IF;
  
  IF v_current_status NOT IN ('PENDING', 'CONFIRMED', 'PROCESSING') THEN
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Order cannot be cancelled at this stage';
  END IF;
  
  UPDATE `order`
  SET status = 'CANCELLED',
      notes = CONCAT(IFNULL(notes, ''), '\nCancelled: ', p_reason)
  WHERE order_id = p_order_id;
  
  COMMIT;
END//

-- 16. Register customer
DROP PROCEDURE IF EXISTS sp_register_customer//
CREATE PROCEDURE sp_register_customer(
  IN p_first_name VARCHAR(80),
  IN p_middle_name VARCHAR(80),
  IN p_last_name VARCHAR(80),
  IN p_dob DATE,
  IN p_email VARCHAR(160),
  IN p_phone VARCHAR(40),
  OUT p_customer_id BIGINT
)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Customer registration failed';
  END;
  
  START TRANSACTION;
  
  INSERT INTO customer (first_name, middle_name, last_name, dob, loyalty_status)
  VALUES (p_first_name, p_middle_name, p_last_name, p_dob, 'BRONZE');
  
  SET p_customer_id = LAST_INSERT_ID();
  
  IF p_email IS NOT NULL THEN
    INSERT INTO customer_email (customer_id, email, is_primary)
    VALUES (p_customer_id, p_email, TRUE);
  END IF;
  
  IF p_phone IS NOT NULL THEN
    INSERT INTO customer_phone (customer_id, phone, is_primary)
    VALUES (p_customer_id, p_phone, TRUE);
  END IF;
  
  COMMIT;
END//

-- 17. Add customer address
DROP PROCEDURE IF EXISTS sp_add_customer_address//
CREATE PROCEDURE sp_add_customer_address(
  IN p_customer_id BIGINT,
  IN p_label VARCHAR(40),
  IN p_line1 VARCHAR(160),
  IN p_line2 VARCHAR(160),
  IN p_city VARCHAR(80),
  IN p_state VARCHAR(80),
  IN p_pincode VARCHAR(20),
  IN p_country VARCHAR(80),
  IN p_is_default BOOLEAN,
  OUT p_address_id INT
)
BEGIN
  DECLARE v_next_id INT;
  
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' 
    SET MESSAGE_TEXT = 'Address addition failed';
  END;
  
  START TRANSACTION;
  
  SELECT IFNULL(MAX(address_id), 0) + 1
  INTO v_next_id
  FROM address
  WHERE customer_id = p_customer_id;
  
  IF p_is_default = TRUE THEN
    UPDATE address
    SET is_default = FALSE
    WHERE customer_id = p_customer_id;
  END IF;
  
  INSERT INTO address (
    customer_id, address_id, label, line1, line2, 
    city, state, pincode, country, is_default
  ) VALUES (
    p_customer_id, v_next_id, p_label, p_line1, p_line2,
    p_city, p_state, p_pincode, p_country, p_is_default
  );
  
  SET p_address_id = v_next_id;
  
  COMMIT;
END//

-- 18. Warehouse inventory report
DROP PROCEDURE IF EXISTS sp_warehouse_inventory_report//
CREATE PROCEDURE sp_warehouse_inventory_report(
  IN p_warehouse_id BIGINT
)
BEGIN
  SELECT 
    'Components' AS inventory_type,
    c.component_id AS item_id,
    c.name AS item_name,
    c.type AS category,
    c.brand,
    i.quantity_on_hand,
    i.reserved_quantity,
    (i.quantity_on_hand - i.reserved_quantity) AS available,
    i.reorder_level,
    CASE 
      WHEN (i.quantity_on_hand - i.reserved_quantity) <= i.reorder_level 
      THEN 'LOW STOCK'
      ELSE 'OK'
    END AS stock_status,
    c.base_cost AS unit_cost,
    (i.quantity_on_hand * c.base_cost) AS total_value
  FROM inventory i
  JOIN component c ON i.component_id = c.component_id
  JOIN warehouse w ON i.warehouse_id = w.warehouse_id
  WHERE i.warehouse_id = p_warehouse_id
  ORDER BY stock_status DESC, c.type, c.name;
  
  SELECT 
    'Products' AS inventory_type,
    p.product_id AS item_id,
    p.name AS item_name,
    p.category AS category,
    p.brand,
    pi.quantity_available AS quantity_on_hand,
    pi.reserved_quantity,
    (pi.quantity_available - pi.reserved_quantity) AS available,
    NULL AS reorder_level,
    CASE 
      WHEN (pi.quantity_available - pi.reserved_quantity) = 0 
      THEN 'OUT OF STOCK'
      WHEN (pi.quantity_available - pi.reserved_quantity) <= 5 
      THEN 'LOW STOCK'
      ELSE 'OK'
    END AS stock_status,
    p.base_price AS unit_cost,
    (pi.quantity_available * p.base_price) AS total_value
  FROM product_inventory pi
  JOIN product p ON pi.product_id = p.product_id
  WHERE pi.warehouse_id = p_warehouse_id
  ORDER BY stock_status DESC, p.category, p.name;
END//

-- 19. Supplier performance report
DROP PROCEDURE IF EXISTS sp_supplier_performance_report//
CREATE PROCEDURE sp_supplier_performance_report(
  IN p_days_back INT
)
BEGIN
  SELECT 
    s.supplier_id,
    s.name AS supplier_name,
    s.rating,
    COUNT(DISTINCT sr.receipt_id) AS total_deliveries,
    COUNT(DISTINCT sr.component_id) AS components_supplied,
    SUM(sr.quantity_received) AS total_quantity_received,
    SUM(sr.quantity_received * sr.unit_cost) AS total_value,
    AVG(sr.unit_cost) AS avg_unit_cost,
    MIN(sr.received_date) AS first_delivery,
    MAX(sr.received_date) AS last_delivery
  FROM supplier s
  LEFT JOIN stock_receipt sr ON s.supplier_id = sr.supplier_id
    AND sr.received_date >= DATE_SUB(NOW(), INTERVAL p_days_back DAY)
  WHERE s.is_active = TRUE
  GROUP BY s.supplier_id
  ORDER BY total_value DESC;
END//

-- 20. Product profitability analysis
DROP PROCEDURE IF EXISTS sp_product_profitability_analysis//
CREATE PROCEDURE sp_product_profitability_analysis()
BEGIN
  SELECT 
    p.product_id,
    p.name AS product_name,
    p.category,
    p.base_price AS selling_price,
    SUM(c.base_cost * pc.qty_required) AS component_cost,
    (p.base_price - SUM(c.base_cost * pc.qty_required)) AS gross_profit,
    ROUND(((p.base_price - SUM(c.base_cost * pc.qty_required)) / p.base_price * 100), 2) AS profit_margin_pct
  FROM product p
  JOIN product_component pc ON p.product_id = pc.product_id
  JOIN component c ON pc.component_id = c.component_id
  WHERE p.is_active = TRUE
  GROUP BY p.product_id
  ORDER BY profit_margin_pct DESC;
END//

DELIMITER ;

-- =========================
-- VERIFICATION QUERIES
-- =========================

SELECT 'All functions, triggers, and procedures created successfully!' AS Status;

SELECT 
  (SELECT COUNT(*) FROM information_schema.ROUTINES 
   WHERE ROUTINE_SCHEMA = 'pc_store' AND ROUTINE_TYPE = 'FUNCTION') AS total_functions,
  (SELECT COUNT(*) FROM information_schema.ROUTINES 
   WHERE ROUTINE_SCHEMA = 'pc_store' AND ROUTINE_TYPE = 'PROCEDURE') AS total_procedures,
  (SELECT COUNT(*) FROM information_schema.TRIGGERS 
   WHERE TRIGGER_SCHEMA = 'pc_store') AS total_triggers;