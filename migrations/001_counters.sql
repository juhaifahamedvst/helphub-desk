-- Three counters, three rooms. Each program has a user of its own, and a key for one room only.
CREATE SCHEMA tickets;
CREATE TABLE tickets.orders (code text PRIMARY KEY, account text NOT NULL, item text NOT NULL, status text NOT NULL);
CREATE TABLE tickets.lines (account text, service text, status text NOT NULL, PRIMARY KEY (account, service));

CREATE SCHEMA manual;
CREATE TABLE manual.sections (
    id text PRIMARY KEY, title text NOT NULL, body text NOT NULL,
    title_words text[] GENERATED ALWAYS AS (tsvector_to_array(to_tsvector('english', title))) STORED,
    words text[] GENERATED ALWAYS AS (tsvector_to_array(to_tsvector('english', title || ' ' || body))) STORED
);

CREATE SCHEMA refunds;
CREATE TABLE refunds.bills (bill text PRIMARY KEY, account text NOT NULL);
CREATE TABLE refunds.bill_lines (
    bill text REFERENCES refunds.bills, line int, what text NOT NULL, cents int NOT NULL CHECK (cents > 0),
    PRIMARY KEY (bill, line)
);
CREATE TABLE refunds.requests (
    request text PRIMARY KEY, bill text NOT NULL, line int NOT NULL, reason text NOT NULL, ticket int,
    asked text NOT NULL DEFAULT to_char(now(), 'FMDay FMDD FMMonth'), state text NOT NULL,
    FOREIGN KEY (bill, line) REFERENCES refunds.bill_lines
);
CREATE TABLE refunds.payments ( -- stands for the bank. One request can only be paid once
    request text PRIMARY KEY REFERENCES refunds.requests, cents int NOT NULL,
    said_yes text NOT NULL, paid timestamptz NOT NULL DEFAULT now()
);

-- The logbook: all counters write into it, and none of them can read or change it.
CREATE TABLE public.logbook (
    at timestamptz NOT NULL DEFAULT clock_timestamp(), counter text NOT NULL, tool text NOT NULL,
    who text NOT NULL, ticket int NOT NULL, account text NOT NULL
);
GRANT INSERT ON public.logbook TO tickets, manual, refunds;

GRANT USAGE ON SCHEMA tickets TO tickets;
GRANT SELECT ON ALL TABLES IN SCHEMA tickets TO tickets;
GRANT USAGE ON SCHEMA manual TO manual;
GRANT SELECT ON ALL TABLES IN SCHEMA manual TO manual;
GRANT USAGE ON SCHEMA refunds TO refunds;
GRANT SELECT ON ALL TABLES IN SCHEMA refunds TO refunds;
GRANT INSERT, UPDATE (state) ON refunds.requests TO refunds; -- a bill can't be changed here
GRANT INSERT ON refunds.payments TO refunds;

ALTER ROLE tickets SET search_path = tickets, public;
ALTER ROLE manual SET search_path = manual, public;
ALTER ROLE refunds SET search_path = refunds, public;
