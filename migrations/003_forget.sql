-- The worker may forget finished tickets (desk/forget.py).
GRANT DELETE ON desk.tickets, desk.answers, desk.steps TO worker;
GRANT SELECT ON desk.steps TO worker; -- a DELETE with a condition has to read
