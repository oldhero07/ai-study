-- Fictional records.
INSERT INTO employees (employee_id, department, manager_id) VALUES
  ('E201', 'Product', NULL), ('E301', 'IT', NULL);
INSERT INTO employees (employee_id, department, manager_id) VALUES
  ('E202', 'Product', 'E201'), ('E203', 'Product', 'E201'), ('E302', 'IT', 'E301');
INSERT INTO leave_balances (employee_id, leave_type, allocation, used, as_of) VALUES
  ('E201', 'annual', 20, 6, '2026-12-23'),
  ('E202', 'annual', 20, 8, '2026-12-23'),
  ('E203', 'annual', 20, 15, '2026-12-23'),
  ('E301', 'annual', 20, 9, '2026-12-23'),
  ('E302', 'annual', 20, 4, '2026-12-23'),
  ('E202', 'sick', 10, 3, '2026-12-23');
