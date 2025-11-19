-- DDL_DML_FIXED.sql
-- Complete database structure with inventory management

DROP DATABASE IF EXISTS pc_store;
CREATE DATABASE pc_store CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE pc_store;

-- =========================
-- STRONG ENTITIES
-- =========================

CREATE TABLE customer (
  customer_id        BIGINT PRIMARY KEY AUTO_INCREMENT,
  first_name         VARCHAR(80)  NOT NULL,
  middle_name        VARCHAR(80),
  last_name          VARCHAR(80)  NOT NULL,
  dob                DATE,
  loyalty_status     ENUM('BRONZE','SILVER','GOLD','PLATINUM') DEFAULT 'BRONZE',
  created_at         DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_loyalty (loyalty_status)
) ENGINE=InnoDB;

CREATE TABLE product (
  product_id         BIGINT PRIMARY KEY AUTO_INCREMENT,
  name               VARCHAR(160) NOT NULL,
  category           VARCHAR(80),
  brand              VARCHAR(80),
  base_price         DECIMAL(12,2) NOT NULL CHECK (base_price >= 0),
  spec_cpu           VARCHAR(120),
  spec_gpu           VARCHAR(120),
  spec_ram_gb        INT CHECK (spec_ram_gb >= 0),
  spec_storage_gb    INT CHECK (spec_storage_gb >= 0),
  is_active          BOOLEAN DEFAULT TRUE,
  created_at         DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_category (category),
  INDEX idx_brand (brand)
) ENGINE=InnoDB;

CREATE TABLE component (
  component_id       BIGINT PRIMARY KEY AUTO_INCREMENT,
  name               VARCHAR(160) NOT NULL,
  type               ENUM('CPU','GPU','RAM','SSD','HDD','PSU','MOTHERBOARD','CASE','COOLER','OTHER') NOT NULL,
  brand              VARCHAR(80),
  model              VARCHAR(120),
  base_cost          DECIMAL(12,2) NOT NULL CHECK (base_cost >= 0),
  INDEX idx_type (type)
) ENGINE=InnoDB;

