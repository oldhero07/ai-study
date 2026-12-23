INSERT INTO employees (emp_id, full_name, work_email, department, title, manager_id, office, joined_on) VALUES
('E101', 'Priya Raman',   'priya.raman@goaified-demo.test',   'People Ops',  'People Ops Lead',      NULL,   'Bangalore', '2022-04-11'),
('E102', 'Arjun Mehta',   'arjun.mehta@goaified-demo.test',   'Engineering', 'Software Engineer',    'E101', 'Delhi',     '2024-07-01'),
('E103', 'Neha Kulkarni', 'neha.kulkarni@goaified-demo.test', 'Engineering', 'QA Engineer',          'E101', 'Bangalore', '2025-01-20'),
('E104', 'Rohit Sethi',   'rohit.sethi@goaified-demo.test',   'IT',          'IT Support Engineer',  'E101', 'Bangalore', '2023-02-06'),
('E105', 'Sara Iyer',     'sara.iyer@goaified-demo.test',     'Design',      'Product Designer',     'E101', 'Delhi',     '2024-10-14');

INSERT INTO leave_balances (emp_id, leave_type, entitled_days, used_days, as_of) VALUES
('E101', 'annual', 26, 20, '2026-12-01'), ('E101', 'casual', 12, 5, '2026-12-01'), ('E101', 'sick', 10, 1, '2026-12-01'),
('E102', 'annual', 24,  9, '2026-12-01'), ('E102', 'casual', 12, 4, '2026-12-01'), ('E102', 'sick', 10, 2, '2026-12-01'),
('E103', 'annual', 24, 11, '2026-12-01'), ('E103', 'casual', 12, 3, '2026-12-01'), ('E103', 'sick', 10, 0, '2026-12-01'),
('E104', 'annual', 24,  7, '2026-12-01'), ('E104', 'casual', 12, 2, '2026-12-01'), ('E104', 'sick', 10, 3, '2026-12-01'),
('E105', 'annual', 24, 14, '2026-12-01'), ('E105', 'casual', 12, 6, '2026-12-01'), ('E105', 'sick', 10, 4, '2026-12-01');

INSERT INTO tickets (emp_id, category, subject, body, status, created_at) VALUES
('E103', 'it', 'VPN drops every 20 minutes', 'Client disconnects on the Bangalore network.', 'closed',      '2026-12-02 10:14+05:30'),
('E102', 'it', 'Laptop fan noise',           'Loud fan under load.',                       'in_progress', '2026-12-09 16:40+05:30');
