-- The desk: customers' tickets, the people who work here, and their answers.
CREATE SCHEMA desk;
CREATE TABLE desk.staff (name text PRIMARY KEY, pin text NOT NULL, lead boolean NOT NULL DEFAULT false);
CREATE TABLE desk.tickets (
    ticket int GENERATED ALWAYS AS IDENTITY (START 1001) PRIMARY KEY,
    account text NOT NULL, text text NOT NULL,
    state text NOT NULL DEFAULT 'new' CHECK (state IN ('new', 'said', 'waiting', 'answered', 'person', 'broken')),
    letters jsonb NOT NULL DEFAULT '[]', note text NOT NULL DEFAULT '', question jsonb, facts jsonb,
    tries int NOT NULL DEFAULT 0, came timestamptz NOT NULL DEFAULT now(), changed timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON desk.tickets (changed) WHERE state IN ('new', 'said');
CREATE TABLE desk.answers ( -- one answer for each question. The slip is the pass that the yes has made
    ticket int REFERENCES desk.tickets, request text, cents int NOT NULL, yes boolean NOT NULL,
    who text NOT NULL, words text NOT NULL DEFAULT '', slip text NOT NULL DEFAULT '',
    at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (ticket, request)
);
CREATE TABLE desk.steps ( -- what the page shows while the team is working
    at timestamptz NOT NULL DEFAULT clock_timestamp(), ticket int REFERENCES desk.tickets, step text NOT NULL
);
CREATE INDEX ON desk.steps (ticket);

GRANT USAGE ON SCHEMA desk TO door, worker;
GRANT SELECT ON desk.staff TO door;
GRANT SELECT, INSERT ON desk.tickets, desk.answers TO door;
GRANT UPDATE (state, changed) ON desk.tickets TO door;
GRANT SELECT ON desk.steps, public.logbook TO door;
GRANT SELECT, UPDATE ON desk.tickets TO worker;
GRANT SELECT ON desk.answers TO worker;
GRANT INSERT ON desk.steps TO worker;
ALTER ROLE door SET search_path = desk, public;
ALTER ROLE worker SET search_path = desk, public;