CREATE TABLE supplier (
  supplier_id        BIGINT PRIMARY KEY AUTO_INCREMENT,
  name               VARCHAR(160) NOT NULL,
  rating             DECIMAL(3,2) CHECK (rating >= 0 AND rating <= 5),
  is_active          BOOLEAN DEFAULT TRUE,
  created_at         DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE warehouse (
  warehouse_id       BIGINT PRIMARY KEY AUTO_INCREMENT,
  name               VARCHAR(160) NOT NULL,
  addr_line1         VARCHAR(160) NOT NULL,
  addr_line2         VARCHAR(160),
  city               VARCHAR(80)  NOT NULL,
  state              VARCHAR(80)  NOT NULL,
  pincode            VARCHAR(20)  NOT NULL,
  country            VARCHAR(80)  NOT NULL,
  is_active          BOOLEAN DEFAULT TRUE,
  INDEX idx_city (city)
) ENGINE=InnoDB;

-- =========================
-- WEAK ENTITY: Address (owned by Customer)
-- =========================
CREATE TABLE address (
  customer_id        BIGINT NOT NULL,
  address_id         INT NOT NULL,
  label              VARCHAR(40),
  line1              VARCHAR(160) NOT NULL,
  line2              VARCHAR(160),
  city               VARCHAR(80)  NOT NULL,
  state              VARCHAR(80)  NOT NULL,
  pincode            VARCHAR(20)  NOT NULL,
  country            VARCHAR(80)  NOT NULL,
  is_default         BOOLEAN DEFAULT FALSE,
  PRIMARY KEY (customer_id, address_id),
  CONSTRAINT fk_address_customer
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

-- =========================
-- MULTI-VALUED ATTRIBUTES
-- =========================
CREATE TABLE customer_email (
  customer_id        BIGINT NOT NULL,
  email              VARCHAR(160) NOT NULL,
  is_primary         BOOLEAN DEFAULT FALSE,
  PRIMARY KEY (customer_id, email),
  CONSTRAINT fk_cemail_customer
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE customer_phone (
  customer_id        BIGINT NOT NULL,
  phone              VARCHAR(40) NOT NULL,
  is_primary         BOOLEAN DEFAULT FALSE,
  PRIMARY KEY (customer_id, phone),
  CONSTRAINT fk_cphone_customer
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE supplier_email (
  supplier_id        BIGINT NOT NULL,
  email              VARCHAR(160) NOT NULL,
  PRIMARY KEY (supplier_id, email),
  CONSTRAINT fk_semail_supplier
    FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE supplier_phone (
  supplier_id        BIGINT NOT NULL,
  phone              VARCHAR(40) NOT NULL,
  PRIMARY KEY (supplier_id, phone),
  CONSTRAINT fk_sphone_supplier
    FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE product_tag (
  product_id         BIGINT NOT NULL,
  tag                VARCHAR(80) NOT NULL,
  PRIMARY KEY (product_id, tag),
  CONSTRAINT fk_ptag_product
    FOREIGN KEY (product_id) REFERENCES product(product_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE component_compatibility (
  component_id       BIGINT NOT NULL,
  compat_value       VARCHAR(120) NOT NULL,
  PRIMARY KEY (component_id, compat_value),
  CONSTRAINT fk_ccompat_component
    FOREIGN KEY (component_id) REFERENCES component(component_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

-- =========================
-- ASSOCIATIVE ENTITIES
-- =========================

CREATE TABLE product_component (
  product_id         BIGINT NOT NULL,
  component_id       BIGINT NOT NULL,
  qty_required       INT NOT NULL CHECK (qty_required > 0),
  notes              VARCHAR(240),
  PRIMARY KEY (product_id, component_id),
  CONSTRAINT fk_pc_product
    FOREIGN KEY (product_id) REFERENCES product(product_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_pc_component
    FOREIGN KEY (component_id) REFERENCES component(component_id)
    ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE supply (
  supplier_id        BIGINT NOT NULL,
  component_id       BIGINT NOT NULL,
  warehouse_id       BIGINT NOT NULL,
  unit_cost          DECIMAL(12,2) NOT NULL CHECK (unit_cost >= 0),
  lead_time_days     INT NOT NULL CHECK (lead_time_days >= 0),
  min_order_qty      INT NOT NULL CHECK (min_order_qty >= 0),
  contract_start     DATE,
  contract_end       DATE,
  is_active          BOOLEAN DEFAULT TRUE,
  PRIMARY KEY (supplier_id, component_id, warehouse_id),
  CONSTRAINT fk_suppl_supplier
    FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_suppl_component
    FOREIGN KEY (component_id) REFERENCES component(component_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_suppl_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
    ON DELETE CASCADE
) ENGINE=InnoDB;

-- =========================
-- INVENTORY TABLES (NEW - CRITICAL FIX)
-- =========================

CREATE TABLE inventory (
  warehouse_id       BIGINT NOT NULL,
  component_id       BIGINT NOT NULL,
  quantity_on_hand   INT NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
  reserved_quantity  INT NOT NULL DEFAULT 0 CHECK (reserved_quantity >= 0),
  reorder_level      INT NOT NULL DEFAULT 10,
  last_restocked     DATETIME,
  PRIMARY KEY (warehouse_id, component_id),
  CONSTRAINT fk_inv_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_inv_component
    FOREIGN KEY (component_id) REFERENCES component(component_id)
    ON DELETE CASCADE,
  CONSTRAINT chk_reserved_qty 
    CHECK (reserved_quantity <= quantity_on_hand),
  INDEX idx_low_stock (warehouse_id, quantity_on_hand)
) ENGINE=InnoDB;

CREATE TABLE product_inventory (
  warehouse_id       BIGINT NOT NULL,
  product_id         BIGINT NOT NULL,
  quantity_available INT NOT NULL DEFAULT 0 CHECK (quantity_available >= 0),
  reserved_quantity  INT NOT NULL DEFAULT 0 CHECK (reserved_quantity >= 0),
  last_assembled     DATETIME,
  PRIMARY KEY (warehouse_id, product_id),
  CONSTRAINT fk_pinv_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_pinv_product
    FOREIGN KEY (product_id) REFERENCES product(product_id)
    ON DELETE CASCADE,
  CONSTRAINT chk_prod_reserved 
    CHECK (reserved_quantity <= quantity_available),
  INDEX idx_product_stock (product_id, quantity_available)
) ENGINE=InnoDB;

CREATE TABLE stock_receipt (
  receipt_id         BIGINT PRIMARY KEY AUTO_INCREMENT,
  supplier_id        BIGINT NOT NULL,
  warehouse_id       BIGINT NOT NULL,
  component_id       BIGINT NOT NULL,
  quantity_received  INT NOT NULL CHECK (quantity_received > 0),
  unit_cost          DECIMAL(12,2) NOT NULL CHECK (unit_cost >= 0),
  received_date      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  received_by        VARCHAR(80),
  notes              TEXT,
  CONSTRAINT fk_receipt_supplier
    FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id)
    ON DELETE RESTRICT,
  CONSTRAINT fk_receipt_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
    ON DELETE RESTRICT,
  CONSTRAINT fk_receipt_component
    FOREIGN KEY (component_id) REFERENCES component(component_id)
    ON DELETE RESTRICT,
  INDEX idx_receipt_date (received_date),
  INDEX idx_receipt_warehouse (warehouse_id, received_date)
) ENGINE=InnoDB;

CREATE TABLE assembly_record (
  assembly_id        BIGINT PRIMARY KEY AUTO_INCREMENT,
  product_id         BIGINT NOT NULL,
  warehouse_id       BIGINT NOT NULL,
  quantity_assembled INT NOT NULL CHECK (quantity_assembled > 0),
  assembled_date     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  assembled_by       VARCHAR(80),
  notes              TEXT,
  CONSTRAINT fk_assembly_product
    FOREIGN KEY (product_id) REFERENCES product(product_id)
    ON DELETE RESTRICT,
  CONSTRAINT fk_assembly_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
    ON DELETE RESTRICT,
  INDEX idx_assembly_date (assembled_date),
  INDEX idx_assembly_product (product_id, assembled_date)
) ENGINE=InnoDB;

-- =========================
-- ORDER SYSTEM (ENHANCED)
-- =========================

CREATE TABLE `order` (
  order_id           BIGINT PRIMARY KEY AUTO_INCREMENT,
  customer_id        BIGINT NOT NULL,
  warehouse_id       BIGINT NOT NULL,
  order_date         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status             ENUM('CART','PENDING','CONFIRMED','PROCESSING','SHIPPED','DELIVERED','CANCELLED') 
                     NOT NULL DEFAULT 'PENDING',
  ship_customer_id   BIGINT NULL,
  ship_address_id    INT   NULL,
  bill_customer_id   BIGINT NULL,
  bill_address_id    INT   NULL,
  tracking_number    VARCHAR(120),
  shipped_date       DATETIME,
  delivered_date     DATETIME,
  notes              TEXT,
  CONSTRAINT fk_order_customer
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
    ON DELETE RESTRICT,
  CONSTRAINT fk_order_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
    ON DELETE RESTRICT,
  INDEX idx_order_customer_date (customer_id, order_date),
  INDEX idx_order_status (status),
  INDEX idx_order_warehouse (warehouse_id, status)
) ENGINE=InnoDB;

ALTER TABLE `order`
  ADD CONSTRAINT fk_order_ship_addr
    FOREIGN KEY (ship_customer_id, ship_address_id)
    REFERENCES address(customer_id, address_id)
    ON DELETE RESTRICT,
  ADD CONSTRAINT fk_order_bill_addr
    FOREIGN KEY (bill_customer_id, bill_address_id)
    REFERENCES address(customer_id, address_id)
    ON DELETE RESTRICT,
  ADD CONSTRAINT chk_ship_owner 
    CHECK (ship_customer_id IS NULL OR ship_customer_id = customer_id),
  ADD CONSTRAINT chk_bill_owner 
    CHECK (bill_customer_id IS NULL OR bill_customer_id = customer_id);

CREATE TABLE order_line (
  order_id           BIGINT NOT NULL,
  product_id         BIGINT NOT NULL,
  quantity           INT NOT NULL CHECK (quantity > 0),
  unit_price_at_order DECIMAL(12,2) NOT NULL CHECK (unit_price_at_order >= 0),
  line_discount      DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (line_discount >= 0),
  PRIMARY KEY (order_id, product_id),
  CONSTRAINT fk_ol_order
    FOREIGN KEY (order_id) REFERENCES `order`(order_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_ol_product
    FOREIGN KEY (product_id) REFERENCES product(product_id)
    ON DELETE RESTRICT,
  INDEX idx_orderline_product (product_id)
) ENGINE=InnoDB;

CREATE TABLE payment (
  payment_id         BIGINT PRIMARY KEY AUTO_INCREMENT,
  order_id           BIGINT NOT NULL,
  method             ENUM('CASH','CARD','UPI','NET_BANKING','WALLET') NOT NULL,
  amount             DECIMAL(12,2) NOT NULL CHECK (amount >= 0),
  paid_at            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  txn_ref            VARCHAR(120),
  status             ENUM('PENDING','SUCCESS','FAILED','REFUNDED') DEFAULT 'SUCCESS',
  CONSTRAINT fk_payment_order
    FOREIGN KEY (order_id) REFERENCES `order`(order_id)
    ON DELETE CASCADE,
  INDEX idx_payment_order_paid (order_id, paid_at),
  INDEX idx_payment_status (status)
) ENGINE=InnoDB;

-- =========================
-- INDEXES FOR PERFORMANCE
-- =========================
CREATE INDEX idx_supply_active ON supply(is_active, warehouse_id);

-- =========================
-- SEED DATA
-- =========================

INSERT INTO customer (first_name, middle_name, last_name, dob, loyalty_status) VALUES
('Ananya', NULL, 'Rao', '1999-05-14', 'GOLD'),
('Rohit',  NULL, 'Menon', '1997-11-02', 'SILVER'),
('Yuki',   NULL, 'Tanaka', '1995-03-28', 'PLATINUM'),
('Priya',  'S', 'Kumar', '2000-08-20', 'BRONZE'),
('Arjun',  NULL, 'Verma', '1998-12-15', 'SILVER');

INSERT INTO customer_email VALUES
(1,'ananya.rao@example.com',TRUE), (1,'a.rao@workmail.com',FALSE),
(2,'rohit.menon@example.com',TRUE),
(3,'y.tanaka@example.jp',TRUE),
(4,'priya.kumar@example.com',TRUE),
(5,'arjun.verma@example.com',TRUE);

INSERT INTO customer_phone VALUES
(1,'9876543210',TRUE), (1,'8765432109',FALSE),
(2,'9123456780',TRUE),
(3,'070-1111-2222',TRUE),
(4,'9988776655',TRUE),
(5,'9876512340',TRUE);

INSERT INTO address VALUES
(1,1,'Home','#21, MG Road','Apt 5B','Bengaluru','KA','560001','India',TRUE),
(1,2,'Office','#9, Brigade Gateway',NULL,'Bengaluru','KA','560055','India',FALSE),
(2,1,'Home','#44, Marine Drive',NULL,'Kochi','KL','682031','India',TRUE),
(3,1,'Home','1-2-3 Shibuya','Sun Heights','Tokyo','Tokyo','150-0002','Japan',TRUE),
(4,1,'Home','#88, Anna Salai',NULL,'Chennai','TN','600002','India',TRUE),
(5,1,'Home','#45, Sector 18',NULL,'Noida','UP','201301','India',TRUE);

INSERT INTO warehouse (name, addr_line1, addr_line2, city, state, pincode, country, is_active) VALUES
('Bengaluru Central WH','#12, Industrial Area','Phase 2','Bengaluru','KA','560010','India',TRUE),
('Chennai South WH','#78, Guindy Industrial Estate',NULL,'Chennai','TN','600032','India',TRUE),
('Tokyo East WH','2-9-5 Koto','Block C','Tokyo','Tokyo','136-0075','Japan',TRUE),
('Delhi NCR WH','#23, Udyog Vihar',NULL,'Gurugram','HR','122015','India',TRUE);

INSERT INTO component (name, type, brand, model, base_cost) VALUES
('AMD Ryzen 7 5800X','CPU','AMD','5800X',23000.00),
('AMD Ryzen 9 7950X','CPU','AMD','7950X',48000.00),
('Intel Core i5-12400','CPU','Intel','i5-12400',15000.00),
('Intel Core i9-13900K','CPU','Intel','i9-13900K',52000.00),
('NVIDIA GeForce RTX 3070','GPU','NVIDIA','RTX 3070',45000.00),
('NVIDIA GeForce RTX 4080','GPU','NVIDIA','RTX 4080',88000.00),
('AMD Radeon RX 7900 XT','GPU','AMD','RX 7900 XT',65000.00),
('32GB DDR4 3200 Kit','RAM','Corsair','Vengeance',7500.00),
('64GB DDR5 5600 Kit','RAM','G.Skill','Trident Z5',25000.00),
('16GB DDR4 3200 Kit','RAM','Kingston','Fury',4500.00),
('1TB NVMe SSD','SSD','Samsung','980 Pro',6800.00),
('2TB NVMe SSD','SSD','WD','Black SN850X',12500.00),
('500GB NVMe SSD','SSD','Crucial','P3',3500.00),
('750W 80+ Gold PSU','PSU','Corsair','RM750x',8500.00),
('850W 80+ Platinum PSU','PSU','EVGA','SuperNOVA',12000.00),
('B550 Motherboard','MOTHERBOARD','ASUS','TUF Gaming',11000.00),
('X670E Motherboard','MOTHERBOARD','MSI','MPG',28000.00),
('ATX Mid Tower','CASE','NZXT','H510',6000.00),
('AIO 240mm Cooler','COOLER','Corsair','iCUE H100i',9500.00);

INSERT INTO component_compatibility VALUES
(1,'AM4'),(1,'PCIe 4.0'),
(2,'AM5'),(2,'PCIe 5.0'),
(3,'LGA1700'),(3,'PCIe 4.0'),
(4,'LGA1700'),(4,'PCIe 5.0'),
(5,'PCIe 4.0'),(5,'8-pin'),
(6,'PCIe 4.0'),(6,'16-pin'),
(7,'PCIe 4.0'),(7,'8-pin'),
(8,'DDR4'),(8,'DIMM'),
(9,'DDR5'),(9,'DIMM'),
(10,'DDR4'),(10,'DIMM'),
(11,'NVMe'),(11,'M.2'),
(12,'NVMe'),(12,'M.2'),
(13,'NVMe'),(13,'M.2'),
(14,'ATX'),(14,'750W'),
(15,'ATX'),(15,'850W'),
(16,'AM4'),(16,'ATX'),
(17,'AM5'),(17,'E-ATX'),
(18,'ATX'),(18,'Mid-Tower'),
(19,'240mm'),(19,'RGB');

INSERT INTO product (name, category, brand, base_price, spec_cpu, spec_gpu, spec_ram_gb, spec_storage_gb, is_active) VALUES
('Gaming PC Alpha','Desktop','N-Tech',125000.00,'Ryzen 7 5800X','RTX 3070',32,1024,TRUE),
('Workstation Pro','Desktop','N-Tech',235000.00,'Ryzen 9 7950X','RTX 4080',64,2048,TRUE),
('Mini PC Lite','Mini','N-Tech',45000.00,'Core i5-12400','Intel UHD 730',16,512,TRUE),
('Gaming Beast Ultra','Desktop','N-Tech',285000.00,'Core i9-13900K','RTX 4080',64,2048,TRUE),
('Creator Station','Desktop','N-Tech',195000.00,'Ryzen 9 7950X','RX 7900 XT',64,2048,TRUE),
('Budget Gaming PC','Desktop','N-Tech',75000.00,'Ryzen 7 5800X','RTX 3070',16,512,TRUE);

INSERT INTO product_tag VALUES
(1,'gaming'),(1,'rgb'),(1,'amd'),
(2,'creator'),(2,'workstation'),(2,'amd'),(2,'high-end'),
(3,'compact'),(3,'budget'),(3,'intel'),
(4,'gaming'),(4,'extreme'),(4,'intel'),(4,'high-end'),
(5,'creator'),(5,'rendering'),(5,'amd'),
(6,'gaming'),(6,'budget'),(6,'amd');

INSERT INTO product_component VALUES
(1,1,1,'CPU'), (1,5,1,'GPU'), (1,8,1,'RAM'), (1,11,1,'Storage'),
(1,14,1,'PSU'), (1,16,1,'Motherboard'), (1,18,1,'Case'), (1,19,1,'Cooler'),
(2,2,1,'CPU'), (2,6,1,'GPU'), (2,9,1,'RAM'), (2,12,1,'Storage'),
(2,15,1,'PSU'), (2,17,1,'Motherboard'), (2,18,1,'Case'), (2,19,1,'Cooler'),
(3,3,1,'CPU'), (3,10,1,'RAM'), (3,13,1,'Storage'),
(3,14,1,'PSU'), (3,16,1,'Motherboard'), (3,18,1,'Case'),
(4,4,1,'CPU'), (4,6,1,'GPU'), (4,9,1,'RAM'), (4,12,1,'Storage'),
(4,15,1,'PSU'), (4,17,1,'Motherboard'), (4,18,1,'Case'), (4,19,1,'Cooler'),
(5,2,1,'CPU'), (5,7,1,'GPU'), (5,9,1,'RAM'), (5,12,1,'Storage'),
(5,15,1,'PSU'), (5,17,1,'Motherboard'), (5,18,1,'Case'), (5,19,1,'Cooler'),
(6,1,1,'CPU'), (6,5,1,'GPU'), (6,10,1,'RAM'), (6,13,1,'Storage'),
(6,14,1,'PSU'), (6,16,1,'Motherboard'), (6,18,1,'Case');

INSERT INTO supplier (name, rating, is_active) VALUES
('Alpha Distributors India',4.5,TRUE),
('Nippon Components Ltd',4.8,TRUE),
('South India Tech Supply',4.2,TRUE),
('Global Tech Traders',4.6,TRUE),
('Prime Electronics',4.7,TRUE);

INSERT INTO supplier_email VALUES
(1,'sales@alpha-dist.com'),(1,'support@alpha-dist.com'),
(2,'contact@nipponcomp.jp'),
(3,'hello@sitsupply.in'),
(4,'info@globaltech.com'),
(5,'sales@primeelec.in');

INSERT INTO supplier_phone VALUES
(1,'080-4000-1000'),(1,'080-4000-1001'),
(2,'03-3333-4444'),
(3,'0484-555-777'),
(4,'011-2345-6789'),
(5,'044-9876-5432');

INSERT INTO supply (supplier_id, component_id, warehouse_id, unit_cost, lead_time_days, min_order_qty, is_active) VALUES
(1,1,1,23000.00,5,10,TRUE),
(1,5,1,45000.00,7,5,TRUE),
(1,8,1,7500.00,3,20,TRUE),
(3,11,1,6800.00,4,15,TRUE),
(3,14,1,8500.00,5,10,TRUE),
(3,16,1,11000.00,6,8,TRUE),
(3,18,1,6000.00,4,12,TRUE),
(2,2,3,48000.00,7,5,TRUE),
(2,6,3,88000.00,10,3,TRUE),
(2,9,3,25000.00,6,10,TRUE),
(2,12,3,12500.00,6,8,TRUE),
(4,3,1,15000.00,4,10,TRUE),
(4,4,1,52000.00,8,5,TRUE),
(4,10,1,4500.00,3,20,TRUE),
(5,7,2,65000.00,7,5,TRUE),
(5,13,2,3500.00,3,25,TRUE),
(5,15,2,12000.00,5,8,TRUE),
(5,17,2,28000.00,8,5,TRUE),
(5,19,2,9500.00,4,10,TRUE);

INSERT INTO inventory (warehouse_id, component_id, quantity_on_hand, reserved_quantity, reorder_level) VALUES
(1,1,50,0,10),(1,3,40,0,10),(1,5,30,0,8),(1,8,80,0,20),
(1,10,100,0,25),(1,11,60,0,15),(1,13,70,0,20),(1,14,45,0,12),
(1,16,35,0,10),(1,18,50,0,12),
(2,7,25,0,8),(2,13,90,0,25),(2,15,30,0,10),(2,17,20,0,6),(2,19,35,0,10),
(3,2,30,0,8),(3,6,15,0,5),(3,9,40,0,12),(3,12,35,0,10),
(4,1,45,0,10),(4,4,20,0,5),(4,5,28,0,8),(4,8,75,0,20),(4,11,55,0,15);

INSERT INTO product_inventory (warehouse_id, product_id, quantity_available, reserved_quantity) VALUES
(1,1,10,0),(1,3,15,0),(1,6,8,0),
(2,1,5,0),(2,5,6,0),(2,6,10,0),
(3,2,8,0),(3,4,5,0),
(4,1,12,0),(4,3,10,0),(4,6,7,0);

INSERT INTO stock_receipt (supplier_id, warehouse_id, component_id, quantity_received, unit_cost, received_date, received_by) VALUES
(1,1,1,50,23000.00,DATE_SUB(NOW(), INTERVAL 10 DAY),'Ramesh Kumar'),
(1,1,5,30,45000.00,DATE_SUB(NOW(), INTERVAL 8 DAY),'Ramesh Kumar'),
(3,1,11,60,6800.00,DATE_SUB(NOW(), INTERVAL 5 DAY),'Anita Sharma'),
(2,3,2,30,48000.00,DATE_SUB(NOW(), INTERVAL 12 DAY),'Yuki Sato'),
(2,3,6,15,88000.00,DATE_SUB(NOW(), INTERVAL 7 DAY),'Yuki Sato'),
(5,2,7,25,65000.00,DATE_SUB(NOW(), INTERVAL 6 DAY),'Vijay Reddy');

INSERT INTO assembly_record (product_id, warehouse_id, quantity_assembled, assembled_date, assembled_by) VALUES
(1,1,10,DATE_SUB(NOW(), INTERVAL 5 DAY),'Assembly Team A'),
(3,1,15,DATE_SUB(NOW(), INTERVAL 4 DAY),'Assembly Team B'),
(2,3,8,DATE_SUB(NOW(), INTERVAL 3 DAY),'Assembly Team C'),
(1,4,12,DATE_SUB(NOW(), INTERVAL 2 DAY),'Assembly Team A');

INSERT INTO `order` (customer_id, warehouse_id, order_date, status, ship_customer_id, ship_address_id, bill_customer_id, bill_address_id) VALUES
(1,1,DATE_SUB(NOW(), INTERVAL 15 DAY),'DELIVERED',1,1,1,1),
(2,1,DATE_SUB(NOW(), INTERVAL 10 DAY),'DELIVERED',2,1,2,1),
(3,3,DATE_SUB(NOW(), INTERVAL 7 DAY),'SHIPPED',3,1,3,1),
(4,2,DATE_SUB(NOW(), INTERVAL 3 DAY),'PROCESSING',4,1,4,1),
(5,1,NOW(),'PENDING',5,1,5,1);

INSERT INTO order_line (order_id, product_id, quantity, unit_price_at_order, line_discount) VALUES
(1,1,1,125000.00,5000.00),
(2,2,1,235000.00,10000.00),
(3,3,2,45000.00,0.00),
(4,5,1,195000.00,8000.00),
(5,1,1,125000.00,0.00),
(5,3,1,45000.00,2000.00);

INSERT INTO payment (order_id, method, amount, paid_at, txn_ref, status) VALUES
(1,'UPI',141600.00,DATE_SUB(NOW(), INTERVAL 15 DAY),'TXN-A001','SUCCESS'),
(2,'CARD',265500.00,DATE_SUB(NOW(), INTERVAL 10 DAY),'TXN-B001','SUCCESS'),
(3,'UPI',106200.00,DATE_SUB(NOW(), INTERVAL 7 DAY),'TXN-C001','SUCCESS'),
(4,'CARD',220660.00,DATE_SUB(NOW(), INTERVAL 3 DAY),'TXN-D001','SUCCESS');

SELECT 'Database structure and sample data created successfully!' AS Status;
SELECT COUNT(*) AS total_tables FROM information_schema.tables WHERE table_schema = 'pc_store';